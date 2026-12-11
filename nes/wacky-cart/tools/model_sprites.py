#!/usr/bin/env python3
"""Export the kart sprites from the 3D model (shared/wacky-cart/kart.html) to art/kart-sprites.json.

  python3 tools/model_sprites.py [OUT.json]

Runs the model page in headless Chrome with ?export=1, which renders every driver at every
view and size (big heads, the page's camera height) and puts the result in the page as
JSON; this reads it back with --dump-dom. tools/gfx.py builds the game's kart sprites from
the JSON, so building doesn't need Chrome: rerun this after changing the model.
"""
import html
import json
import os
import re
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
page = os.path.join(here, "..", "..", "..", "shared", "wacky-cart", "kart.html")
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "art", "kart-sprites.json")
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
dom = subprocess.run([CHROME, "--headless=new", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                      "--virtual-time-budget=20000", "--dump-dom",
                      "file://" + os.path.abspath(page) + "?export=1"],
                     capture_output=True, text=True, timeout=180).stdout
found = re.findall(r'<pre id="export">(\{.*?)</pre>', dom, re.S)   # (the page's source mentions the tag too)
if not found:
    sys.exit("no export in the page (did three.js load? it comes from a CDN)")
data = json.loads(html.unescape(found[-1]))
with open(out, "w") as fh:            # one sprite per line, so diffs show which changed
    fh.write('{"elevation": %s, "big": true, "views": %s, "drivers": {\n' % (data["elevation"], json.dumps(data["views"])))
    names = list(data["drivers"])
    for i, name in enumerate(names):
        fh.write('  "%s": [\n' % name)
        views = data["drivers"][name]
        for v, sizes in enumerate(views):
            fh.write("    [\n")
            for s, rows in enumerate(sizes):
                fh.write("      " + json.dumps(rows) + ("," if s < len(sizes) - 1 else "") + "\n")
            fh.write("    ]" + ("," if v < len(views) - 1 else "") + "\n")
        fh.write("  ]" + ("," if i < len(names) - 1 else "") + "\n")
    fh.write("}}\n")
print(f"{out}: {len(names)} drivers x {len(data['views'])} views x {len(data['drivers'][names[0]][0])} sizes, camera {data['elevation']} degrees")
