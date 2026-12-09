"""Conservative visibility gate for a documented, bounded label workflow.

This does not prove general visual legibility. Complex content is not approved.
Uses actual rendered PDF pixels and a text-suppressed counterfactual, not OCR.
"""
import io
from PIL import ImageChops
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ContentStream
import pypdfium2 as pdfium

TEXT_SHOW = {b'Tj', b'TJ', b"'", b'"'}
PT_MM = 72 / 25.4


def overlap(a, b):
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def multiply(a, b):
    aa, ab, ac, ad, ae, af = a; ba, bb, bc, bd, be, bf = b
    return (aa*ba+ac*bb, ab*ba+ad*bb, aa*bc+ac*bd, ab*bc+ad*bd,
            aa*be+ac*bf+ae, ab*be+ad*bf+af)


def point(m, x, y):
    return [m[0]*x+m[2]*y+m[4], m[1]*x+m[3]*y+m[5]]


def bounds(points):
    return [min(p[0] for p in points), min(p[1] for p in points),
            max(p[0] for p in points), max(p[1] for p in points)]


def mm_box(box, height):
    return [box[0]/PT_MM, (height-box[3])/PT_MM, box[2]/PT_MM, (height-box[1])/PT_MM]


def pdf_visibility(data, fields, page_index=0, dpi=300):
    """Fields are externally declared or observation-only mm regions, not gold."""
    if not isinstance(data, bytes):
        raise ValueError('PDF visibility input must be bytes')
    result = {'status': 'pass', 'issues': [], 'fields': [], 'method':
              'PDF text operators/state + later paint overlap + original/text-suppressed raster difference',
              'dpi': dpi, 'general_visual_visibility_guarantee': False}

    def issue(reason, field=None, box=None):
        result['issues'].append({'code': 'TEXT_VISIBILITY_UNVERIFIABLE',
                                 'reason': reason, 'element_id': field,
                                 'bbox_mm': box, 'severity': 'unknown'})
    original = without = pg = no_pg = None
    try:
        if not fields:
            raise ValueError('No text fields provided; gate cannot establish text visibility')
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted or len(reader.pages)!=1 or page_index!=0:
            raise ValueError('One unencrypted page is required')
        page = reader.pages[page_index]
        if (float(page.mediabox.width)*dpi/72)*(float(page.mediabox.height)*dpi/72)>25000000:
            raise ValueError('PDF raster pixel budget exceeded')
        if page.rotation or list(page.mediabox)[:2] != [0, 0] or float(page.get('/UserUnit', 1)) != 1:
            raise ValueError('Rotated, shifted, or scaled page is outside this gate')
        if list(page.cropbox) != list(page.mediabox):
            raise ValueError('CropBox differs from MediaBox; region mapping outside this gate')
        if '/OCProperties' in reader.trailer['/Root']:
            raise ValueError('Optional content visibility requires a separate policy')
        resources = page.get('/Resources', {})
        stream = ContentStream(page.get_contents(), reader)
        matrix = (1., 0., 0., 1., 0., 0.); stack = []; points = []
        text_seen = False; after_text_paints = []; height = float(page.mediabox.height)
        for args, op in stream.operations:
            if op == b'q': stack.append(matrix)
            elif op == b'Q': matrix = stack.pop()
            elif op == b'cm': matrix = multiply(matrix, tuple(map(float, args)))
            elif op == b'Tr' and int(args[0]) != 0:
                issue('Non-fill PDF text rendering mode: ' + str(args[0]))
            elif op == b'gs':
                state = resources.get('/ExtGState', {}).get(args[0])
                if state is None: raise ValueError('Unresolved graphics state')
                state = state.get_object()
                if (float(state.get('/ca', 1)) != 1 or float(state.get('/CA', 1)) != 1
                        or state.get('/SMask', '/None') != '/None'
                        or state.get('/BM', '/Normal') != '/Normal'):
                    issue('Transparency, soft mask, or blend mode is outside the gate')
            elif op in (b'W', b'W*'):
                issue('Clipping is outside the gate')
            elif op in TEXT_SHOW: text_seen = True
            elif op in (b'm', b'l'):
                points.append(point(matrix, float(args[0]), float(args[1])))
            elif op in (b'c', b'v', b'y'):
                points.extend(point(matrix, float(args[i]), float(args[i+1])) for i in range(0, len(args), 2))
            elif op == b're':
                x, y, w, h = map(float, args)
                points.extend(point(matrix, *p) for p in [(x,y),(x+w,y),(x+w,y+h),(x,y+h)])
            elif op in (b'f', b'f*', b'F', b'B', b'B*', b'b', b'b*', b'S', b's', b'n'):
                if text_seen and points and op not in (b'n',):
                    after_text_paints.append(mm_box(bounds(points), height))
                points = []
            elif op == b'Do':
                obj = resources.get('/XObject', {}).get(args[0])
                if obj is None: raise ValueError('Unresolved XObject')
                if obj.get_object().get('/Subtype') != '/Image':
                    issue('Form XObject text/paint traversal is outside the gate')
                elif text_seen:
                    after_text_paints.append(mm_box(bounds([point(matrix, 0, 0), point(matrix, 1, 0),
                                                           point(matrix, 1, 1), point(matrix, 0, 1)]), height))
            elif op == b'INLINE IMAGE': issue('Inline image is outside the gate')
        if stack: raise ValueError('Unbalanced graphics-state stack')
        for field in fields:
            for painted in after_text_paints:
                if overlap(field['region_mm'], painted):
                    issue('A later painted path/image overlaps the text field; conservative occlusion gate',
                          field['id'], painted)
                    break

        # Remove only text-show operations. Keep page geometry and nontext artwork.
        writer = PdfWriter(); writer.add_page(page)
        suppressed = ContentStream(writer.pages[0].get_contents(), writer)
        suppressed.operations = [(args, op) for args, op in suppressed.operations if op not in TEXT_SHOW]
        writer.pages[0].replace_contents(suppressed)
        output = io.BytesIO(); writer.write(output)
        original = pdfium.PdfDocument(data); without = pdfium.PdfDocument(output.getvalue())
        pg = original[page_index]; no_pg = without[0]
        rendered = pg.render(scale=dpi/72).to_pil().convert('RGB')
        no_text = no_pg.render(scale=dpi/72).to_pil().convert('RGB')
        difference = ImageChops.difference(rendered, no_text)
        red, green, blue = difference.split()
        maximum = ImageChops.lighter(ImageChops.lighter(red, green), blue)
        mask = maximum.point(lambda x: 255 if x >= 20 else 0)
        for field in fields:
            crop = mask.crop(tuple(round(v*dpi/25.4) for v in field['region_mm']))
            count = crop.histogram()[255]
            result['fields'].append({'id': field['id'], 'region_mm': field['region_mm'],
                                     'pixels_changed_by_text': count, 'threshold_per_channel': 20})
            if count == 0:
                issue('No visible contribution from semantic text in the declared field',
                      field['id'], field['region_mm'])
    except Exception as exc:
        issue(str(exc))
    finally:
        for resource in (pg,no_pg,original,without):
            if resource is not None:
                try: resource.close()
                except Exception: pass
    if result['issues']: result['status'] = 'unknown'
    return result
