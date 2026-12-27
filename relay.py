"""Private, bounded Sprite session. No polling or upload in the local studio."""
import json
import re
import threading
import time
from uuid import uuid4

from afterlight import rehearse, SAMPLE
from box_source import _items,_gateway,BoxError
from delivery import deliver
from engine import digest

def inventory(folder):
    stats={'listed':0,'retries':0,'skipped':0,'selected':0,'avoidedBytes':0}
    files=list(_items(_gateway(),folder,time.monotonic()+35,None,stats))
    return sorted((item.file_id,item.checksum,item.size) for item in files)

class Relay:
    def __init__(self,folder,destination,runs,lock):
        self.destination=destination.read_text().strip()
        if not all(re.fullmatch('[1-9][0-9]+',v) for v in [folder,self.destination]) or folder==self.destination:
            raise ValueError('Use separate private source and delivery folders.')
        self.folder,self.runs,self.lock=folder,runs,lock
        self.latest=None
        self.left=12
        self.limit=8
        self.generation=0
        self.state={'active':False,'message':'Ready for a private rehearsal.'}
        self.sent=None

    def status(self):
        return self.state.copy()

    def run(self,data,out):
        self.latest=None
        self.sent=None
        self.generation+=1
        self.state={'active':False,'message':'New inspection started.'}
        if self.left<=0:raise BoxError('Session limit reached.')
        self.left-=1
        self.input=dict(faults=data['faults'],note=data.get('note',''),reviewed_note=data.get('reviewedNote'))
        result=rehearse(self.input['faults'],self.input['note'],out,self.folder,reviewed_note=self.input['reviewed_note'])
        if result['afterPdf'] and result['status']!='blocked':
            self.latest=out
        self.state={'active':False,'message':'Verified. Save manually or watch the archive.' if self.latest else 'Release locked.'}
        return result

    def eligible(self,key):
        if not self.latest or key!=self.latest.name:
            raise BoxError('This result has expired or is on hold. Run a fresh check.')

    def arm(self,key):
        self.eligible(key)
        if self.state['active']:return self.status()
        if self.limit<1:raise BoxError('Monitor limit reached.')
        self.baseline=inventory(self.folder)
        self.generation+=1
        self.state={'active':True,'checks':1,'message':'Watching Box · baseline saved'}
        threading.Thread(target=self.watch,args=(self.generation,),daemon=True).start()
        return self.status()

    def watch(self,generation):
        while True:
            time.sleep(15)
            with self.lock:
                if generation!=self.generation or not self.state['active']:return
                try:
                    self.tick()
                except Exception:
                    self.latest=None
                    self.state={'active':False,'message':'Monitor unavailable. Recheck before saving.'}
                    return

    def tick(self):
        self.limit-=1
        new=inventory(self.folder)
        checks=self.state['checks']+1
        if new==self.baseline:
            self.state={'active':self.limit>0,'checks':checks,'message':f'Box checked {checks} times · unchanged'+('' if self.limit else ' · watch ended')}
            return
        self.latest=None
        self.sent=None
        self.generation+=1
        # Rehearse a full loss on change. The prior proof cannot be saved after a change.
        current=json.loads((SAMPLE/'approval.json').read_text())
        result=rehearse(['missing']*len(current),self.input['note'],self.runs/uuid4().hex,self.folder,reviewed_note=self.input['reviewed_note'])
        n=sum(result['finalMatches'])
        self.state={'active':False,'checks':checks,'message':f'Archive changed. Backup-only drill verified {n}/{len(current)}. Review a new run before saving.','recheck':result['status']}

    def send(self,key):
        self.eligible(key)
        if self.sent:return self.sent
        if self.state.get('active') and inventory(self.folder)!=self.baseline:
            self.latest=None
            raise BoxError('Box changed. Repeat the check before saving.')
        result=deliver(self.latest,self.destination)
        self.sent={'verified':result['verified'],'files':[{'size':result[k]['size'],'sha256':result[k]['sha256'],'reused':result[k]['reused']} for k in ('pdf','report')]}
        (self.latest/'delivery.json').write_text(json.dumps(self.sent,indent=2))
        return self.sent
