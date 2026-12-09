import test from 'node:test';
import assert from 'node:assert/strict';
import { parseSvgXml, svgPathOps, segments, segmentLength } from './geometry-oracle.mjs';

test('independent XML/path reader rejects incomplete and unsupported exported geometry', () => {
  const root = parseSvgXml('<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg"><!-- note --><style><![CDATA[a>b]]></style><path id="a&amp;b" d="M 0,0 L 3,4 z" /></svg>');
  assert.equal(root.children[1].attrs.id, 'a&b');
  const ops = svgPathOps(root.children[1].attrs.d);
  assert.equal(segments(ops).reduce((sum, s) => sum + segmentLength(s), 0), 10);
  for (const xml of [
    '<svg xmlns="http://www.w3.org/2000/svg"><g></svg>',
    '<svg xmlns="http://www.w3.org/2000/svg"',
    '<svg xmlns="http://www.w3.org/2000/svg" width=100 />',
    '<svg xmlns="http://www.w3.org/2000/svg" a="1" a="2" />',
    '<svg xmlns="http://www.w3.org/2000/svg">&undefined;</svg>',
    '<!DOCTYPE svg><svg xmlns="http://www.w3.org/2000/svg" />',
  ]) assert.throws(() => parseSvgXml(xml));
  for (const d of ['M 0,0 L 3', 'M 0,0 Q 1,2 3,4', 'M 0,0 L NaN,3', 'M 0,0 ? L 3,4', '']) {
    assert.throws(() => svgPathOps(d));
  }
});

test('independent curve integration agrees with analytic line and known quarter-circle approximation', () => {
  const straight = segments(svgPathOps('M 0,0 C 1,0 2,0 3,0'))[0];
  assert.ok(Math.abs(segmentLength(straight) - 3) < 1e-12);
  const k = 4 * Math.tan(Math.PI / 8) / 3;
  const quarter = segments(svgPathOps(`M 1,0 C 1,${k} ${k},1 0,1`))[0];
  // A conventional cubic quarter-circle is an approximation, not an exact circle.
  assert.ok(Math.abs(segmentLength(quarter) - Math.PI / 2) < 0.0003);
  assert.ok(segmentLength(quarter) > Math.PI / 2);
});
