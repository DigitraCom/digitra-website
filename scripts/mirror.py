#!/usr/bin/env python3
"""Mirror the (already statically built) Gatsby site digitra.com into ./public.

Usage: python3 -I scripts/mirror.py [output_dir]

- Seeds from the sitemap plus well-known Gatsby files.
- Follows links in HTML, CSS, JS and page-data JSON (same host only).
- Resolves webpack async chunks from webpack-runtime-*.js.
- Undoes Cloudflare Rocket Loader rewriting in saved HTML.
"""
import json
import os
import re
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ORIGIN = "https://digitra.com"
HOSTS = {"digitra.com", "www.digitra.com"}
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "public")
UA = "Mozilla/5.0 (X11; Linux x86_64) static-mirror"

SEEDS = [
    "/", "/404/", "/404.html", "/robots.txt", "/sitemap-index.xml", "/sitemap-0.xml",
    "/rss.xml", "/manifest.webmanifest", "/favicon.ico", "/favicon-32x32.png",
    "/page-data/app-data.json", "/page-data/index/page-data.json",
    "/page-data/404/page-data.json", "/page-data/404.html/page-data.json",
    "/chunk-map.json", "/webpack.stats.json",
]

lock = threading.Lock()
seen = set()
failed = {}
pool = ThreadPoolExecutor(max_workers=6)
pending = []


def norm(url, base="/"):
    """Return a same-site path (with query) or None."""
    url = url.strip().replace("&amp;", "&")
    if not url or url.startswith(("data:", "mailto:", "tel:", "javascript:", "#")):
        return None
    u = urllib.parse.urlsplit(urllib.parse.urljoin(ORIGIN + base, url))
    if u.scheme not in ("http", "https") or u.hostname not in HOSTS:
        return None
    path = u.path or "/"
    if path.startswith("/cdn-cgi/") or re.search(r"[\s<>\"']|&quot;|&lt;|&gt;", urllib.parse.unquote(path)):
        return None
    return path + ("?" + u.query if u.query else "")


def local_file(path, is_html):
    path = urllib.parse.unquote(path.split("?")[0])
    if path.endswith("/"):
        path += "index.html"
    elif is_html and not os.path.splitext(path)[1]:
        path += "/index.html"
    full = os.path.normpath(os.path.join(OUT, path.lstrip("/")))
    if not full.startswith(OUT):
        raise ValueError("path escapes output dir: " + path)
    return full


def enqueue(path):
    if path is None:
        return
    key = path.split("?")[0] if not path.split("?")[0].endswith((".png", ".ico")) else path
    with lock:
        if key in seen:
            return
        seen.add(key)
        pending.append(pool.submit(fetch, path))


def undo_rocket_loader(html):
    html = re.sub(r'<script[^>]*src="/cdn-cgi/[^"]*rocket-loader[^"]*"[^>]*></script>', "", html)
    html = re.sub(r'type="[0-9a-f]{24}-(text/javascript|module)"',
                  lambda m: 'type="module"' if m.group(1) == "module" else 'type="text/javascript"', html)
    html = re.sub(r'\sdata-cf-settings="[^"]*"', "", html)
    html = re.sub(r'\sdata-cfasync="false"', "", html)
    return html


ATTR_RE = re.compile(r'(?:href|src|poster|data-src)\s*=\s*"([^"]+)"|content\s*=\s*"((?:https?://|/)[^"]+)"')
SRCSET_RE = re.compile(r'(?:srcset|srcSet|imagesrcset)\s*=\s*"([^"]+)"')
CSSURL_RE = re.compile(r'url\(\s*[\'"]?([^\'")]+)[\'"]?\s*\)')
STR_PATH_RE = re.compile(r'(?<![\w/])(/(?:static|page-data|icons|_gatsby)/[^"\'()\s\\,]+)')
ABS_RE = re.compile(r'https?://(?:www\.)?digitra\.com(/[^"\'\s<>\\)]*)')
LOC_RE = re.compile(r"<loc>([^<]+)</loc>")


def page_data_for(path):
    p = urllib.parse.unquote(path.split("?")[0]).strip("/")
    if p.endswith("index.html"):
        p = p[: -len("index.html")].strip("/")
    return "/page-data/" + (p or "index") + "/page-data.json"


def extract(path, ctype, body):
    links = set()
    text = body.decode("utf-8", "replace")
    if "html" in ctype:
        for a, b in ATTR_RE.findall(text):
            links.add(norm(a or b, path))
        for s in SRCSET_RE.findall(text):
            for part in s.split(","):
                links.add(norm(part.strip().split(" ")[0], path))
        links.add(page_data_for(path))
    if "css" in ctype or "html" in ctype:
        for m in CSSURL_RE.findall(text):
            links.add(norm(m, path))
    if "javascript" in ctype and "webpack-runtime" in path:
        names = re.search(r"\.u=function\(e\)\{return\(\{([^}]*)\}\[e\]\|\|e\)\+\"-\"\+\{([^}]*)\}", text)
        if names:
            n = dict(re.findall(r'(\d+):"([^"]+)"', names.group(1)))
            for cid, h in re.findall(r'(\d+):"([^"]+)"', names.group(2)):
                links.add("/" + n.get(cid, cid) + "-" + h + ".js")
        else:
            print("WARN: could not parse webpack runtime chunk map", file=sys.stderr)
    if "json" in ctype or path.endswith(".json"):
        try:
            data = json.loads(text)
            for h in data.get("staticQueryHashes", []) or []:
                links.add("/page-data/sq/d/" + str(h) + ".json")
            for h in data.get("sliceHashes", {}).values() if isinstance(data.get("sliceHashes"), dict) else []:
                links.add("/page-data/sq/d/" + str(h) + ".json")
        except (ValueError, AttributeError):
            pass
        # Internal page links inside page content (e.g. "/pt/article/...")
        for m in re.findall(r'(?:href=\\?"|"(?:to|slug|path|url|link)":")(/[a-zA-Z0-9][^"\\#?]*)', text):
            links.add(norm(m))
    if "xml" in ctype:
        for m in LOC_RE.findall(text):
            links.add(norm(m))
    for m in STR_PATH_RE.findall(text):
        links.add(norm(m))
    for m in ABS_RE.findall(text):
        links.add(norm(m))
    return links


def fetch(path):
    url = ORIGIN + urllib.parse.quote(path, safe="/?=&%:@+,;~-._")
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
            ctype = r.headers.get("Content-Type", "")
            final = urllib.parse.urlsplit(r.geturl())
    except urllib.error.HTTPError as e:
        if e.code in (301, 302, 307, 308) and e.headers.get("Location"):
            with lock:
                failed[path] = f"{e.code} -> {e.headers['Location']}"
            enqueue(norm(e.headers["Location"], path))
            return
        with lock:
            failed[path] = e.code
        if path in ("/404/", "/404.html") and e.code == 404:
            body, ctype, final = e.read(), e.headers.get("Content-Type", ""), urllib.parse.urlsplit(url)
        else:
            return
    except Exception as e:  # noqa: BLE001
        with lock:
            failed[path] = repr(e)
        return
    if final.hostname not in HOSTS:
        with lock:
            failed[path] = "redirected off-site to " + final.geturl()
        return
    is_html = "text/html" in ctype
    # Avoid saving soft-404 HTML for asset-looking paths
    if is_html and re.search(r"\.(js|json|css|png|jpe?g|webp|svg|gif|ico|woff2?|xml|txt|webmanifest)$", path.split("?")[0]):
        with lock:
            failed[path] = "html instead of asset"
        return
    dest = local_file(path, is_html)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if is_html:
        body = undo_rocket_loader(body.decode("utf-8", "replace")).encode("utf-8")
    with open(dest, "wb") as f:
        f.write(body)
    for link in extract(path, ctype, body):
        enqueue(link)


def main():
    os.makedirs(OUT, exist_ok=True)
    for s in SEEDS:
        enqueue(s)
    while True:
        with lock:
            todo = [f for f in pending if not f.done()]
        if not todo:
            break
        for f in todo:
            f.result()
    pool.shutdown()
    report = {k: v for k, v in sorted(failed.items())}
    with open(os.path.join(os.path.dirname(OUT), "mirror-report.json"), "w") as f:
        json.dump({"fetched": len(seen) - len(failed), "failed": report}, f, indent=2)
    print(f"fetched ~{len(seen) - len(failed)} URLs, {len(failed)} failed (see mirror-report.json)")


if __name__ == "__main__":
    main()
