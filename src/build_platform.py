"""Build the FuelGuard platform from results/compare.json (run compare.py first).

Writes docs/index.html (served by GitHub Pages) from dashboard/template.html. All data is embedded,
so the page works offline. Money scales in proportion to gallons (checked at 250 and 400 gal/week in
compare.py), so the page rescales from the 308 gal/week base.
"""
import json
import os

ROOT = os.path.join(os.path.dirname(__file__), "..")


def main():
    R = json.load(open(os.path.join(ROOT, "results", "compare.json")))
    js = json.dumps(R, separators=(",", ":"))
    tpl = open(os.path.join(ROOT, "dashboard", "template.html"), encoding="utf-8").read()
    html = tpl.replace("/*__DATA__*/{}", js.replace("</", "<\\/"))
    out = os.path.join(ROOT, "docs", "index.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w", encoding="utf-8").write(html)
    print("platform bytes", len(html))


if __name__ == "__main__":
    main()
