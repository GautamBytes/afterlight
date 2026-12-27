"""Explicitly enabled, local studio only. A transcript is an untrusted draft."""

import http.client
import io
import json
import os
import wave
import subprocess
from urllib.parse import urlsplit

MAX_BYTES = 2 * 1024 * 1024
MAX_SECONDS = 20


def enabled():
    if os.getenv("AFTERLIGHT_DEEPGRAM") == "sprite":
        return True
    return os.getenv("AFTERLIGHT_DEEPGRAM") == "1" and bool(
        os.getenv("DEEPGRAM_API_KEY", "").strip()
    )


def clean_wav(data):
    with wave.open(io.BytesIO(data), "rb") as source:
        rate = source.getframerate()
        frames = source.getnframes()
        if (
            source.getnchannels() != 1
            or source.getsampwidth() != 2
            or not 8000 <= rate <= 48000
            or not 0 < frames <= rate * MAX_SECONDS
        ):
            raise ValueError
        pcm = source.readframes(frames)
        if len(pcm) != frames * 2:
            raise ValueError
    # Rebuild the container so filenames, tags and trailing data stay local.
    clip = io.BytesIO()
    with wave.open(clip, "wb") as output:
        output.setparams((1, 2, rate, 0, "NONE", ""))
        output.writeframes(pcm)
    return clip.getvalue()


def gateway_path():
    try:
        result = subprocess.run(
            ["sprite-env", "connectors", "find", "deepgram"],
            capture_output=True, timeout=8, check=True,
        )
        discovery = json.loads(result.stdout)
        connector = discovery["connector"]
        url = urlsplit(connector["gateway_base_url"])
        if (discovery["match"] == "connected" and connector["provider"] == "deepgram"
                and url.scheme == "http" and url.netloc == "sprite.internal"
                and not url.query and not url.fragment and ".." not in url.path.split("/")):
            return url.path.rstrip("/")
    except (subprocess.SubprocessError, OSError, KeyError, ValueError, TypeError, AttributeError):
        pass
    raise ValueError("Deepgram connector unavailable")


def transcribe(clip):
    headers = {"Content-Type": "audio/wav"}
    if os.getenv("AFTERLIGHT_DEEPGRAM") == "sprite":
        prefix = gateway_path()
        connection = http.client.HTTPConnection("sprite.internal", timeout=15)
    else:
        prefix = ""
        connection = http.client.HTTPSConnection("api.deepgram.com", timeout=15)
        headers["Authorization"] = "Token " + os.environ["DEEPGRAM_API_KEY"].strip()
    path = "/listen" if prefix.endswith("/v1") else "/v1/listen"
    try:
        connection.request(
            "POST", prefix + path + "?model=nova-3&language=en&punctuate=true",
            body=clip, headers=headers,
        )
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError
        data = json.loads(response.read(131072))
        text = data["results"]["channels"][0]["alternatives"][0]["transcript"]
        if not isinstance(text, str) or not text.strip() or len(text) > 300:
            raise ValueError
        return text.strip()
    finally:
        connection.close()


def handle(handler, host):
    headers = handler.headers
    if (
        headers.get("Host") != host
        or headers.get("Origin") != "http://" + host
        or headers.get("X-Afterlight-Consent") != "transcribe-once"
        or headers.get_content_type() != "audio/wav"
        or "Transfer-Encoding" in headers
    ):
        return handler.send_data({"error": "Choose a WAV and consent first."}, 403)
    if not enabled():
        return handler.send_data({"error": "Deepgram is disabled."}, 403)
    try:
        size = int(headers.get("Content-Length", "0"))
        if not 0 < size <= MAX_BYTES:
            raise ValueError
        data = handler.rfile.read(size)
        if len(data) != size:
            raise ValueError
        clip = clean_wav(data)
    except (EOFError, ValueError, wave.Error, OSError):
        return handler.send_data(
            {"error": "Use a mono 16-bit PCM WAV up to 20 seconds and 2 MiB."}, 400
        )
    try:
        draft = transcribe(clip)
    except (ValueError, KeyError, TypeError, IndexError, OSError, http.client.HTTPException):
        return handler.send_data(
            {"error": "No usable transcript. Type the note or try a shorter clip."}, 502
        )
    return handler.send_data({"draft": draft})
