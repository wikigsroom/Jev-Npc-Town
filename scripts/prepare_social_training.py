"""Read the authors' public SocialIQA training split; never use its dev split."""
from pathlib import Path
import urllib.request,zipfile,json,random,hashlib
ROOT=Path(__file__).resolve().parents[1]
folder=ROOT/'.cache/public-datasets';folder.mkdir(parents=True,exist_ok=True)
url='https://storage.googleapis.com/ai2-mosaic/public/socialiqa/socialiqa-train-dev.zip'
archive=folder/'socialiqa-train-dev.zip'
if not archive.exists():
    with urllib.request.urlopen(url,timeout=40) as response:archive.write_bytes(response.read())
with zipfile.ZipFile(archive) as z:
    content=[json.loads(v) for v in z.read('socialiqa-train-dev/train.jsonl').decode().splitlines()]
    labels=z.read('socialiqa-train-dev/train-labels.lst').decode().splitlines()
indices=list(range(len(content)));random.Random(202691).shuffle(indices)
cases=[]
for i in indices[:3000]:
    item=content[i]
    cases.append({'id':f'socialiqa-train-{i}','split':'training','family':'SocialIQA','state':item['context'],'question':item['question'],
                  'candidates':[{'id':letter,'text':item['answer'+letter]} for letter in 'ABC'],
                  'acceptable':['ABC'[int(labels[i])-1]]})
out=ROOT/'evaluation/socialiqa-training.json';out.write_text(json.dumps(cases,indent=2),encoding='utf-8')
(ROOT/'licenses/SocialIQA-training.txt').write_text('Social IQa: Commonsense Reasoning about Social Interactions\nMaarten Sap, Hannah Rashkin, Derek Chen, Ronan LeBras, Yejin Choi (2019). EMNLP.\nhttps://maartensap.com/social-iqa/\nhttps://aclanthology.org/D19-1454/\nDataset license: CC-BY-4.0, as declared by https://huggingface.co/datasets/allenai/social_i_qa\nLicense terms: https://creativecommons.org/licenses/by/4.0/\nLocal adaptation uses 3000 randomly sampled TRAIN examples; no published validation or test examples.\nThis game does not display or ship the raw dataset. The training records in the source workspace retain the original context and choices.\nArchive source: '+url+'\nSHA256: '+hashlib.sha256(archive.read_bytes()).hexdigest()+'\n',encoding='utf-8')
print(json.dumps({'source':url,'selected':len(cases),'archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest()}))
