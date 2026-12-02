"""Deterministic crops of inspected Sub2 sources for the 0.5 visual rework."""
from pathlib import Path
from PIL import Image, ImageOps, ImageEnhance
import hashlib
import json

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'output/imagegen'
OUT=ROOT/'assets/public/art'
OUT.mkdir(parents=True,exist_ok=True)
records=[]

def save(image,name,source,method):
    target=OUT/name
    image.save(target,quality=93)
    records.append({'file':str(target.relative_to(ROOT)).replace('\\','/'),
                    'source':str(source.relative_to(ROOT)).replace('\\','/'),
                    'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
                    'source_dimensions':list(Image.open(source).size),
                    'dimensions':list(image.size),'method':method,
                    'image_review':'Main agent visually inspected source: accepted for this purpose',
                    'sha256':hashlib.sha256(target.read_bytes()).hexdigest()})

atlas_source=SOURCE/'rework-materials.png'
atlas=Image.open(atlas_source).convert('RGB')
size=atlas.size
tiles=[]
names=['plaster-blue','plaster-ochre','brick','cobble','granite','roof-tile','timber','brush','water']
packed=Image.new('RGB',(2048,2048))
for index,name in enumerate(names):
    x,y=index%3,index//3
    tile=atlas.crop((round(x*size[0]/3)+2,round(y*size[1]/3)+2,
                     round((x+1)*size[0]/3)-2,round((y+1)*size[1]/3)-2))
    tile=tile.resize((512,512),Image.Resampling.LANCZOS)
    if name=='brush':
        # A neutral light pigment layer preserves each modeled garment's own color.
        grey=ImageOps.grayscale(tile).point(lambda v:round(170+v*0.30))
        tile=Image.merge('RGB',(grey,grey,grey))
    elif name!='water':
        tile=ImageEnhance.Color(tile).enhance(.78)
        tile=ImageEnhance.Contrast(tile).enhance(.75)
        tile=ImageEnhance.Brightness(tile).enhance(1.15)
    packed.paste(tile,((index%4)*512,(index//4)*512))
    save(tile,'paint-'+name+'.webp',atlas_source,'equal 3x3 grid crop; two-pixel edge exclusion; 512px resize'+('; neutral luminance pigment' if name=='brush' else '; color .78, contrast .75, brightness 1.15' if name!='water' else ''))
ground_source=SOURCE/'rework-ground-surfaces.png'
ground=Image.open(ground_source).convert('RGB');gw,gh=ground.size
for i,name in enumerate(['earth','grass','roof-slate','roof-metal','plaster-bone','brick-wash','notices']):
    x,y=i%3,i//3
    tile=ground.crop((round(x*gw/3)+2,round(y*gh/3)+2,round((x+1)*gw/3)-2,round((y+1)*gh/3)-2)).resize((512,512),Image.Resampling.LANCZOS)
    tile=ImageEnhance.Color(tile).enhance(.88)
    index=i+9;packed.paste(tile,((index%4)*512,(index//4)*512))
    save(tile,'paint-'+name+'.webp',ground_source,'inspected additional surface; equal grid crop, 512px resize and restrained saturation')
save(packed,'paint-atlas.webp',atlas_source,'16 inspected surfaces from both Sub2 material sheets packed into 2048px 4x4 atlas; original surfaces use reduced saturation/contrast and lifted value; neutral brush preserves clothing tint')
records[-1]['additional_source']={'file':str(ground_source.relative_to(ROOT)).replace('\\','/'),'sha256':hashlib.sha256(ground_source.read_bytes()).hexdigest()}

portraits_source=SOURCE/'rework-portraits.png'
portraits=Image.open(portraits_source).convert('RGB');w,h=portraits.size
for i in range(9):
    x,y=i%3,i//3
    tile=portraits.crop((round(x*w/3)+2,round(y*h/3)+2,round((x+1)*w/3)-2,round((y+1)*h/3)-2))
    tile=ImageOps.fit(tile,(320,360),method=Image.Resampling.LANCZOS,centering=(.5,.38))
    save(tile,f'portrait-{i}.webp',portraits_source,f'identity {i}; equal-grid portrait crop, focus on face')

town_source=SOURCE/'rework-town.png'
town=Image.open(town_source).convert('RGB');town.thumbnail((1536,1536))
save(town,'title.webp',town_source,'inspected original harbor painting used only for title/menu art')
stages_source=SOURCE/'rework-life-stages.png'
stages=Image.open(stages_source).convert('RGB');w,h=stages.size
for gender in range(2):
    for stage in range(6):
        tile=stages.crop((round(stage*w/6)+2,round(gender*h/2)+2,round((stage+1)*w/6)-2,round((gender+1)*h/2)-2))
        tile=ImageOps.fit(tile,(320,360),method=Image.Resampling.LANCZOS,centering=(.5,.32))
        save(tile,f'age-{gender}-{stage}.webp',stages_source,f'inspected six-stage sheet; row {gender}, stage {stage}; face-centered crop')
(ROOT/'docs/assets/rework-image-derivatives.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
registry=ROOT/'docs/assets/image-derivatives.json'
previous=json.loads(registry.read_text(encoding='utf-8'))
combined={entry['file']:entry for entry in previous}
combined.update({entry['file']:entry for entry in records})
registry.write_text(json.dumps(list(combined.values()),ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'images':len(records),'atlas':str(OUT/'paint-atlas.webp')},ensure_ascii=False))
