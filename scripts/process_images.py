"""Deterministic shipping derivatives of inspected Sub2-generated source art."""
from pathlib import Path
from PIL import Image, ImageOps
import hashlib
import json

ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'output/imagegen';out=ROOT/'assets/public/art';out.mkdir(parents=True,exist_ok=True)
records=[]
def record(target,origin,method):
    records.append({'file':str(target.relative_to(ROOT)).replace('\\','/'),'source':str(origin.relative_to(ROOT)).replace('\\','/'),
                    'method':method,'sha256':hashlib.sha256(target.read_bytes()).hexdigest()})
town=Image.open(source/'town-flat.png').convert('RGB')
town.thumbnail((1536,1024))
town.save(out/'title.webp',quality=91)
record(out/'title.webp',source/'town-flat.png','resize and WebP compression')
portraits=Image.open(source/'residents.png').convert('RGB')
w,h=portraits.size
for i in range(9):
    col,row=i%3,i//3
    tile=portraits.crop((round(col*w/3)+8,round(row*h/3)+8,round((col+1)*w/3)-8,round((row+1)*h/3)-8))
    tile=ImageOps.fit(tile,(256,288),method=Image.Resampling.LANCZOS)
    target=out/f'portrait-{i}.webp';tile.save(target,quality=92)
    record(target,source/'residents.png',f'grid portrait crop {i+1}/9')
stages=Image.open(source/'life-stages.png').convert('RGB');w,h=stages.size
for row in range(2):
    for col in range(6):
        tile=stages.crop((round(col*w/6),round(row*h/2),round((col+1)*w/6),round((row+1)*h/2)))
        tile=ImageOps.fit(tile,(180,320),method=Image.Resampling.LANCZOS)
        target=out/f'age-{row}-{col}.webp';tile.save(target,quality=88)
        record(target,source/'life-stages.png',f'age reference crop {row*6+col+1}/12')
furniture=Image.open(source/'furniture.png').convert('RGBA');w,h=furniture.size
names=['bed','fridge','stove','table','chair','toilet','shower','sofa','tv','shelf','workbench','counter','crib','care','desk','memorial']
for i,name in enumerate(names):
    tile=furniture.crop((round((i%4)*w/4),round((i//4)*h/4),round((i%4+1)*w/4),round((i//4+1)*h/4)))
    # Reference generation contains background pixels. A paper mat preserves their
    # appearance without treating accidental alpha fragments as actual geometry.
    background=Image.new('RGB',tile.size,'#F0EFE8');background.paste(tile,mask=tile.getchannel('A'))
    target=out/f'item-{name}.webp';ImageOps.contain(background,(192,192)).save(target,quality=88)
    record(target,source/'furniture.png',f'cell crop and paper mat for catalog: {name}')
if (source/'app-icon.png').exists():
    raw=Image.open(source/'app-icon.png').convert('RGBA')
    bbox=raw.getchannel('A').point(lambda p:255 if p>120 else 0).getbbox()
    raw=ImageOps.contain(raw.crop(bbox),(404,404),method=Image.Resampling.LANCZOS)
    icon=Image.new('RGBA',(512,512),'#262D32');icon.alpha_composite(raw,((512-raw.width)//2,(512-raw.height)//2))
    app=ROOT/'assets/app';app.mkdir(parents=True,exist_ok=True)
    icon.save(app/'icon.ico',sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])
    icon.save(out/'icon.png');record(app/'icon.ico',source/'app-icon.png','multi-resolution Windows icon')
if (source/'ui-icons.png').exists():
    sheet=Image.open(source/'ui-icons.png').convert('RGB');w,h=sheet.size
    for i,name in enumerate(['journal','growth','community','home','pause','compass','settings','save','furniture','sun','chat','family']):
        tile=sheet.crop((round((i%6)*w/6),round((i//6)*h/2),round((i%6+1)*w/6),round((i//6+1)*h/2)))
        bbox=ImageOps.grayscale(tile).point(lambda p:255 if p<170 else 0).getbbox()
        crop=ImageOps.contain(tile.crop(bbox),(76,76),method=Image.Resampling.LANCZOS)
        tile=Image.new('RGB',(96,96),'#F0EFE8');tile.paste(crop,((96-crop.width)//2,(96-crop.height)//2))
        target=out/f'ui-{name}.webp';tile.save(target,quality=94)
        record(target,source/'ui-icons.png',f'UI symbol crop: {name}')
(ROOT/'docs/assets/image-derivatives.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
print(f'Processed {len(records)} shipping images')
