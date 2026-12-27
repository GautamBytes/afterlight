import json, shutil, tempfile, unittest, uuid
from pathlib import Path
from PIL import Image
from engine import approve, recover, inspect_pdf, export

class BlindCases(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.files=[]
        for color in ['blue','salmon','green']:
            p=self.root/(uuid.uuid4().hex+'.jpg')
            Image.new('RGB',(220,140),color).save(p)
            self.files.append(p)
        self.record=approve(self.files,['Couple','Cake','Beach'])
        self.src=self.root/'backup'
        self.src.mkdir()
        self.out=self.root/'out'

    def trial(self, damaged, copy=True):
        if copy:
            shutil.copy(self.files[1],self.src/(uuid.uuid4().hex+'.jpg'))
        shutil.copy(self.files[0],self.src/self.files[1].name)
        self.files[1].write_bytes(damaged)
        return recover(self.record,self.files,self.src,self.out,'Check the cake please')

    def test_swap(self):
        r=self.trial(self.files[0].read_bytes())
        self.assertEqual(r['status'],'restored')
        self.assertEqual(inspect_pdf(self.out/'before.pdf',self.record),[True,False,True])
        self.assertEqual(inspect_pdf(self.out/'after.pdf',self.record),[True]*3)
        self.assertEqual(self.files[1].read_bytes(),self.files[0].read_bytes())

    def test_old_edit(self):
        old=self.root/'old.jpg'
        Image.new('RGB',(220,140),'darksalmon').save(old)
        self.assertEqual(self.trial(old.read_bytes())['status'],'restored')

    def test_unrecoverable(self):
        self.assertEqual(self.trial(b'broken',False)['status'],'blocked')
        self.assertFalse((self.out/'after.pdf').exists())

    def test_reordered(self):
        p=self.root/'wrong.pdf'
        export(p,self.files[::-1],self.record)
        self.assertEqual(inspect_pdf(p,self.record),[False,True,False])
