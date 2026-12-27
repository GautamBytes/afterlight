import json,hashlib
from pathlib import Path
from engine import inspect_pdf,digest
P=Path('proof/multi')
load=lambda k:json.loads((P/(k+'.json')).read_text())
assert load("missing")["matched"]==5 and load("missing")['pdf'] is None
assert load("arrived")['route']['trace'][0]['accepted']==[6]
for k,order in [('dessert',[2,1]),('jewelry',[1,2]),('retry',[1,3]),('browser/queued',[2,1])]:
 d=load(k)
 steps=d['route']['trace']
 assert [x['source'] for x in steps]==['Archive '+str(i) for i in order]
 assert sorted(sum([t['accepted'] for t in steps],[]))==[1,2,3,4,5,6]
 assert d['matched']==6 and d['phase']=='queued' and d['receipt'] is None
 print(k,order,d['downloaded'],'downloads')
assert load('retry')['route']['trace'][0]['rejected']==[2]
pdf=P/'recovered.pdf'
rows=json.loads(Path('sample/approval.json').read_text())
assert all(inspect_pdf(pdf,rows)) and load('readback')['renders']==[True]*6
assert load('recovered')['pdfSha256']==digest(pdf.read_bytes())
for label,repeat in [('saved',False),('browser/saved',True)]:
 d=load(label)['receipt']
 assert d['verified']
 for f,ext in zip(d['files'],['.pdf','.json'],strict=True):
  b=(P/('recovered'+ext)).read_bytes()
  assert f['sha256']==digest(b)==load('readback')['hashes'][ext] and f['size']==len(b) and f['reused']==repeat
print('Local PDFium verification 6/6. Both downloaded files match initial save and repeat receipts.')
