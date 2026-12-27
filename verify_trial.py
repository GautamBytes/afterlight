import json,sys
from playwright.sync_api import sync_playwright,expect
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome')
 for w in (390,1440):
  p=b.new_page(viewport=dict(width=w,height=870))
  errors=[]
  p.on("pageerror",lambda e:errors.append(e))
  p.goto(sys.argv[1],wait_until='networkidle')
  q=p.locator
  q('#trial summary').click()
  q('#trial-start').click()
  for mode in ('partial','retry'):
   q('#archive').select_option(mode)
   q('#run').click()
   expect(q('#score')).to_contain_text('2/3' if mode=='partial' else '3/3')
  q('#real-layout').select_option('square')
  q('#real-demo').click()
  with p.expect_download() as pdf:q('#real-save').click()
  assert pdf.value.path().read_bytes().startswith(b'%PDF')
  q('#trial-answer').select_option('no')
  q('#trial-ease').select_option('3')
  q('#trial-end').click()
  with p.expect_download() as report:q('#trial-file').click()
  obj=json.loads(report.value.path().read_text())
  assert set(obj['completedAtMs'])=={'partial','retry','square'}
  assert set(obj)=={'completedAtMs','elapsedMs','version','decision','ease'}
  q('#trial-cancel').click()
  expect(q('#trial-file')).to_be_hidden()
  assert not errors
  print('Automated only',w,'3 steps, safe report, clear passed')
