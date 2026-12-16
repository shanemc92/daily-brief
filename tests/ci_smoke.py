#!/usr/bin/env python3
"""End-to-end smoke test: the real digest.py against a stub Ollama and a local feed, no internet.

    python tests/ci_smoke.py                       # runs `python digest.py` directly
    python tests/ci_smoke.py --image daily-brief   # runs the built image the way compose.yaml does:
                                                   # read-only, non-root, all capabilities dropped

Checks: a report is written and escaped; a second run finds nothing new; a run whose report cannot be
written loses nothing (the next run still publishes the stories); and, for an image, `docker stop`
returns at once instead of waiting out the grace period.
"""
import argparse
import email.utils
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MODEL = "stub:1b"


def feed_xml():
    when = email.utils.format_datetime(datetime.now(timezone.utc) - timedelta(minutes=5))
    items = [
        ("Raspberry Pi Zero gets twice as fast", "http://example.test/pi", "The new board doubles the clock speed of the old one"),
        ("Quantum computer factors a number", "http://example.test/q", "Researchers describe the result in a new paper today"),
        ("Hostile <script>alert(1)</script> headline", "http://example.test/a?x=1&y=2", "Text with <b>tags</b> and \"quotes\" in the summary"),
        ("Scripted link", "javascript:alert(1)", "This item has a javascript link and must never be shown"),
    ]
    body = "".join(f"<item><title><![CDATA[{t}]]></title><link>{l}</link><description><![CDATA[{d}]]></description>"
                   f"<pubDate>{when}</pubDate></item>" for t, l, d in items)
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>Stub Feed</title>{body}</channel></rss>'.encode()


class Stub(http.server.BaseHTTPRequestHandler):
    chats = []
    puts = []

    def log_message(self, *a):
        pass

    def reply(self, obj, ctype="application/json"):
        data = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/api/tags":
            self.reply({"models": [{"name": MODEL}]})
        elif self.path == "/feed.xml":
            self.reply(feed_xml(), "application/rss+xml")
        else:
            self.send_error(404)

    def do_PUT(self):  # stands in for the S3 bucket
        body = self.rfile.read(int(self.headers["Content-Length"]))
        Stub.puts.append((self.path, self.headers.get("Authorization", ""), body))
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Stub.chats.append(body)
        section = body["format"]["properties"]["section"]["enum"][0]
        self.reply({"message": {"content": json.dumps({"section": section, "score": 4, "kind": "news"})}})


def reports(folder):
    return sorted(os.path.join(d, f) for d, _, fs in os.walk(folder) for f in fs if f.endswith(".html"))


class Harness:
    def __init__(self, image, port):
        self.image, self.port = image, port
        self.tmp = tempfile.mkdtemp(prefix="brief-smoke-")
        self.config, self.data, self.reports = (os.path.join(self.tmp, n) for n in ("config", "data", "reports"))
        for d in (self.config, self.data, self.reports):
            os.makedirs(d)
            os.chmod(d, 0o777)  # the container runs as uid 1000, not as whoever started this script
        base = f"http://127.0.0.1:{port}"
        self.base = base
        self.write("config/feeds.txt", f"{base}/feed.xml\n")
        self.write("config/interests.md", "## Tech\nGadgets, computers and science.\n\n## Ignore\n- sponsored\n")
        self.env = {"OLLAMA_URL": base, "MODEL": MODEL, "TZ": "UTC", "S3_BUCKET": "brief", "S3_ENDPOINT": base,
                    "S3_ACCESS_KEY": "AKIDEXAMPLE", "S3_SECRET_KEY": "secret", "EPSS": "0"}  # no real network in CI

    def fresh_state(self):
        self.n = getattr(self, "n", 0) + 1
        self.data, self.reports = (os.path.join(self.tmp, f"{d}{self.n}") for d in ("data", "reports"))
        for d in (self.data, self.reports):
            os.makedirs(d)
            os.chmod(d, 0o777)

    def write(self, rel, text):
        with open(os.path.join(self.tmp, rel), "w") as f:
            f.write(text)

    def cmd(self, *args, reports_ro=False, detach=None, scheduled=False, extra_env=None):
        env = dict(self.env, **({"SCHEDULE": "23:59"} if scheduled else {}), **(extra_env or {}))
        if self.image:
            c = ["docker", "run", "--network", "host", "--read-only", "--cap-drop", "ALL",
                 "--security-opt", "no-new-privileges:true", "--tmpfs", "/tmp", "--user", "1000:1000",
                 "-v", f"{self.config}:/config:ro", "-v", f"{self.data}:/data",
                 "-v", f"{self.reports}:/reports" + (":ro" if reports_ro else "")]
            c += ["-d", "--name", detach] if detach else ["--rm"]
            for k, v in env.items():
                c += ["-e", f"{k}={v}"]
            return c + [self.image, *args]
        reports_dir = self.reports
        if reports_ro:  # a folder that cannot be created: its parent is a regular file
            self.write("blocker", "x")
            reports_dir = os.path.join(self.tmp, "blocker", "reports")
        self._env = dict(os.environ, **env, CONFIG_DIR=self.config, DATA_DIR=self.data, REPORT_DIR=reports_dir)
        return [sys.executable, os.path.join(ROOT, "digest.py"), *args]

    def run(self, *args, **kw):
        c = self.cmd(*args, **kw)
        return subprocess.run(c, capture_output=True, text=True, timeout=120, env=None if self.image else self._env)


def check(cond, msg, detail=""):
    if not cond:
        print(f"FAIL: {msg}\n{detail}")
        sys.exit(1)
    print(f"ok: {msg}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", help="docker image to test instead of running digest.py directly")
    args = ap.parse_args()

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Stub)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    h = Harness(args.image, server.server_address[1])
    try:
        # 1. a normal run publishes one escaped report
        r = h.run("--now")
        check(r.returncode == 0, "first run exits 0", r.stdout + r.stderr)
        files = reports(h.reports)
        check(len(files) == 1, "first run wrote one report", r.stdout + r.stderr)
        with open(files[0], encoding="utf-8") as f:
            page = f.read()
        check("Raspberry Pi Zero gets twice as fast" in page and "Quantum computer" in page, "stories are in the report")
        check("alert(1)" not in page and "javascript:" not in page, "hostile markup and the javascript: link are gone")
        check("x=1&amp;y=2" in page and "Content-Security-Policy" in page, "links are escaped and the CSP is present")
        check(all(c["options"]["num_predict"] == 128 and c["options"]["temperature"] == 0 for c in Stub.chats),
              "model calls carry the output cap")

        check(len(Stub.puts) == 1 and Stub.puts[0][0] == "/brief/index.html"
              and Stub.puts[0][1].startswith("AWS4-HMAC-SHA256 Credential=AKIDEXAMPLE/")
              and b"Raspberry Pi Zero" in Stub.puts[0][2], "the report was also PUT to the bucket, signed")

        # 2. the same feed again: nothing new, no second report
        r = h.run("--now")
        check(r.returncode == 0 and len(reports(h.reports)) == 1 and "nothing new" in r.stdout,
              "second run finds nothing new", r.stdout + r.stderr)

        # 2b. flash alerts: the first check only records what the feed holds, the next one finds nothing new
        flash = {"FLASH_FEED": f"{h.base}/feed.xml"}
        r = h.run("--flash", extra_env=flash)
        check(r.returncode == 0 and "existing items recorded" in r.stdout and "flash alert:" not in r.stdout,
              "the first flash check only records the feed", r.stdout + r.stderr)
        r = h.run("--flash", extra_env=flash)
        check(r.returncode == 0 and "flash alert:" not in r.stdout and "recorded" not in r.stdout,
              "a second flash check finds nothing new", r.stdout + r.stderr)
        r = h.run("--flash")
        check(r.returncode != 0 and "FLASH_FEED is not set" in r.stderr, "--flash without FLASH_FEED is refused", r.stdout + r.stderr)

        # 3. a run that cannot write its report fails loudly and loses nothing
        h.fresh_state()  # new data and reports folders: files the container made belong to uid 1000, not us
        r = h.run("--now", reports_ro=True)
        check(r.returncode != 0 and not reports(h.reports), "unwritable reports folder fails the run", r.stdout + r.stderr)
        check(len(Stub.puts) == 1, "nothing is uploaded for a run that failed")
        r = h.run("--now")
        files = reports(h.reports)
        check(r.returncode == 0 and len(files) == 1, "the next run still publishes the stories", r.stdout + r.stderr)
        with open(files[0], encoding="utf-8") as f:
            check("Quantum computer" in f.read(), "nothing was marked as seen by the failed run")
        check(len(Stub.puts) == 2, "the retried run overwrote the bucket object")

        # 4. an image must stop at once on SIGTERM (as PID 1 it would otherwise sit out the 10 s grace period)
        if args.image:
            name = f"brief-smoke-{os.getpid()}"
            r = subprocess.run(h.cmd(detach=name, scheduled=True), capture_output=True, text=True)
            check(r.returncode == 0, "scheduler container starts", r.stderr)
            try:
                for _ in range(20):
                    logs = subprocess.run(["docker", "logs", name], capture_output=True, text=True)
                    if "scheduler on" in logs.stdout + logs.stderr:
                        break
                    time.sleep(0.5)
                check("scheduler on" in logs.stdout + logs.stderr, "scheduler reports it is running", logs.stdout + logs.stderr)
                start = time.monotonic()
                subprocess.run(["docker", "stop", name], capture_output=True, check=True)
                took = time.monotonic() - start
                code = subprocess.run(["docker", "inspect", "-f", "{{.State.ExitCode}}", name],
                                      capture_output=True, text=True).stdout.strip()
                check(took < 5 and code == "0", f"docker stop took {took:.1f}s, exit code {code}")
            finally:
                subprocess.run(["docker", "rm", "-f", name], capture_output=True)
        print("ALL OK")
    finally:
        server.shutdown()
        shutil.rmtree(h.tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
