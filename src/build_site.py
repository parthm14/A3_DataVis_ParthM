"""Build the static website in docs/ from the cleaned data.

Run after clean_data.py:   python src/build_site.py
GitHub Pages then serves the docs/ folder as it is, with no server running.
"""

import hashlib
import json
import re
import shutil
from pathlib import Path

import pandas as pd
import plotly
import plotly.io as pio

ROOT = Path(__file__).resolve().parent.parent
CLEAN = ROOT / "data" / "clean"
SITE = ROOT / "docs"

SECTORS = ["State institutions", "Critical infrastructure", "Social groups"]
ATTACK_TYPES = ["Data theft", "Data theft & Doxing", "Disruption",
                "Hijacking with Misuse", "Hijacking without Misuse", "Ransomware"]


def lookup(values):
    names = list(dict.fromkeys(values))
    index = {name: i for i, name in enumerate(names)}
    return names, [index[v] for v in values]


def export_data():
    incidents = pd.read_csv(CLEAN / "incidents.csv")
    pairs = pd.read_csv(CLEAN / "pairs.csv")

    countries, _ = lookup(list(pairs["attacker"]) + list(pairs["victim"]))
    where = {name: i for i, name in enumerate(countries)}
    actors, _ = lookup(list(incidents["actor_type"]) + list(pairs["actor_type"]))
    which = {name: i for i, name in enumerate(actors)}

    data = {
        "total": len(incidents),
        "countries": countries,
        "actors": actors,
        "incidents": {
            "year": incidents["year"].astype(int).tolist(),
            "attributed": incidents["attributed"].astype(int).tolist(),
            "actor": [which[a] for a in incidents["actor_type"]],
        },
        "pairs": {
            "id": pairs["incident_id"].astype(int).tolist(),
            "year": pairs["year"].astype(int).tolist(),
            "attacker": [where[a] for a in pairs["attacker"]],
            "victim": [where[v] for v in pairs["victim"]],
            "actor": [which[a] for a in pairs["actor_type"]],
            "intensity": pairs["intensity"].astype(int).tolist(),
            "sectors": [[int(s in row) for s in SECTORS] for row in pairs["sectors"]],
            "types": pairs[ATTACK_TYPES].astype(int).values.tolist(),
        },
    }
    text = "window.DATA = " + json.dumps(data, separators=(",", ":")) + ";\n"
    (SITE / "data.js").write_text(text, encoding="utf-8")

    template = pio.templates[pio.templates.default].to_plotly_json()
    text = "window.PLOTLY_TEMPLATE = " + json.dumps(template, separators=(",", ":")) + ";\n"
    (SITE / "template.js").write_text(text, encoding="utf-8")


def copy_assets():
    plotly_js = Path(plotly.__file__).parent / "package_data" / "plotly.min.js"
    shutil.copy(plotly_js, SITE / "plotly.min.js")
    fonts = (SITE / "fonts.css").read_text(encoding="utf-8")
    style = (ROOT / "src" / "assets" / "style.css").read_text(encoding="utf-8")
    (SITE / "style.css").write_text(fonts + "\n" + style, encoding="utf-8")


def stamp_versions():
    """Add a short fingerprint of each file to its link in index.html, so a browser never mixes
    a cached old file with a new one after an update."""
    page = SITE / "index.html"
    html = page.read_text(encoding="utf-8")
    for name in ["style.css", "plotly.min.js", "template.js", "data.js", "figures.js", "app.js"]:
        tag = hashlib.md5((SITE / name).read_bytes()).hexdigest()[:8]
        html = re.sub(rf'(["\'])' + re.escape(name) + r'(\?v=[0-9a-f]+)?\1', rf'\g<1>{name}?v={tag}\g<1>', html)
    page.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    SITE.mkdir(exist_ok=True)
    export_data()
    copy_assets()
    stamp_versions()
    print("Site built in", SITE)