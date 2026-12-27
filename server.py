import base64
import voice_note
import hashlib
import json
import mimetypes
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from urllib.parse import urlsplit
from uuid import uuid4

from afterlight import ALBUM, BASE, rehearse
from box_source import BoxError
from personal import DuplicateUpload, personal
from relay import Relay
from strategy import lab

# PDFium requires serialized access within one process.
PDF_LOCK = Lock()

from albumwatch import Desk

relay = None
desk = None
RUNS = BASE / "runs"


class Studio(BaseHTTPRequestHandler):
    def send_data(self, data, status=200, kind="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        policy = "img-src 'self' blob: data:; "
        if urlsplit(self.path).path in (
            "/proof/fly/index.html",
            "/proof/selected/index.html",
        ):
            js = data.split(b"<script>", 1)[1].split(b"</script>", 1)[0]
            signature = base64.b64encode(hashlib.sha256(js).digest()).decode()
            policy = f"img-src data:; script-src 'sha256-{signature}'; "
        self.send_header(
            "Content-Security-Policy",
            policy
            + "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            return self.send_data({}, 403)
        if path == "/api/voice-note":
            return self.send_data({"enabled": not (desk or relay) and voice_note.enabled()})
        if path in ("/judge", "/judge/"):
            path = "/judge/index.html" if path.endswith("/") else path
            if path == "/judge":
                self.send_response(302)
                self.send_header("Location", "/judge/")
                self.end_headers()
                return
        if re.fullmatch(
            r"/judge/(?:index\.html|darkroom\.css|real\.css|real\.js|trial\.js|lab\.js|album\.js|CREDITS\.md|media/(?:(?:vows|display|italic|body)\.woff2|note\.wav|story\.mp4|uncut\.webm|receipt\.json|album\.pdf|story\.vtt))",
            path,
        ):
            file = BASE / path[1:]
            if file.is_file():
                return self.send_data(
                    file.read_bytes(),
                    kind=mimetypes.guess_type(file.name)[0]
                    or "application/octet-stream",
                )
            return self.send_data({}, 404)
        if path == "/api/desk":
            if not desk:
                return self.send_data(
                    {"error": "Requires a private Sprite session."}, 403
                )
            return self.send_data(desk.state)
        if path.startswith("/desk-files/"):
            if not desk or not re.fullmatch(
                r"/desk-files/[0-9a-f]{32}/(?:[ab][0-9]{1,2}\.jpg|after\.pdf)", path
            ):
                return self.send_data({}, 404)
            with PDF_LOCK:
                _, _, key, name = path.split("/")
                if (
                    not desk.out
                    or key != desk.state["run"]
                    or not (desk.out / name).is_file()
                ):
                    return self.send_data({}, 404)
                content = (desk.out / name).read_bytes()
            return self.send_data(content, kind=mimetypes.guess_type(name)[0])
        if path == "/" and desk:
            path = "/desk.html"
        if path == "/api/album":
            return self.send_data(dict(ALBUM, live=bool(relay)))
        if path == "/api/watch":
            return self.send_data(relay.status() if relay else {"active": False})
        if path in (
            "/",
            "/index.html",
            "/studio.css",
            "/atelier.css",
            "/studio.js",
            "/voice-note.js",
            "/live.html",
            "/watch.html",
            "/strategy.html",
            "/strategy.js",
            "/strategy.css",
            "/desk.html",
            "/desk.js",
            "/desk.css",
            "/personal.html",
            "/personal.css",
            "/personal.js",
        ):
            p = BASE / "web" / (path[1:] or "index.html")
        elif re.fullmatch(
            r"/proof/(?:Afterlight-watch[.](?:mp4|vtt)|watch/(?:reference[.]json|(?:session|edition8)/(?:album[.]pdf|recording[.]webm|(?:ready|blocked|saved)[.]png|(?:readback|saved|away|blocked|notes|timing)[.]json)))",
            path,
        ):
            p = BASE / path[1:]
        elif re.fullmatch(
            r"/proof/live-studio/(?:saved[.]png|(?:delivery|initial|monitor|readback|run)[.]json|(?:before|after)[.]pdf|recording[.]webm)",
            path,
        ):
            p = BASE / path[1:]
        elif re.fullmatch(
            r"/proof/(?:fly|selected)/(?:index[.]html|(?:before|after)[.]pdf|(?:selective|strict|report|receipt|same-name|old-edit|no-source)[.]json)",
            path,
        ):
            p = BASE / path[1:]
        elif re.fullmatch(
            r"/sample/[1-6]\.jpg|/runs/[a-f0-9]{32}/(?:report\.json|(?:before|after)\.pdf|[ab][0-5]\.jpg)",
            path,
        ):
            p = BASE / path[1:]
        else:
            return self.send_data({}, 404)
        if not p.is_file():
            return self.send_data({}, 404)
        self.send_data(p.read_bytes(), kind=mimetypes.guess_type(p.name)[0])

    def do_POST(self):
        host = f"127.0.0.1:{self.server.server_port}"
        if self.path == "/api/voice-note":
            if desk or relay:
                return self.send_data({"error": "Local studio only."}, 403)
            return voice_note.handle(self, host)
        if (
            self.path
            not in (
                "/api/run",
                "/api/strategy",
                "/api/personal",
                "/api/desk/start",
                "/api/desk/save",
                "/api/desk/stop",
                "/api/deliver",
                "/api/watch",
            )
            or self.headers.get("Host") != host
            or self.headers.get("Origin", "http://" + host) != "http://" + host
            or self.headers.get_content_type() != "application/json"
        ):
            return self.send_data(
                {"error": "Only same-origin studio requests are allowed."}, 403
            )
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if (
                not 0
                < size
                <= (
                    48 * 1024**2
                    if self.path == "/api/personal"
                    else 131072
                    if self.path == "/api/desk/start"
                    else 8192
                )
            ):
                raise ValueError
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError
            if self.path == "/api/strategy":
                if desk or relay:
                    return self.send_data({"error": "Use the local studio."}, 403)
                with PDF_LOCK:
                    answer = lab(
                        data.get("note", ""), data["scenario"], RUNS / uuid4().hex
                    )
                return self.send_data(answer)
            if self.path.startswith("/api/desk/"):
                if not desk or self.headers.get("Origin") != "http://" + host:
                    return self.send_data(
                        {"error": "Private Sprite session required."}, 403
                    )
                with PDF_LOCK:
                    if self.path.endswith("/start"):
                        result = desk.launch(data)
                    elif self.path.endswith("/stop"):
                        result = desk.stop()
                    else:
                        result = desk.save(data["id"])
                return self.send_data(result)
            if self.path in ("/api/deliver", "/api/watch"):
                if not relay or self.headers.get("Origin") != "http://" + host:
                    return self.send_data(
                        {"error": "Private Sprite session required."}, 403
                    )
                with PDF_LOCK:
                    response = (
                        relay.send(data["id"])
                        if self.path == "/api/deliver"
                        else relay.arm(data["id"])
                    )
                return self.send_data(response)
            if self.path == "/api/personal":
                if relay:
                    return self.send_data(
                        {"error": "Personal files stay on the local studio."}, 403
                    )
                with PDF_LOCK:
                    answer = personal(data)
                return self.send_data(answer)
            out = RUNS / uuid4().hex
            with PDF_LOCK:
                if relay:
                    r = relay.run(data, out)
                else:
                    r = rehearse(
                        data["faults"],
                        data.get("note", ""),
                        out,
                        reviewed_note=data.get("reviewedNote"),
                    )
            prefix = "/runs/" + out.name + "/"
            for key in ("beforePdf", "afterPdf", "report"):
                if r[key]:
                    r[key] = prefix + r[key]
            for p in r["pages"]:
                for key in ("before", "after"):
                    if p[key]:
                        p[key] = prefix + p[key]
            self.send_data(r)
        except BoxError as error:
            return self.send_data({"error": str(error)}, 409)
        except DuplicateUpload as error:
            return self.send_data({"error": str(error)}, 400)
        except (ValueError, KeyError, TypeError):
            self.send_data({"error": "Invalid rehearsal settings."}, 400)
        except Exception:
            self.send_data(
                {"error": "Proof could not be verified. No release authorized."}, 500
            )


if __name__ == "__main__":
    RUNS.mkdir(mode=0o700, exist_ok=True)
    import argparse

    opts = argparse.ArgumentParser()
    opts.add_argument("--port", type=int, default=48637)
    opts.add_argument("--sprite-archive")
    opts.add_argument("--desk", action="store_true")
    args = opts.parse_args()
    if args.desk:
        desk = Desk(
            (BASE / "archive").read_text().strip(),
            (BASE / "destination").read_text().strip(),
            PDF_LOCK,
        )
    if args.sprite_archive:
        relay = Relay(args.sprite_archive, BASE / "destination", RUNS, PDF_LOCK)
    ThreadingHTTPServer(("127.0.0.1", args.port), Studio).serve_forever()
