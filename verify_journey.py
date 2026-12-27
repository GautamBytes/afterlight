import sys
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome')
 for width in [1440,768,390,320]:
  p=b.new_page(viewport=dict(width=width,height=900))
  errors=[]
  p.on('pageerror',lambda e:errors.append(str(e)))
  p.goto(sys.argv[1] if len(sys.argv)>1 else Path('judge/index.html').resolve().as_uri(),wait_until='networkidle')
  q=p.locator
  if width<=760:q('#menu').click()
  q('nav a[href="#evidence"]').click()
  assert p.url.endswith('#evidence')
  for key,summary in [('voice','Review required'),('watch','One new download'),('route','Three folders'),('approve','Two files verified')]:
   q(f'[data-proof="{key}"]').click()
   expect(q('#artifacts strong')).to_contain_text(summary)
   assert q('.journey [aria-pressed=true]').count()==1
   if key=='voice':
    q('#evidence').screenshot(path='proof/evidence-'+str(width)+'.png')
    assert q('#artifacts audio').evaluate('async a=>{a.muted=true;await a.play();a.pause();return a.duration}')==7.04
   assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
  assert not errors,errors
  print(width,'all decisions and audio passed')
  p.close()
 b.close()
