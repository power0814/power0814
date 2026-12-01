"""Local server for the diptych, no API key needed.

Serves the astigma folder and answers  /api/shorts  with a batch of random
YouTube Shorts ids.  It reads YouTube's own search results page for a random
three-letter query from the Babel alphabet plus "#shorts", keeps the links
that point at /shorts/<id>, and drops videos whose owners disabled embedding
(checked through YouTube's public oEmbed endpoint).

    cd astigma && python3 diptych/server.py      # http://localhost:8000/diptych/
"""

import argparse
import json
import random
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # the astigma folder
LETTERS = "abcdefghijlmnoprstuvyz"                     # Babel's 22 letters
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
    "Cookie": "SOCS=CAI; CONSENT=YES+1",               # skip the EU consent page
}
SHORTS_RE = re.compile(r"/shorts/([A-Za-z0-9_-]{11})")
MIN_GAP = 2.0          # seconds between requests to YouTube

seen = set()
lock = threading.Lock()
last_fetch = 0.0


def get(url, timeout=15):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def embeddable(vid):
    url = ("https://www.youtube.com/oembed?format=json&url=" +
           urllib.parse.quote(f"https://www.youtube.com/shorts/{vid}"))
    try:
        get(url, timeout=8)
        return True
    except (urllib.error.URLError, TimeoutError):
        return False                 # 401 = embedding disabled, 404 = gone


def batch():
    """One search → a shuffled list of new, embeddable Shorts."""
    global last_fetch
    with lock:
        wait = MIN_GAP - (time.time() - last_fetch)
        if wait > 0:
            time.sleep(wait)
        last_fetch = time.time()
    q = "".join(random.choice(LETTERS) for _ in range(3))
    html = get("https://www.youtube.com/results?" +
               urllib.parse.urlencode({"search_query": f"{q} #shorts"}))
    ids = [v for v in dict.fromkeys(SHORTS_RE.findall(html)) if v not in seen]
    with ThreadPoolExecutor(8) as ex:
        ok = [v for v, e in zip(ids, ex.map(embeddable, ids)) if e]
    seen.update(ids)
    random.shuffle(ok)
    return {"query": q, "items": [{"id": v, "q": q} for v in ok],
            "found": len(ids)}


class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?")[0] != "/api/shorts":
            return super().do_GET()
        try:
            body, code = batch(), 200
        except Exception as e:                       # network, layout change
            body, code = {"error": f"{type(e).__name__}: {e}"}, 502
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        if "/api/" in self.path or (args and str(args[1])[:1] in "45"):
            super().log_message(fmt, *args)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    a = ap.parse_args()
    srv = ThreadingHTTPServer((a.host, a.port),
                              partial(Handler, directory=str(ROOT)))
    print(f"http://localhost:{a.port}/diptych/   (Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
