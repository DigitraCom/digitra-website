#!/usr/bin/env python3
"""Make the mirrored site independent of Cloudflare zone features.

Usage: python3 -I scripts/postprocess.py [public_dir]

- Decodes Cloudflare Email Obfuscation back to plain mailto: links / text.
- Removes the email-decode.min.js script tag.
- Removes the Cloudflare Web Analytics beacon injected by the zone.
- Creates /404.html (what Cloudflare Pages serves for missing paths).
"""
import os
import re
import shutil
import sys

OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "public")


def cf_decode(hexstr):
    key = int(hexstr[:2], 16)
    return "".join(chr(int(hexstr[i:i + 2], 16) ^ key) for i in range(2, len(hexstr), 2))


def fix(html):
    html = re.sub(r'<script[^>]*src="/cdn-cgi/scripts/[^"]*email-decode[^"]*"[^>]*></script>', "", html)
    html = re.sub(r'<script[^>]*static\.cloudflareinsights\.com[^>]*></script>', "", html)
    html = re.sub(r'<span class="__cf_email__" data-cfemail="([0-9a-f]+)">[^<]*</span>',
                  lambda m: cf_decode(m.group(1)), html)
    html = re.sub(r'href="/cdn-cgi/l/email-protection#([0-9a-f]+)"',
                  lambda m: 'href="mailto:' + cf_decode(m.group(1)) + '"', html)
    return html


changed = 0
for root, _, files in os.walk(OUT):
    for name in files:
        if not name.endswith(".html"):
            continue
        p = os.path.join(root, name)
        with open(p, encoding="utf-8") as f:
            src = f.read()
        new = fix(src)
        if new != src:
            with open(p, "w", encoding="utf-8") as f:
                f.write(new)
            changed += 1

src404 = os.path.join(OUT, "404", "index.html")
if os.path.exists(src404):
    shutil.copyfile(src404, os.path.join(OUT, "404.html"))

print(f"patched {changed} HTML files")
left = [os.path.join(r, n) for r, _, fs in os.walk(OUT) for n in fs
        if n.endswith(".html") and "cdn-cgi" in open(os.path.join(r, n), encoding="utf-8").read()]
print("files still referencing /cdn-cgi/:", left or "none")
