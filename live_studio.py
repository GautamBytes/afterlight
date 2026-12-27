"""Private live UI verification. Only target an explicitly enabled, tunnelled demo Sprite."""
from pathlib import Path
import json,sys,time,subprocess
from playwright.sync_api import sync_playwright,expect
from engine import digest, inspect_pdf

root=Path(__file__).resolve().parent
out=root/'proof'/sys.argv[1]
out.mkdir(exist_ok=False)
url='http://127.0.0.1:48658'
clock=time.monotonic
def save(name,value):
    (out/name).write_text(json.dumps(value,indent=2))

with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome',headless=True)
    size=dict(width=1440,height=810)
    ctx=browser.new_context(viewport=size,record_video_dir=out,record_video_size=size)
    p=ctx.new_page()
    q=p.locator
    import urllib.request
    def forward(route):
        req=route.request
        if not req.url.startswith(url+'/'):return route.abort()
        headers={'Content-Type':'application/json','Origin':url}
        for attempt in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(req.url, data=req.post_data_buffer, headers=headers,method=req.method),timeout=85) as resp:
                    return route.fulfill(status=resp.status,body=resp.read(),headers=dict(resp.headers.items()))
            except urllib.error.HTTPError as err:
                return route.fulfill(status=err.code,body=err.read(),content_type='application/json')
            except Exception:
                if req.method!='GET' or attempt==2:raise
    p.route('**/*',forward)
    video=p.video
    t0=clock()
    marks={}
    def mark(key):
        marks[key]=round(clock()-t0,2)
        print(key,marks[key],flush=True)
        save('timing.json',marks)
    def action(button,endpoint):
        with p.expect_response(url+'/api/'+endpoint,timeout=125000) as res:
            q(button).click()
        r=res.value
        result=r.json()
        if not r.ok:raise RuntimeError(result.get('error','Unverified'))
        return result
    try:
        p.goto(url,timeout=90000)
        expect(q('#runtime')).to_be_visible(timeout=60000)
        q('#photo').evaluate('(img)=>img.decode()')
        mark('studio')
        q('#note').fill('Review the portrait first.')
        q('#togglePreview').click()
        q('#photo').evaluate('(img)=>img.decode()')
        mark('start')
        result=action('#run','run')
        t=result['transport']
        assert t['downloaded']==1 and t['listed']==6 and t['skipped']==5 and result['status']=='restored'
        save('run.json',result)
        mark('repaired')
        expect(q('#saveBox')).to_be_visible()
        expect(q('#after')).to_be_visible(timeout=30000)
        q('#after').evaluate('(img)=>img.decode()')
        mark('visible')
        p.screenshot(path=out/'result.png')
        watch=action('#watchBox','watch')
        assert watch['active']
        mark('watch')
        expect(q('#monitor')).to_contain_text('unchanged',timeout=55000)
        mark('poll')
        save('monitor.json',p.request.get(url+'/api/watch').json())
        time.sleep(1)
        mark('save')
        receipt=action('#saveBox','deliver')
        assert receipt['verified'] and result['pdfSha256']==receipt['files'][0]['sha256']
        save('delivery.json',receipt)
        expect(q('#monitor')).to_contain_text('verified in private Box')
        mark('saved')
        p.screenshot(path=out/'saved.png')
        time.sleep(2.2)
        mark('end')
        rows=json.loads((root/'sample/approval.json').read_text())
        for key in ['after','before']:
            f=out/(key+'.pdf')
            f.write_bytes(p.request.get(url+result[key+'Pdf'],timeout=90000).body())
            checks=inspect_pdf(f,rows)
            assert checks==result['finalMatches' if key=='after' else 'initialMatches']
            if key=='after':assert digest(f.read_bytes())==result['pdfSha256']
            print(key,sum(checks),flush=True)
    finally:
        print(q('#monitor').text_content(timeout=5000),flush=True)
        ctx.close()
        video.save_as(out/'recording.webm')
        if video.path()!=out/'recording.webm':video.delete()
        browser.close()
