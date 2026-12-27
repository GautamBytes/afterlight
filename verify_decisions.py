from afterlight import rehearse
from engine import plan
import json,tempfile
from pathlib import Path
data=json.loads(Path('proof/voice-result.json').read_text())
out=[]
with tempfile.TemporaryDirectory() as t:
 for i,note in enumerate([data['draft'],"Please check the wedding rings first, and don't deliver until I confirm.","Please check the rings first."]):
  result=rehearse(['swap']+['ok']*5,note,Path(t)/str(i))
  order=plan(note,json.loads(Path('sample/approval.json').read_text()))[1]
  print(result['notePolicy'],result['hold'],order[0]+1,result['afterPdf'])
  assert result['notePolicy']==['review','hold','clear'][i]
  assert bool(result['afterPdf'])==(i==2)
  if i:assert order[0]==1
  out.append(dict(input='Deepgram draft replay' if not i else 'Typed note',note=note,firstInspection=1+order[0],policy=result['notePolicy'],held=result['hold'],exported=bool(result['afterPdf'])))
Path('proof/decision-cases.json').write_text(json.dumps(out,indent=2)+'\n')
