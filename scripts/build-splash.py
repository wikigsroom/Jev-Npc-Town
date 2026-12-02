"""Derive the portable loading panel from the approved Sub2 town image."""
from pathlib import Path
import hashlib,json
from PIL import Image, ImageOps, ImageDraw, ImageFont
ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'assets/public/art/title.webp'
canvas=ImageOps.fit(Image.open(source).convert('RGB'),(800,480))
draw=ImageDraw.Draw(canvas);draw.rectangle((0,342,800,480),fill='#F0EFE8')
font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',28)
small=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',16)
draw.text((32,362),'潮汐里  ·  JEV-NPC',font=font,fill='#334541')
draw.text((34,413),'小镇正在苏醒，请稍候。',font=small,fill='#68786B')
canvas.save(ROOT/'assets/app/splash.bmp')
(ROOT/'docs/assets/portable-splash.json').write_text(json.dumps({
 'source':'assets/public/art/title.webp','sourcePipeline':'Approved Sub2 town illustration; reused bitmap, crop and loading-panel typography',
 'sourceSHA256':hashlib.sha256(source.read_bytes()).hexdigest(),'output':'assets/app/splash.bmp',
 'dimensions':[800,480],'purpose':'Native portable extraction splash'},ensure_ascii=False,indent=2),encoding='utf-8')
