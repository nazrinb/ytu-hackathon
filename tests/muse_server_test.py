"""End-to-end test of the Meta Muse connection, with a fake Muse API.

Starts a stand-in for the Meta Model API, runs server/server.js against it,
then checks the routes and drives the app in headless Chromium: a typed tutor
question, a photo question, a spoken command through a fake microphone,
and the AI engine label. No real key is used.

    python tests/muse_server_test.py
"""
import base64
import json
import os
import pathlib
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOCK_PORT, APP_PORT = 8799, 8788
seen = []

# 8x8 red PNG
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAAEklEQVR4nGP4z8CAFWEXHbQSACj/P8Fu7N9hAAAAAElFTkSuQmCC"
)


class FakeMuse(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        seen.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
        if self.path == "/v1/chat/completions":
            last = body["messages"][-1]["content"]
            has_image = isinstance(last, list) and any(p.get("type") == "image_url" for p in last)
            text = "The photo says: EXIT." if has_image else "Mock Muse says hi."
            out = {"choices": [{"message": {"role": "assistant", "content": text}}]}
        elif self.path == "/v1/audio/transcriptions":
            out = {"text": "show progress"}
        else:
            self.send_response(404)
            self.end_headers()
            return
        data = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def post(path, obj):
    req = urllib.request.Request(
        f"http://127.0.0.1:{APP_PORT}{path}", data=json.dumps(obj).encode(),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


def main():
    mock = HTTPServer(("127.0.0.1", MOCK_PORT), FakeMuse)
    threading.Thread(target=mock.serve_forever, daemon=True).start()
    env = dict(os.environ, MUSE_API_KEY="test-key", MUSE_BASE_URL=f"http://127.0.0.1:{MOCK_PORT}/v1",
               MUSE_TRANSCRIBE="on", PORT=str(APP_PORT), HOST="127.0.0.1")
    app = subprocess.Popen(["node", str(ROOT / "server" / "server.js")], env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    failures = []
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{APP_PORT}/api/muse/status", timeout=1)
                break
            except Exception:
                time.sleep(0.1)

        status = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{APP_PORT}/api/muse/status").read())
        if status != {"chat": True, "transcribe": True, "model": "muse-spark-1.3"}:
            failures.append(f"status: {status}")
        if post("/api/muse/chat", {"messages": [{"role": "user", "content": "hi"}]}).get("text") != "Mock Muse says hi.":
            failures.append("chat route")
        if post("/api/muse/transcribe", {"audio": "UklGRg==", "format": "wav"}).get("text") != "show progress":
            failures.append("transcribe route")
        if seen and seen[0]["auth"] != "Bearer test-key":
            failures.append("API key not sent upstream")
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{APP_PORT}/server/server.js")
            failures.append("server code is publicly served")
        except urllib.error.HTTPError as e:
            if e.code != 404:
                failures.append(f"server code request gave {e.code}")

        img = ROOT / "tests" / ".tmp-photo.png"
        img.write_bytes(PNG)
        with sync_playwright() as p:
            b = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
            page = b.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{APP_PORT}/#tutor")
            page.wait_for_function("document.querySelector('#ai-engine').textContent.includes('Muse')", timeout=5000)
            page.fill("#t-in", "Explain dot 1")
            page.click("#t-form button[type=submit]")
            page.wait_for_function("document.querySelector('#t-log').textContent.includes('Mock Muse says hi.')", timeout=5000)
            page.set_input_files("#t-photo", str(img))
            page.wait_for_selector("#t-img:not([hidden])", timeout=5000)
            page.click("#t-form button[type=submit]")
            page.wait_for_function("document.querySelector('#t-log').textContent.includes('The photo says: EXIT.')", timeout=5000)
            page.keyboard.press("Escape")

            # Voice command through Muse Voice Transcribe, using Chromium's fake microphone
            page.goto(f"http://127.0.0.1:{APP_PORT}/#home")
            page.wait_for_function("document.querySelector('#ai-engine').textContent.includes('Muse')", timeout=5000)
            page.click("#main")
            page.keyboard.press("v")
            page.wait_for_function("location.hash === '#progress'", timeout=15000)

            page.goto(f"http://127.0.0.1:{APP_PORT}/#access")
            page.wait_for_timeout(400)
            if "Muse" not in page.text_content("#engine-note"):
                failures.append("engine note does not mention Muse")
            failures += [f"script error: {e}" for e in errors]
            b.close()
        img.unlink(missing_ok=True)
        wavs = [base64.b64decode(s["body"]["input_audio"]["data"]) for s in seen
                if s["path"] == "/v1/audio/transcriptions" and s["body"]["input_audio"]["data"] != "UklGRg=="]
        if not wavs:
            failures.append("no recording reached Muse Voice Transcribe")
        elif not (wavs[0][:4] == b"RIFF" and int.from_bytes(wavs[0][24:28], "little") == 16000 and len(wavs[0]) > 16000):
            failures.append("recording is not a 16 kHz WAV")
        chats = [s for s in seen if s["path"] == "/v1/chat/completions"]
        if not any(isinstance(s["body"]["messages"][-1]["content"], list) for s in chats):
            failures.append("photo was not sent to Muse as image input")
        if any(s["body"]["model"] != "muse-spark-1.3" for s in chats):
            failures.append("wrong model id sent")
    finally:
        app.terminate()
        mock.shutdown()

    if failures:
        print("FAILED")
        for f in failures:
            print(" -", f)
        print(app.stdout.read() if app.stdout else "")
        sys.exit(1)
    print("OK - Muse chat, photo reading and spoken commands work")


if __name__ == "__main__":
    main()
