"""Limited PDF probe for the synthetic contract; no source SVG or gold access.

PDF content stream paths/CTMs identify the explicitly specified cut stroke color.
PDFium extracts text and renders pixels; ZXing decodes actual barcode pixels.
Only simple single-page, nonrotated, RGB/gray, nonclipped page content supported.
"""
from __future__ import annotations
import hashlib
import json
import io
import ctypes
import math

from pypdf import PdfReader
from pypdf.generic import ContentStream
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_raw
import zxingcpp

from .quiet_zone import measure as measure_quiet_zone

PT_PER_MM=72/25.4
BARCODE_RECHECK_DPI = 600
# Only accommodates PDF decimal serialization / float32 matrix roundoff. This is
# deliberately independent of the much larger cut geometry tolerance.
FONT_SIZE_EPSILON_MM=0.0001
IDENTITY=(1.,0.,0.,1.,0.,0.)
def multiply(a,b):
    aa,ab,ac,ad,ae,af=a;ba,bb,bc,bd,be,bf=b
    return (aa*ba+ac*bb,ab*ba+ad*bb,aa*bc+ac*bd,ab*bc+ad*bd,aa*be+ac*bf+ae,ab*be+ad*bf+af)
def point(m,x,y):return [m[0]*x+m[2]*y+m[4],m[1]*x+m[3]*y+m[5]]
def box(points):return [min(p[0] for p in points),min(p[1] for p in points),max(p[0] for p in points),max(p[1] for p in points)]
def top_mm(b,height):return [b[0]/PT_PER_MM,(height-b[3])/PT_PER_MM,b[2]/PT_PER_MM,(height-b[1])/PT_PER_MM]
def overlaps(a,b):return min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1])

def effective_glyph_font_size(textpage, index):
    """Read em size from the final PDF, including effective text/graphics scale.

    PDFium GetFontSize is nominal typographic size; GetMatrix includes the text
    matrix and CTM. The supported profile is positive, axis-aligned and uniformly
    scaled. A nonuniform/rotated/skewed/reflected or missing matrix is not reduced
    to a guessed size. Page UserUnit=1 is enforced before this helper is called.
    """
    nominal=float(pdfium_raw.FPDFText_GetFontSize(textpage.raw,index))
    matrix=pdfium_raw.FS_MATRIX()
    if not pdfium_raw.FPDFText_GetMatrix(textpage.raw,index,ctypes.byref(matrix)):
        raise ValueError('PDFium could not retrieve the effective glyph matrix')
    values=[float(getattr(matrix,key)) for key in ('a','b','c','d','e','f')]
    if not math.isfinite(nominal) or nominal<=0 or not all(math.isfinite(v) for v in values):
        raise ValueError('Missing, nonpositive or nonfinite glyph font size/matrix')
    a,b,c,d,_,_=values
    matrix_epsilon=1e-7*max(1.,abs(a),abs(d))
    if a<=0 or d<=0 or abs(b)>matrix_epsilon or abs(c)>matrix_epsilon or abs(a-d)>matrix_epsilon:
        raise ValueError('Glyph size requires positive axis-aligned uniform scale; transformed size is unverifiable for this profile')
    effective=nominal*math.hypot(c,d)/PT_PER_MM
    if not math.isfinite(effective) or effective<=0:
        raise ValueError('Invalid effective glyph em size')
    return {'font_size_mm':effective,'nominal_font_size_pt':nominal,'effective_matrix':values}


def check_field_font_size(textpage, visible, field, field_bbox, issue):
    """Evaluate an optional minimum using every non-whitespace field glyph."""
    minimum=field['min_font_size_mm']
    if isinstance(minimum,bool) or not isinstance(minimum,(int,float)) or not math.isfinite(minimum) or minimum<=0:
        issue('FONT_SIZE_UNVERIFIABLE',field['id'],field_bbox,{'min_font_size_mm':minimum},
              'Minimum font size must be a finite positive number','unknown','Final PDF glyph font-size contract')
        return {'status':'unknown','reason':'Invalid minimum declaration'}
    measured=[];unknown=[]
    for char in visible:
        try:
            measurement=effective_glyph_font_size(textpage,char['index'])
            measured.append({**measurement,'char_index':char['index'],'bbox_mm':char['bbox_mm']})
        except Exception as exc:
            unknown.append({'char_index':char['index'],'bbox_mm':char['bbox_mm'],'reason':str(exc)})
    observed_min=min((item['font_size_mm'] for item in measured),default=None)
    observed_max=max((item['font_size_mm'] for item in measured),default=None)
    evidence={'min_font_size_mm':observed_min,'max_font_size_mm':observed_max,
              'checked_glyph_count':len(measured),'unverifiable_glyph_count':len(unknown),
              'comparison_epsilon_mm':FONT_SIZE_EPSILON_MM}
    below=[item for item in measured if item['font_size_mm']+FONT_SIZE_EPSILON_MM<minimum]
    if below:
        offending_box=[min(item['bbox_mm'][0] for item in below),min(item['bbox_mm'][1] for item in below),
                       max(item['bbox_mm'][2] for item in below),max(item['bbox_mm'][3] for item in below)]
        issue('FONT_TOO_SMALL',field['id'],offending_box,{'min_font_size_mm':minimum},evidence,
              basis='Final PDF glyph em size: PDFium GetFontSize multiplied by effective GetMatrix scale, converted to page mm')
    if unknown or not measured:
        issue('FONT_SIZE_UNVERIFIABLE',field['id'],field_bbox,{'min_font_size_mm':minimum},
              {**evidence,'unverifiable_glyphs':unknown[:8]},'unknown',
              'Cannot establish effective size for every non-whitespace field glyph in the final PDF')
    return {**evidence,'status':'fail' if below else 'unknown' if unknown or not measured else 'pass',
            'basis':'PDFium nominal em size times effective text/graphics matrix scale; not glyph ink height'}

def read_painted_paths(reader,page):
    matrix=IDENTITY;stroke=(0,0,0);fill=(0,0,0);font_name=None;stack=[];points=[];records=[];images=[]
    resources=page.get('/Resources',{})
    for operands,operator in ContentStream(page.get_contents(),reader).operations:
        if operator==b'q':stack.append((matrix,stroke,fill,font_name))
        elif operator==b'Q':matrix,stroke,fill,font_name=stack.pop()
        elif operator==b'Tf':font_name=operands[0]
        elif operator in (b'Tj',b'TJ',b"'",b'"'):
            # Renderers may register/select fallback fonts without painting glyphs.
            # Check the font in force only when a text-show operation paints text.
            values=operands[-1] if operator==b'TJ' else [operands[-1]]
            if any(isinstance(value,(str,bytes)) and len(value)>0 for value in values):
                font=resources.get('/Font',{}).get(font_name)
                if font is None:raise ValueError('Text show has no resolved font')
                font=font.get_object()
                if font.get('/BaseFont')!='/Helvetica' or font.get('/Subtype')!='/Type1':
                    raise ValueError('Only text painted with standard Type1 Helvetica is supported')
        elif operator==b'cm':matrix=multiply(matrix,tuple(float(v) for v in operands))
        elif operator==b'RG':stroke=tuple(float(v) for v in operands)
        elif operator==b'rg':fill=tuple(float(v) for v in operands)
        elif operator==b'G':stroke=(float(operands[0]),)*3
        elif operator==b'g':fill=(float(operands[0]),)*3
        elif operator in (b'm',b'l'):
            points.append(point(matrix,float(operands[0]),float(operands[1])))
        elif operator in (b'c',b'v',b'y'):
            for i in range(0,len(operands),2):points.append(point(matrix,float(operands[i]),float(operands[i+1])))
        elif operator==b're':
            x,y,w,h=map(float,operands)
            points.extend(point(matrix,*p) for p in [(x,y),(x+w,y),(x+w,y+h),(x,y+h)])
        elif operator in (b'S',b's',b'B',b'B*',b'b',b'b*',b'f',b'f*',b'n'):
            if points and operator!=b'n':records.append({'bbox_pt':box(points),'stroke':stroke,'fill':fill,'stroked':operator in (b'S',b's',b'B',b'B*',b'b',b'b*'),'filled':operator in (b'f',b'f*',b'B',b'B*',b'b',b'b*'),'operator':operator.decode()})
            points=[]
        elif operator in (b'W',b'W*',b'CS',b'cs',b'SCN',b'scn',b'K',b'k'):
            raise ValueError(f'Unsupported clipping/color operator {operator!r}')
        elif operator==b'gs':
            state=resources.get('/ExtGState',{}).get(operands[0])
            if state is None:raise ValueError('Unresolved ExtGState')
            state=state.get_object()
            if float(state.get('/ca',1))!=1 or float(state.get('/CA',1))!=1 or state.get('/SMask','/None')!='/None' or state.get('/BM','/Normal')!='/Normal':raise ValueError('Transparency or blend mode unsupported')
        elif operator in (b'sh',b'INLINE IMAGE',b'BDC',b'BMC',b'EMC'):
            raise ValueError('Shading, inline images and marked content are unsupported')
        elif operator==b'Do':
            xobj=resources.get('/XObject',{}).get(operands[0])
            if xobj is None:raise ValueError('Unresolved XObject')
            if xobj.get_object().get('/Subtype')!='/Image':raise ValueError('Form XObjects unsupported')
            images.append(box([point(matrix,0,0),point(matrix,1,0),point(matrix,1,1),point(matrix,0,1)]))
    if stack:raise ValueError('Unbalanced graphics-state stack')
    return records,images

def decode_barcodes(pdfpage, barcode, dpi):
    """Decode the declared region and release raster resources before returning."""
    pixels_per_mm = dpi / 25.4
    region = barcode["region_mm"]
    crop_box = tuple(round(mm * pixels_per_mm) for mm in region)
    options = {"ean_add_on_symbol": zxingcpp.EanAddOnSymbol.Read} if "quiet_zone" in barcode else {}
    bitmap = pdfpage.render(scale=dpi / 72)
    try:
        with bitmap.to_pil() as rendered, rendered.convert("RGB") as image, image.crop(crop_box) as crop:
            decoded = zxingcpp.read_barcodes(crop, formats=zxingcpp.BarcodeFormat.EAN13,
                                            return_errors=True, **options)
    finally:
        bitmap.close()
    observations = []
    for symbol in decoded:
        pos = symbol.position
        points = [pos.top_left, pos.top_right, pos.bottom_right, pos.bottom_left]
        bbox = box([(p.x / pixels_per_mm + region[0], p.y / pixels_per_mm + region[1]) for p in points])
        observations.append({"text": symbol.text, "valid": symbol.valid, "format": str(symbol.format), "bbox_mm": bbox})
    return decoded, observations


def inspect_pdf(data: bytes, spec: dict) -> dict:
    result={'input_sha256':hashlib.sha256(data).hexdigest(),'format':'PDF','coordinate_system':'mm; top-left; bbox=[x0,y0,x1,y1]','status':'pass','issues':[],'observations':{},'limitations':['single-page nonrotated simple PDF only','cut role from explicitly configured stroke RGB, not a universal red-line rule','rounded-rectangle safe-box contract only; path bounds use control-point envelope','no production approval, color/ICC, PDF/X certification or physical barcode grade']}
    def issue(code,element,bbox,expected,observed,severity='error',basis='Actual PDF + external spec'):
        result['issues'].append({'code':code,'severity':severity,'element_id':element,'bbox_mm':bbox,'expected':expected,'observed':observed,'evidence':basis})
    doc=None;pdfpage=None;textpage=None
    try:
        reader=PdfReader(io.BytesIO(data))
        if reader.is_encrypted or len(reader.pages)!=1:raise ValueError('Only one unencrypted page supported')
        p=reader.pages[0]
        if p.get('/Annots') or '/OCProperties' in reader.trailer['/Root'] or '/AcroForm' in reader.trailer['/Root']:
            raise ValueError('Annotations, optional content and forms are unsupported')
        if list(p.cropbox)!=list(p.mediabox):
            raise ValueError('Different CropBox and MediaBox are unsupported')
        max_scale = BARCODE_RECHECK_DPI / 72
        if float(p.mediabox.width)<=0 or float(p.mediabox.height)<=0 or (float(p.mediabox.width)*max_scale)*(float(p.mediabox.height)*max_scale)>25000000:
            raise ValueError('PDF raster size is outside the bounded profile')
        if p.rotation!=0 or float(p.get('/UserUnit',1))!=1 or list(p.mediabox)[:2]!=[0,0]:raise ValueError('Rotation/UserUnit/nonzero page origin unsupported')
        height=float(p.mediabox.height)
        paths,images=read_painted_paths(reader,p)
        page_size=[float(p.mediabox.width)/PT_PER_MM,height/PT_PER_MM]
        if any(abs(a-b)>spec['cut']['tolerance_mm'] for a,b in zip(page_size,spec['canvas_mm'])):
            issue('PAGE_DIMENSIONS',None,[0,0,*page_size],spec['canvas_mm'],page_size)
        for rec in paths:rec['bbox_mm']=top_mm(rec['bbox_pt'],height)
        expected_color=spec['cut']['pdf_rgb']
        cuts=[r for r in paths if r['stroked'] and all(abs(a-b)<0.00001 for a,b in zip(r['stroke'],expected_color))]
        if len(cuts)!=1:raise ValueError(f'Expected one profile-matched cut path, found {len(cuts)}')
        cb=cuts[0]['bbox_mm'];tol=spec['cut']['tolerance_mm'];expected=spec['cut']['expected_bbox_mm']
        page_bbox=top_mm(list(map(float,p.mediabox)),height)
        result['observations'].update({'page_bbox_mm':page_bbox,'trim_box_mm':top_mm(list(map(float,p.trimbox)),height),'bleed_box_mm':top_mm(list(map(float,p.bleedbox)),height),'cut_bbox_mm':cb,'cut_identification':'actual stroked PDF path matched to explicit synthetic profile RGB','page_box_is_cut':all(abs(a-b)<=tol for a,b in zip(page_bbox,cb)),'painted_path_count':len(paths)})
        if any(abs(a-b)>tol for a,b in zip(cb,expected)):issue('CUT_DIMENSIONS',spec['cut']['svg_id'],cb,expected,cb)
        inset=spec['safe_inset_mm']
        if inset<spec['cut']['corner_radius_mm']:raise ValueError('Safe inset below declared corner radius unsupported')
        safe=[cb[0]+inset,cb[1]+inset,cb[2]-inset,cb[3]-inset]
        result['observations']['safe_bbox_mm']=safe
        doc=pdfium.PdfDocument(data);pdfpage=doc[0];textpage=pdfpage.get_textpage()
        chars=[]
        for i in range(textpage.count_chars()):
            value=textpage.get_text_range(i,1)
            charbox=textpage.get_charbox(i)
            chars.append({'index':i,'char':value,'bbox_mm':top_mm(charbox,height)})
        for field in spec['copy']:
            region=field['region_mm'];identifier=field['id']
            selected=[c for c in chars if region[0]<=(c['bbox_mm'][0]+c['bbox_mm'][2])/2<=region[2] and region[1]<=(c['bbox_mm'][1]+c['bbox_mm'][3])/2<=region[3]]
            value=''.join(c['char'] for c in selected).strip().replace('\r\n',' ').replace('\r',' ').replace('\n',' ')
            value=' '.join(value.split())
            visible=[c for c in selected if c['char'].strip()]
            if not value:
                shapes=[r for r in paths if r['filled'] and min(r['fill'])<0.95 and overlaps(r['bbox_mm'],region)]
                region_images=[b for b in images if overlaps(top_mm(b,height),region)]
                if shapes or region_images:
                    issue('CONTENT_UNVERIFIABLE',identifier,region,field['expected'],{'semantic_text':None,'filled_paths_in_region':len(shapes),'images_in_region':len(region_images)},'unknown','No extracted PDF text but painted nontext content in field region')
                else:issue('COPY_MISSING',identifier,region,field['expected'],None,basis='No PDF text or painted nontext content in declared copy region')
                if 'min_font_size_mm' in field:
                    check_field_font_size(textpage,[],field,region,issue)
                continue
            textbox=[min(c['bbox_mm'][0] for c in visible),min(c['bbox_mm'][1] for c in visible),max(c['bbox_mm'][2] for c in visible),max(c['bbox_mm'][3] for c in visible)]
            text_observation={'id':identifier,'text':value,'bbox_mm':textbox,'geometry_basis':'PDFium character ink boxes from actual PDF'}
            result['observations'].setdefault('text',[]).append(text_observation)
            if value!=field['expected']:issue('COPY_MISMATCH',identifier,textbox,field['expected'],value)
            if textbox[0]<safe[0]-tol or textbox[1]<safe[1]-tol or textbox[2]>safe[2]+tol or textbox[3]>safe[3]+tol:issue('TEXT_UNSAFE',identifier,textbox,{'inside_bbox_mm':safe},{'text_bbox_mm':textbox})
            if 'min_font_size_mm' in field:
                text_observation['font_size_check']=check_field_font_size(textpage,visible,field,textbox,issue)
        dpi=spec.get('render_dpi',BARCODE_RECHECK_DPI)
        barcode=spec['barcode'];region=barcode['region_mm']
        decoded, observations = decode_barcodes(pdfpage, barcode, dpi)
        decoding = {'render_path':'Actual final PDF -> PDFium RGB pixels -> ZXing-C++','dpi':dpi,'decoded':observations}
        result['observations']['barcode_decoding'] = decoding
        valid=[r for r in observations if r['valid']]
        if not valid:issue('BARCODE_UNREADABLE',barcode['id'],region,barcode['expected'],'No valid EAN-13 decoded from final PDF pixels','unknown','Final PDF pixel decode')
        elif len(valid)!=1:issue('BARCODE_AMBIGUOUS',barcode['id'],region,barcode['expected'],valid,'unknown','Final PDF pixel decode')
        elif valid[0]['text']!=barcode['expected']:issue('BARCODE_MISMATCH',barcode['id'],valid[0]['bbox_mm'],barcode['expected'],valid[0]['text'],basis='ZXing decoded actual final PDF pixels + external spec')
        elif "quiet_zone" in barcode:
            pixel_scale = dpi / 25.4
            crop_x, crop_y = (round(mm * pixel_scale) for mm in region[:2])
            symbol = next(item for item in decoded if item.valid)
            pos = symbol.position
            vertices = [pos.top_left, pos.top_right, pos.bottom_right, pos.bottom_left]
            bounds = box([((p.x + crop_x) / pixel_scale, (p.y + crop_y) / pixel_scale) for p in vertices])
            try:
                if symbol.extra:
                    raise ValueError("EAN add-ons and extended decoder results are outside the quiet-zone profile")
                # Disable vector edge smoothing for the measurement raster so a
                # PDFium antialias halo at the bar itself is not treated as ink.
                measurement_bitmap = pdfpage.render(scale=dpi/72, no_smoothpath=True)
                try:
                    with measurement_bitmap.to_pil() as rendered, rendered.convert("RGB") as pixels:
                        measurement = measure_quiet_zone(pixels, pixel_scale, bounds, symbol.rotation, paths, barcode)
                finally:
                    measurement_bitmap.close()
            except ValueError as exc:
                result["observations"]["barcode_quiet_zone"] = {"status": "unknown", "reason": str(exc)}
                issue("BARCODE_QUIET_ZONE_UNVERIFIABLE", barcode["id"], region, barcode["quiet_zone"],
                      str(exc), "unknown", "Actual PDF bar bounds and rendered RGB pixels")
            else:
                status = "pass"
                for side, band in measurement["sides"].items():
                    if band["intrusion_bbox_mm"]:
                        status = "fail"
                        issue("BARCODE_QUIET_ZONE_INTRUSION", barcode["id"], band["intrusion_bbox_mm"],
                              {"side": side, "required_modules": band["required_modules"],
                               "required_mm": band["required_mm"], "required_bbox_mm": band["required_bbox_mm"]},
                              {"side": side, "nonwhite_bbox_mm": band["intrusion_bbox_mm"]},
                              basis="Nonwhite pixels inside the required strip in the actual final PDF render")
                result["observations"]["barcode_quiet_zone"] = {"status": status, **measurement}
        # A potentially passing lower-resolution read can miss a second value.
        # Use a new raster at the profile ceiling only if this PDF still has no issues.
        if dpi < BARCODE_RECHECK_DPI and not result["issues"]:
            _, rechecked = decode_barcodes(pdfpage, barcode, BARCODE_RECHECK_DPI)
            decoding["recheck"] = {"dpi": BARCODE_RECHECK_DPI, "decoded": rechecked}
            valid_recheck = [item for item in rechecked if item["valid"]]
            basis = f"Final PDF pixel decode at {BARCODE_RECHECK_DPI} dpi after matching at {dpi} dpi"
            if not valid_recheck:
                issue("BARCODE_RECHECK_UNREADABLE", barcode["id"], region, barcode["expected"],
                      "No valid EAN-13 decoded in the confirmation scan", "unknown", basis)
            elif len(valid_recheck) > 1:
                issue("BARCODE_AMBIGUOUS", barcode["id"], region, barcode["expected"],
                      valid_recheck, "unknown", basis)
            elif valid_recheck[0]["text"] != barcode["expected"]:
                conflict = valid_recheck[0]
                issue("BARCODE_RECHECK_MISMATCH", barcode["id"], conflict["bbox_mm"], barcode["expected"],
                      conflict["text"], basis=basis)
    except Exception as exc:
        issue('UNSUPPORTED_INPUT',None,None,'Supported bounded PDF subset',str(exc),'unknown')
    finally:
        for resource in (textpage,pdfpage,doc):
            if resource is not None:
                try: resource.close()
                except Exception: pass
    severities={i['severity'] for i in result['issues']}
    result['status']='fail' if 'error' in severities else 'unknown' if 'unknown' in severities else 'pass'
    return result
