# TIMESTAMP START 2026-12-12T21:55:44-05:00 | REVISION R000006
"""Check desktop/mobile first-paint inputs and the deployed binary formats."""
from pathlib import Path
from html.parser import HTMLParser
import gzip
import hashlib
import json
import re
import struct
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'
sys.path.insert(0, str(ROOT / 'scripts'))
from runtime_transport import encode_transport, encode_edges


class Elements(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def select(self, tag):
        return [attrs for element, attrs in self.tags if element == tag]


def run_node(command, data=b''):
    result = subprocess.run(['node', '-e', command], cwd=ROOT, input=data,
                            capture_output=True, check=False)
    if result.returncode:
        raise AssertionError(result.stderr.decode()[:1600])
    return result.stdout


class Transport(unittest.TestCase):
    def test_gzip_peek_keeps_one_byte_chunks_and_transparent_decompression(self):
        run_node("""
          const assert=require('node:assert/strict'),zlib=require('node:zlib');
          global.location={href:'https://octagon.test/'};
          require('./src/runtime-loader.js');
          const raw=Buffer.from('{"saved":true}'),gz=zlib.gzipSync(raw);
          let calls=0;
          global.fetch=async url=>{
            calls++;
            const blob=url.includes('plain')?raw:url.includes('bad')&&calls===3?gz.subarray(0,6):gz;
            return new Response(new ReadableStream({start(controller){
              for(const byte of blob)controller.enqueue(Uint8Array.of(byte));controller.close();
            }}));
          };
          (async()=>{
            const api=OctagonSiteLoader;
            for(const key of ['plain.json.gz','split.json.gz'])assert.deepEqual(await api.loadJSON(key),{saved:true});
            await assert.rejects(api.loadJSON('bad.json.gz'));
            assert.deepEqual(await api.loadJSON('bad.json.gz'),{saved:true});
            assert.equal(calls,4);
          })().catch(error=>{console.error(error);process.exitCode=1;});
        """)

    def test_compact_header_and_exact_numbers(self):
        values = {'vertices': [[-0., 5e-324, 1.0000000000000002], [1.5, 2., -3.]],
                  'triangles': [[0, 0xffffffff, 0x80000000], [4, 2, 3]]}
        part = {'deferredLayer': 'fasteners', 'fastener_spec': {'grade': [1, 2]},
                'center': [1., 2., 3.], 'name': 'steel'}
        obj = {'one': values, 'two': values, 'foundation': {
            'parts': [dict(part, id=str(i)) for i in range(5)]}}
        data = encode_transport(obj, compact=True)
        self.assertEqual(data, encode_transport(obj, compact=True))
        run_node("""
          const assert=require('node:assert/strict'),fs=require('node:fs');
          const {decode}=require('./src/runtime-transport.js'),raw=fs.readFileSync(0);
          const obj=decode(raw),parts=obj.foundation.parts;
          assert(Object.is(obj.one.vertices[0][0],-0));
          assert.equal(obj.one.vertices[0][1],5e-324);
          assert.equal(obj.one.vertices[0][2],1.0000000000000002);
          assert.deepEqual(obj.one.triangles,[[0,4294967295,2147483648],[4,2,3]]);
          assert.deepEqual(obj.one,obj.two);
          obj.two.vertices[1][2]=11;assert.equal(obj.one.vertices[1][2],-3);
          parts[0].fastener_spec.grade.push('a');assert.deepEqual(parts[1].fastener_spec.grade,[1,2]);
          assert.deepEqual(parts.map(p=>p.id),['0','1','2','3','4']);
          assert.throws(()=>decode(raw.subarray(0,-1)),/length/);
          const head=raw.readUInt32LE(0);
          const parsed=JSON.parse(raw.subarray(4,head+4).toString());
          raw[4+head+parsed.sizes[0]*8]=255;
          assert.throws(()=>decode(raw),/dictionary index/);
        """, data)

    def test_edge_dictionary_roundtrip_and_corruption(self):
        row = struct.pack('<12f', 0, -0., 6.3, 1.1, 2, -9, 0, -0., 6.3, 123, 456, 789)
        raw = row * 30
        self.assertEqual(raw, run_node("""
          const assert=require('node:assert/strict'),fs=require('node:fs');
          const {decodeEdges}=require('./src/runtime-transport.js'),raw=fs.readFileSync(0);
          const buffer=raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.length);
          assert.throws(()=>decodeEdges(buffer.slice(0,-1)),/length/);
          process.stdout.write(Buffer.from(decodeEdges(buffer)));
          new Uint8Array(buffer)[0]=0;
          assert.throws(()=>decodeEdges(buffer),/Invalid drawing/);
        """, encode_edges(raw)))
        with self.assertRaises(ValueError):
            encode_edges(row[:12])


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (DIST / 'index.html').read_text()
        cls.manifest = json.loads(re.search(r'id="site-assets">(.*?)</script>', cls.html)[1])
        cls.runtime = (DIST / cls.manifest['runtime']).read_text()

    def test_critical_path(self):
        tags = Elements(self.html)
        self.assertEqual(len(tags.select('style')), 1)
        self.assertFalse(any(x.get('rel') == 'stylesheet' for x in tags.select('link')))
        self.assertEqual(len(tags.select('h1')), 1)
        self.assertEqual(len(tags.select('img')), 1)
        preview, = tags.select('img')
# TIMESTAMP START 2026-12-14T17:54:13-05:00 | REVISION R005290
        from urllib.parse import unquote_to_bytes
        self.assertTrue(preview['src'].startswith('data:image/svg+xml,'))
        self.assertFalse(any(link.get('as') == 'image' for link in tags.select('link')))
# TIMESTAMP END 2026-12-14T17:54:13-05:00 | REVISION R005290
        self.assertEqual(preview['fetchpriority'], 'high')
        self.assertIn('@media(max-width:760px)', self.html)
# TIMESTAMP START 2026-12-14T17:54:13-05:00 | REVISION R005290
        self.assertLess(len(self.html.encode()), 50000)
        self.assertLess(len(self.html.split('id="firstView"')[0].encode()), 10000)
        self.assertLess(self.html.index('id="firstView"'), self.html.index('id="site-assets"'))
        self.assertLess(self.html.index('id="firstView"'), self.html.index('OctagonSiteLoader.configure'))
        self.assertIn('#porchSwitch', self.html)
        self.assertIn('.workspace-actions', self.html)
        self.assertNotIn('.plans-scroll', self.html)
        self.assertIn('.plans-scroll', self.runtime.splitlines()[1])
        self.assertNotIn('fetchpriority="high"', self.html.split('<script defer')[1])
# TIMESTAMP END 2026-12-14T17:54:13-05:00 | REVISION R005290
# TIMESTAMP START 2026-12-14T17:54:13-05:00 | REVISION R005290
        drawing = (DIST / self.manifest['preview']).read_bytes()
        self.assertEqual(unquote_to_bytes(preview['src'].partition(',')[2]), drawing)
        self.assertLess(len(gzip.compress(self.html.encode())), 20000)
# TIMESTAMP END 2026-12-14T17:54:13-05:00 | REVISION R005290
        self.assertLess(len(drawing), 40000)
# TIMESTAMP START 2026-12-14T17:54:13-05:00 | REVISION R005290
        # The drawing is included in the compressed shell budget above.
# TIMESTAMP END 2026-12-14T17:54:13-05:00 | REVISION R005290
        svg = ET.fromstring(drawing)
        self.assertEqual(svg.attrib['width'], preview['width'])
        self.assertEqual(svg.attrib['height'], preview['height'])
        self.assertGreater(len(svg), 20)
        self.assertFalse(any(x.tag.endswith(('script', 'image')) for x in svg.iter()))
        self.assertTrue(all(hashlib.sha256((DIST / key).read_bytes()).hexdigest()[:16]
# TIMESTAMP START 2026-12-14T17:54:13-05:00 | REVISION R005290
                            in key for key in (self.manifest['preview'], self.manifest['runtime'])))
# TIMESTAMP END 2026-12-14T17:54:13-05:00 | REVISION R005290

    def test_controls_installed_once_and_first_drawing(self):
        installer = self.runtime.splitlines()[0]
        self.assertIn("insertAdjacentHTML('afterend',", installer)
        controls = json.loads(installer.split("'afterend',", 1)[1][:-2])
        old = (ROOT / 'index.html').read_text()
        ids = lambda page: sorted(re.findall(r'\bid="([\w-]+)"', page))
        # The offline export contains hundreds of MB of embedded data.
        start, end = old.index('<main class="layout">'), old.index('</main>')
        self.assertEqual(ids(controls.split('</main>')[0]), ids(old[start:end]))
        self.assertIn('id="plansModal"', controls)
        self.assertEqual(controls.count('id="scene"'), 1)
        self.assertNotIn('<script', controls.lower())
        self.assertIn('function finishRender(){', self.runtime)
        self.assertEqual(self.runtime.count("mark?.('octagon-first-drawing')"), 1)
        self.assertIn('firstView.remove()', self.runtime)
        self.assertIn('The interactive model could not load', self.html)
        self.assertNotIn('id="scene"', self.html)


if __name__ == '__main__':
    unittest.main()
# TIMESTAMP END 2026-12-12T21:55:44-05:00 | REVISION R000006
