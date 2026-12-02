"""Lossless WebP copies of actual application captures, with pixel validation."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--folder', default='docs/screenshots/0.6.2-r1')
folder = (root / parser.parse_args().folder).resolve()
if not folder.is_relative_to(root / 'docs' / 'screenshots'):
    raise ValueError('Screenshot folder must remain in docs/screenshots')
capture = json.loads((folder / 'capture.json').read_text(encoding='utf-8'))
if not capture['passed']:
    raise ValueError('Only validated captures can be published')
records = []
for item in capture['images']:
    source = folder / item['file']
    if hashlib.sha256(source.read_bytes()).hexdigest() != item['sha256']:
        raise ValueError('Capture changed: ' + item['file'])
    target = source.with_suffix('.webp')
    with Image.open(source) as image:
        image = image.convert('RGB')
        image.save(target, lossless=True, method=6, format='WEBP')
        with Image.open(target) as decoded:
            if decoded.convert('RGB').tobytes() != image.tobytes():
                raise ValueError('Screenshot pixels changed during conversion')
        records.append({'file': target.name, 'source': source.name, 'caption': item['caption'],
                        'size': list(image.size), 'bytes': target.stat().st_size,
                        'sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
                        'source_sha256': item['sha256'], 'pixel_identical': True})
(folder / 'web-images.json').write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'images': len(records), 'bytes': sum(item['bytes'] for item in records), 'pixel_identical': True}))
