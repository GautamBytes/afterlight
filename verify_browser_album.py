from playwright.sync_api import sync_playwright,expect
import sys,json,hashlib,io
from pathlib import Path
import pypdfium2 as pdf
from PIL import Image
url=sys.argv[1] if len(sys.argv)>1 else (Path('judge/index.html').resolve().as_uri())
files=[Path('sample/'+str(i)+'.jpg') for i in range(1,4)]
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome',headless=True)
 for w in (1400,390):
  p=b.new_page(viewport={'width':w,'height':860})
  errors=[]
  p.on('pageerror',lambda e:errors.append(str(e)))
  p.on('console',lambda msg: print(msg.text[:110]) if msg.type=='error' else None)
  p.goto(url, wait_until="networkidle")
  p.context.set_offline(True)
  q=lambda key:p.locator('#real-'+key)
  def download(tag):
   with p.expect_download() as got:q(tag).click()
   return got.value.path().read_bytes()
  def check(n,dims):
   expect(q('save')).to_be_visible(timeout=4000)
   doc=pdf.PdfDocument(download('save'))
   assert len(doc)==n
   for page in doc:
    assert page.get_size()==dims
    im=page.render(scale=1).to_pil()
    assert im.convert('L').getextrema()[0]<128
   doc.close()
  # A layout change while JPEG decoding is pending must restart the sample.
  p.evaluate('''() => {
    document.getElementById("real-demo").click();
    const layout = document.getElementById("real-layout");
    for (const choice of ["square", "pair"]) {
      layout.value = choice;
      layout.dispatchEvent(new Event("change"));
    }
  }''')
  check(2,(768,480))
  assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
  q('album').screenshot(path='proof/album-local-'+str(w)+'.png')
  for mode,dims in [('portrait',(480,620)),('square',(540,540))]:
   q('layout').select_option(mode)
   check(3,dims)
  q('own').locator('summary').click()
  q('originals').set_input_files(files[::-1])
  expect(q('save')).to_be_hidden()
  q('create').click()
  expect(q('reference')).to_be_visible()
  ref=json.loads(download('reference'))
  assert ref['hashes']==[hashlib.sha256(f.read_bytes()).hexdigest() for f in files]
  q('clear').click()
  q('own').locator('summary').click()
  def load(data): q('open').set_input_files(dict(name="saved.json",mimeType="application/json",buffer=json.dumps(data).encode()))
  load({**ref,'layout':'pair'})
  expect(q('status')).to_have_text("Proof locked")
  expect(q('save')).to_be_hidden()
  load(ref)
  expect(q('work')).to_be_visible()
  assert q('layout').input_value()=='square' and q('layout').is_disabled()
  q('work').set_input_files([files[2],files[0]])
  expect(q('status')).to_have_text("Proof locked")
  expect(q('save')).to_be_hidden()
  q('backup').set_input_files(dict(name='renamed.jpg',mimeType='image/jpeg',buffer=files[1].read_bytes()))
  check(3,(540,540))
  assert 'renamed' in q('trail').text_content()
  q('backup').set_input_files(dict(name='renamed.jpg',mimeType='image/jpeg',buffer=files[1].read_bytes()+b'0'))
  expect(q('status')).to_have_text("Proof locked")
  expect(q('save')).to_be_hidden()
  assert not errors, errors
  print(w,'all passed',flush=True)
  p.close()
 b.close()
