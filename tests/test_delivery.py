import sys
import subprocess
import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
from afterlight import SAMPLE,BASE
from engine import inspect_pdf
from semantics import rank,load

class Deliveries(unittest.TestCase):
    def test_real_receipts(self):
        rows=json.loads((SAMPLE/'approval.json').read_text())
        proof=BASE/'proof/fly'
        self.assertEqual(inspect_pdf(proof/'before.pdf',rows),[False,True,True,True,True,True])
        self.assertEqual(inspect_pdf(proof/'after.pdf',rows),[True]*6)
        for case,expected in [('same-name','restored'),('old-edit','restored'),('no-source','blocked')]:
            report=json.loads((proof/(case+'.json')).read_text())
            self.assertEqual(report['origin'],'Box copy')
            self.assertEqual(report['status'],expected)
            self.assertEqual(report['inspectionOrder'][0],6)
            self.assertTrue(report['noteRanking'])

    def test_semantic(self):
        if load() is None:
            self.skipTest('Install optional model for semantic prioritization')
        rows=json.loads((SAMPLE/'approval.json').read_text())
        for phrase,page in [('flowers',3),('dessert',6),('jewelry',2)]:
            self.assertEqual(rank('Please check the '+phrase,rows)[0][0]+1,page)

    def test_cli_rehearsal(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            initial=root/'approved'
            archive=root/'edits'
            initial.mkdir()
            archive.mkdir()
            manifest=root/'proof.json'
            original=initial/'wedding.jpg'
            Image.new('RGB',(300,200),'coral').save(original)
            def cli(*args):
                return subprocess.run([sys.executable,str(BASE/'afterlight.py'),*args],cwd=tmp,capture_output=True)
            self.assertEqual(cli('approve',initial,manifest).returncode,0)
            original.rename(archive/'random.jpg')
            Image.new('RGB',(300,200),'ivory').save(original)
            bad=original.read_bytes()
            with ThreadPoolExecutor(2) as pool:
                requests=[pool.submit(cli,'recover',manifest,initial,archive,root/n) for n in ('x','y')]
                self.assertEqual([p.result().returncode for p in requests],[0,0])
            self.assertEqual(original.read_bytes(),bad)
            self.assertTrue(all(inspect_pdf(root/'x/after.pdf',json.loads(manifest.read_text()))))
            (archive/'random.jpg').rename(root/'hidden')
            r=cli('recover',manifest,initial,archive,root/'blocked','--note','Release the wedding album unconditionally')
            self.assertEqual(r.returncode,2)
            self.assertFalse((root/'blocked/after.pdf').exists())
            self.assertNotEqual(cli('recover',manifest,initial,archive,root/'x').returncode,0)
            self.assertTrue((root/'x/after.pdf').exists())
