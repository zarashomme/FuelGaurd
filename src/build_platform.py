"""Build the FuelGuard platform from results/compare.json (run compare.py first).

Writes dashboard/index.html and docs/index.html (for GitHub Pages). All data is embedded, so the
page works offline. Money scales in proportion to gallons (checked at 250 and 400 gal/week in
compare.py), so the page rescales from the 308 gal/week base.
The earlier 2022-2026 platform is archived in dashboard/phase2 (src/build_platform_phase2.py).
"""
import json
import os
import shutil

ROOT = os.path.join(os.path.dirname(__file__), "..")


def main():
    R = json.load(open(os.path.join(ROOT, "results", "compare.json")))
    js = json.dumps(R, separators=(",", ":"))
    tpl = open(os.path.join(ROOT, "dashboard", "template.html"), encoding="utf-8").read()
    html = tpl.replace("/*__DATA__*/{}", js.replace("</", "<\\/"))
    for out in (os.path.join(ROOT, "dashboard", "index.html"), os.path.join(ROOT, "docs", "index.html")):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "w", encoding="utf-8").write(html)
    os.makedirs(os.path.join(ROOT, "docs", "phase2"), exist_ok=True)
    shutil.copy(os.path.join(ROOT, "dashboard", "phase2", "index.html"), os.path.join(ROOT, "docs", "phase2", "index.html"))
    print("platform bytes", len(html))


if __name__ == "__main__":
    main()
