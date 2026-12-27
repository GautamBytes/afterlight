import http.client
import io
import json
import os
import threading
import unittest
import wave
from unittest.mock import patch

import server
from note_gate import classify


def wav(seconds=1):
    data = io.BytesIO()
    with wave.open(data, "wb") as out:
        out.setparams((1, 2, 8000, 0, "NONE", ""))
        out.writeframes(bytes(16000 * seconds))
    return data.getvalue()


class QuietStudio(server.Studio):
    def log_message(self, *args):
        pass


class VoiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), QuietStudio)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.host = "127.0.0.1:" + str(cls.httpd.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join()

    def setUp(self):
        self.enterContext(patch.dict(os.environ, AFTERLIGHT_DEEPGRAM="1", DEEPGRAM_API_KEY="fixture"))
        self.api = self.enterContext(patch("voice_note.http.client.HTTPSConnection"))
        self.response = self.api.return_value.getresponse.return_value
        self.response.status = 200
        self.response.read.return_value = json.dumps({
            "results": {"channels": [{"alternatives": [{"transcript": "Do not deliver."}]}]}
        }).encode()

    def request(self, data=None, consent="transcribe-once", origin=None):
        con = http.client.HTTPConnection(self.host, timeout=3)
        headers = {"Content-Type":"audio/wav","Origin":origin or "http://" + self.host}
        if consent:
            headers["X-Afterlight-Consent"] = consent
        try:
            con.request("GET" if data is None else "POST", "/api/voice-note", data, headers)
            response = con.getresponse()
            return response.status, json.loads(response.read())
        finally:
            con.close()

    def test_disabled(self):
        for key in ("AFTERLIGHT_DEEPGRAM", "DEEPGRAM_API_KEY"):
            with patch.dict(os.environ, {key:""}):
                self.assertEqual(self.request(), (200, {"enabled":False}))
                self.assertEqual(self.request(wav())[0], 403)
        self.api.assert_not_called()

    def test_rejected_before_send(self):
        self.assertEqual(self.request(wav(), consent=None)[0], 403)
        self.assertEqual(self.request(wav(), origin="https://example.com")[0], 403)
        for bad in (b"malformed", wav(21), wav()[:-10], wav(0)):
            self.assertEqual(self.request(bad)[0], 400)
        self.api.assert_not_called()

    def test_approval_is_separate(self):
        self.assertEqual(self.request(), (200, {"enabled": True}))
        code, result = self.request(wav() + b"private metadata")
        self.assertEqual(code, 200)
        self.assertEqual(result, {"draft":"Do not deliver."})
        self.assertEqual(classify(result["draft"]), "hold")
        self.api.assert_called_once_with("api.deepgram.com", timeout=15)
        kwargs = self.api.return_value.request.call_args.kwargs
        self.assertEqual(kwargs["body"], wav())
        self.assertEqual(kwargs["headers"]["Authorization"], "Token fixture")

    def test_unusable_response(self):
        for text in ("", "Do not " * 60, None):
            self.response.read.return_value = json.dumps({
                "results":{"channels":[{"alternatives":[{"transcript":text}]}]}
            }).encode()
            code, result = self.request(wav())
            self.assertEqual(code, 502)
            self.assertNotIn("draft", result)
        self.response.status = 401
        self.assertEqual(self.request(wav())[0], 502)
