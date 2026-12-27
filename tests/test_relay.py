import unittest
import json
import tempfile
from threading import Lock
from pathlib import Path
from unittest.mock import patch
from relay import Relay,BoxError
from engine import inspect_pdf,digest
from afterlight import BASE,SAMPLE

class Monitor(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        tmp=Path(d.name)
        folder=tmp/'folder'
        folder.write_text('2468')
        self.agent=Relay('123',folder,tmp,Lock())
        self.agent.latest=tmp/'first'
        self.agent.input={'note':'Review the portrait first.','reviewed_note':None}
        self.agent.baseline=['one']
        self.agent.state={'checks':1,'active':True}

    @patch('relay.inventory',return_value=['one'])
    @patch('relay.rehearse')
    def test_unchanged_stops(self,rehearse,inventory):
        for _ in range(8):self.agent.tick()
        self.assertFalse(self.agent.status()['active'])
        rehearse.assert_not_called()

    @patch('relay.inventory',return_value=['two'])
    @patch('relay.rehearse',return_value={'finalMatches':[False]+[True]*5,'status':'blocked'})
    def test_change_locks_and_reruns(self,run,inventory):
        self.agent.tick()
        self.assertEqual(run.call_args.args[0],['missing']*6)
        self.assertEqual(self.agent.status()['recheck'],'blocked')
        with self.assertRaises(BoxError):self.agent.send('first')

    @patch('relay.inventory',return_value=[])
    @patch('relay.deliver')
    def test_change_immediately_before_save(self,deliver,inventory):
        with self.assertRaises(BoxError):self.agent.send('first')
        deliver.assert_not_called()

    def test_old_run_is_invalid(self):
        with self.assertRaises(BoxError):self.agent.send('old')

class RecordedStudio(unittest.TestCase):
    def test_actual_verified_artifacts(self):
        home=BASE/'proof/live-studio'
        def load(k):return json.loads((home/(k+'.json')).read_text())
        run=load('run')
        self.assertEqual(run['origin'],'Box')
        self.assertEqual(run['transport']['downloaded'],1)
        self.assertEqual(run['transport']['listed'],6)
        self.assertGreaterEqual(load('monitor')['checks'],2)
        self.assertEqual(run['initialMatches'],[False]+[True]*5)
        self.assertEqual(run['notePolicy'],'clear')
        self.assertEqual(run['inspectionOrder'][0],1)
        self.assertEqual(load('readback')['renders'],[True]*6)
        rows=json.loads((SAMPLE/'approval.json').read_text())
        for k,key in [('before','initialMatches'),('after','finalMatches')]:
            self.assertEqual(inspect_pdf(home/(k+'.pdf'),rows),run[key])
        self.assertEqual(run['pdfSha256'],digest((home/'after.pdf').read_bytes()))
        self.assertEqual(run['pdfSha256'],load('readback')['pdf']['sha256'])
        for k,reuse in [('initial',False),('delivery',True)]:
            delivery=load(k)
            self.assertTrue(delivery['verified'])
            for item,name in zip(delivery['files'],['pdf','json'],strict=True):
                self.assertEqual(item['sha256'],load('readback')[name]['sha256'])
                self.assertEqual(item['size'],load('readback')[name]['size'])
                self.assertIs(item['reused'],reuse)
