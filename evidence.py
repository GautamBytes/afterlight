"""Create the judge's offline evidence viewer from the downloaded Sprite results."""
import base64
import io
import json
from pathlib import Path
from engine import renders,inspect_pdf,digest

ROOT=Path(__file__).resolve().parent
DEST=ROOT/'proof/fly'
def load(name):
    return json.loads((DEST/(name+'.json')).read_text())

def small_page(image):
    stream=io.BytesIO()
    image.save(stream,'JPEG',quality=86)
    return 'data:image/jpeg;base64,'+base64.b64encode(stream.getvalue()).decode()

def build():
    record=json.loads((ROOT/'sample/approval.json').read_text())
    proof=load('report')
    receipt=load('receipt')
    for kind in ['before','after']:
        p=DEST/(kind+'.pdf')
        matches=inspect_pdf(p,record)
        expected=proof['initialMatches' if kind=='before' else 'finalMatches']
        if matches!=expected or sum(matches)!=(5 if kind=='before' else 6):
            raise ValueError('PDF mismatches receipt')
        for row,im in zip(proof['pages'],renders(p),strict=True):
            row[kind]=small_page(im)
    for t in receipt['trials']:
        r=load(t['case'])
        if r['status']!=t['result'] or sum(r['finalMatches'])!=t['matches'] or r['initialMatches'][t['page']-1]:
            raise ValueError('Mismatched trial '+t['case'])
    out={'pages':proof['pages'],'trials':receipt['trials'],'date':receipt['utc'][:10],
         'pdf':{k:digest((DEST/(k+'.pdf')).read_bytes()) for k in ('before','after')}}
    template=(ROOT/'web/proof.html').read_text()
    (DEST/'index.html').write_text(template.replace('__EVIDENCE__',json.dumps(out).replace('<',r'\u003c')))
    print('Verified both PDFs, all 12 pages and 3 cloud receipts.')

if __name__=='__main__':
    build()
