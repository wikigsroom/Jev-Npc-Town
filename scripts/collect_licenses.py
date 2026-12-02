"""Collect primary upstream licenses and a redistributable model identity record."""
from pathlib import Path
import json
import urllib.request
import shutil

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'licenses';OUT.mkdir(parents=True,exist_ok=True)
sources={
 'NanoJev-MIT.txt':'https://raw.githubusercontent.com/TianyuCodings/NanoJev/main/LICENSE',
 'Qwen3-Apache-2.0.txt':'https://www.apache.org/licenses/LICENSE-2.0.txt',
 'PyTorch-BSD.txt':'https://raw.githubusercontent.com/pytorch/pytorch/main/LICENSE',
 'Safetensors-Apache-2.0.txt':'https://raw.githubusercontent.com/huggingface/safetensors/main/LICENSE',
 'Tokenizers-Apache-2.0.txt':'https://raw.githubusercontent.com/huggingface/tokenizers/main/LICENSE',
}
records=[]
for name,url in sources.items():
    if (OUT/name).exists() and (OUT/name).stat().st_size>800:
        records.append({'file':name,'source':url,'bytes':(OUT/name).stat().st_size})
        continue
    req=urllib.request.Request(url,headers={'User-Agent':'JEV-NPC-build/0.4'})
    with urllib.request.urlopen(req,timeout=40) as response:data=response.read()
    if len(data)<800:raise ValueError('Unexpected license content: '+name)
    (OUT/name).write_bytes(data)
    records.append({'file':name,'source':url,'bytes':len(data)})
for module,filename in [('three','LICENSE'),('electron','LICENSE')]:
    src=ROOT/'node_modules'/module/filename
    if not src.exists():src=ROOT/'node_modules'/module/'dist'/filename
    shutil.copy2(src,OUT/(module+'-'+filename+'.txt'))
    records.append({'file':module+'-'+filename+'.txt','source':str(src.relative_to(ROOT))})
chromium=ROOT/'node_modules/electron/dist/LICENSES.chromium.html'
if chromium.exists():shutil.copy2(chromium,OUT/'Chromium-LICENSES.html')
import importlib.metadata
for distribution in importlib.metadata.distributions():
    for file in distribution.files or []:
        normalized=str(file).replace('\\','/')
        if '.dist-info/' not in normalized:continue
        if '/licenses/' not in normalized and not any(word in Path(normalized).name.upper() for word in ['LICENSE','COPYING','NOTICE']):continue
        origin=distribution.locate_file(file)
        if origin.is_file():
            target=OUT/'python'/normalized
            target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(origin,target)
model={}
for url in ['https://huggingface.co/api/models/C-Tianyu/NanoJev','https://hf-mirror.com/api/models/C-Tianyu/NanoJev']:
    try:
        with urllib.request.urlopen(url,timeout=12) as response:model=json.loads(response.read())
        break
    except OSError as exc:print('Model metadata endpoint unavailable: '+url,flush=True)
identity={k:model.get(k) for k in ['id','sha','license','cardData','siblings']} if model else {
    'id':'C-Tianyu/NanoJev','metadata_api_retrieved':False,
    'review_date':'2026-09-21',
    'model_card':'https://huggingface.co/C-Tianyu/NanoJev',
    'base_model_card':'https://huggingface.co/Qwen/Qwen3-0.6B',
    'observed_license_statement':'NanoJev source code: MIT. Qwen3 base: upstream Apache-2.0. The NanoJev model card does not separately declare a weight license tag.',
    'original_checkpoint_sha256':'f68c47d66998231b86b7e91b4ed5e82ae23acf104c8b7cd6d165c3ac7b7ffe1b',
    'note':'Primary model cards were manually inspected through web retrieval. This record is not a successful API metadata download and does not infer additional weight licensing.'}
(OUT/'NanoJev-model-metadata.json').write_text(json.dumps(identity,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'sources.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'licenses':records,'model_commit':model.get('sha'),'model_license':model.get('cardData',{}).get('license')}))
