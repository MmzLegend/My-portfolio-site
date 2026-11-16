"""Render reviewed 3D case studies into the existing static portfolio.

Only use publication-cleared presentation assets under images/3d-studies.
Never stages, deploys, fetches, or exports editable/source files.
"""

import html
import json
from pathlib import Path
import re
from urllib.parse import quote


ORIGIN = "https://mmzlegend.github.io/My-portfolio-site/"
ASSET_DIR = "images/3d-studies"
DATA_FILE = Path(__file__).with_suffix(".json")
HTML_MARKER = "approved-3d"


def escape(value):
    return html.escape(value, quote=True)


def require_text(data, field):
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing text: {field}")
    return value


def asset(root, record, extensions):
    name = require_text(record, "file")
    if not re.fullmatch(r"[a-z0-9-]+\.(?:" + "|".join(extensions) + r")", name):
        raise ValueError(f"Unexpected publication asset name: {name}")
    path = root / ASSET_DIR / name
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        raise ValueError(f"Missing publication asset: {path}")
    return quote(name)


def image(root, record, *, prefix, lazy=False):
    name = asset(root, record, ("webp", "jpe?g", "png"))
    alt = escape(require_text(record, "alt"))
    width, height = (record.get(k) for k in ("width", "height"))
    if any(not isinstance(n, int) or n <= 0 for n in (width, height)):
        raise ValueError(f"Missing dimensions: {name}")
    loading = ' loading="lazy"' if lazy else ' fetchpriority="high"'
    src = prefix + ASSET_DIR + "/" + name
    style = ' class="study-image-portrait"' if height > width else ''
    return src, f'<img src="{src}" width="{width}" height="{height}" alt="{alt}" decoding="async"{style}{loading}>'


def work_card(root, case, *, index):
    prefix = "../" if index else ""
    _, img = image(root, case["hero"], prefix=prefix, lazy=True)
    href = ("" if index else "portfolio/") + case["slug"] + ".html"
    style = " contain" if case["hero"]["height"] > case["hero"]["width"] else ""
    return (
        f'<article class="work-card" data-category="3D &amp; VR">'
        f'<a class="work-image{style}" href="{href}">{img}</a>'
        f'<div class="work-meta"><span>{escape(case["discipline"])}</span>'
        f'<span>{escape(case["label"])}</span></div>'
        f'<h3><a href="{href}">{escape(case["name"])}</a></h3>'
        f'<p>{escape(case["summary"])}</p></article>'
    )


def case_page(root, case, prefix, suffix):
    name, slug = escape(case["name"]), case["slug"]
    discipline, summary = escape(case["discipline"]), escape(case["summary"])
    hero_src, hero_img = image(root, case["hero"], prefix="../")
    head = (
        prefix.replace("EON Immersive — website", name)
        .replace(
            "An immersive studio concept that brings imagined places to life through cinematic design and interactive browser-based 3D.",
            summary,
        )
        .replace("portfolio/eon-immersive.html", f"portfolio/{slug}.html")
        .replace(ORIGIN + "images/optimized/social-card.jpg", ORIGIN + hero_src[3:])
        .replace(
            "M M Zikirullahi — Design, technology and visual storytelling",
            escape(case["hero"]["alt"]),
        )
        .replace("</head>", '<link rel="stylesheet" href="../css/approved-3d.css"></head>')
    )
    gallery = []
    for item in case.get("gallery", []):
        src, img = image(root, item, prefix="../", lazy=True)
        gallery.append(
            f'<figure><a href="{src}">{img}</a>'
            f'<figcaption>{escape(require_text(item, "caption"))}</figcaption></figure>'
        )
    has_gallery = (
        '<section class="wrap concept-gallery" aria-labelledby="study-gallery">'
        '<p class="eyebrow">Model renders</p><h2 id="study-gallery">A closer look</h2>'
        '<div class="concept-gallery-grid project-gallery study-gallery">' + "".join(gallery) + "</div></section>"
        if gallery else ""
    )
    hero_style = " study-hero-portrait" if case["hero"]["height"] > case["hero"]["width"] else ""
    return (
        head + '<main id="main"><section class="site-case-hero concept-hero">'
        '<div class="wrap world-topline"><a href="3d-design.html">← 3D &amp; architectural design</a>'
        f'<span>{escape(case["label"])}</span></div><div class="wrap">'
        f'<p class="eyebrow">{discipline}</p><h1>{name}</h1><p class="lead">{summary}</p>'
        f'<div class="site-case-window{hero_style}">{hero_img}</div></div></section>'
        '<section class="wrap case-content"><div class="case-story">'
        '<div><p class="eyebrow">3D portfolio study</p><h2>About the work</h2>'
        f'<p>{escape(case["approach"])}</p></div><div><h2>Credit and scope</h2>'
        f'<p>{escape(case["credit"])}</p><p>{escape(case["limits"])}</p></div>'
        '</div></section>' + has_gallery + suffix
    )


def section_marker(kind, markup):
    return f"<!-- {HTML_MARKER}:{kind}:start -->{markup}<!-- {HTML_MARKER}:{kind}:end -->"


def remove_marked(source, kind):
    pattern = f"<!-- {HTML_MARKER}:{kind}:start -->.*?<!-- {HTML_MARKER}:{kind}:end -->"
    return re.sub(pattern, "", source, flags=re.DOTALL)


def insert_cards(source, cards):
    source = remove_marked(source, "cards")
    start = source.index('<div class="work-grid">')
    depth = 0
    for match in re.finditer(r"<div\b[^>]*>|</div>", source[start:]):
        depth += -1 if match.group().startswith("</") else 1
        if not depth:
            end = start + match.start()
            return source[:end] + section_marker("cards", cards) + source[end:]
    raise ValueError("Could not locate the portfolio work grid")


def apply_approved_3d(output, data_file=DATA_FILE):
    root = Path(output)
    cases = json.loads(Path(data_file).read_text(encoding="utf-8"))
    if not cases:
        return
    if not (root / "css/approved-3d.css").is_file():
        raise ValueError("Missing css/approved-3d.css in portfolio output")
    reference = (root / "portfolio/eon-immersive.html").read_text(encoding="utf-8")
    prefix, tail = reference.split('<main id="main">', 1)
    suffix = "</main>" + tail.split("</main>", 1)[1]
    changes = {}
    for case in cases:
        for field in ("slug", "name", "discipline", "label", "summary", "approach", "credit", "limits"):
            require_text(case, field)
        slug = case["slug"]
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
            raise ValueError(f"Invalid case slug: {slug}")
        case_path = root / "portfolio" / (slug + ".html")
        ownership = f"<!-- Generated by {HTML_MARKER} -->"
        if case_path in changes or (
            case_path.exists() and ownership not in case_path.read_text(encoding="utf-8")
        ):
            raise ValueError(f"Existing unrelated case: {case_path}")
        changes[case_path] = case_page(root, case, prefix, suffix).replace(
            "<!doctype html>", f"<!doctype html>{ownership}", 1
        )
    listing = root / "portfolio.html"
    changes[listing] = insert_cards(
        listing.read_text(encoding="utf-8"),
        "".join(work_card(root, case, index=False) for case in cases),
    )
    index = root / "portfolio/3d-design.html"
    block = (
        '<section class="section wrap" id="3d-studies"><div class="section-heading">'
        '<div><p class="eyebrow">Architecture, environments &amp; props</p>'
        '<h2>AI-assisted projects</h2></div></div><div class="work-grid">'
        + "".join(work_card(root, case, index=True) for case in cases) + "</div></section>"
    )
    changes[index] = remove_marked(index.read_text(encoding="utf-8"), "index").replace(
        "</main>", section_marker("index", block) + "</main>", 1
    )
    sitemap = root / "sitemap.xml"
    xml = remove_marked(sitemap.read_text(encoding="utf-8"), "sitemap")
    urls = "".join(f'<url><loc>{ORIGIN}portfolio/{case["slug"]}.html</loc></url>' for case in cases)
    changes[sitemap] = xml.replace("</urlset>", section_marker("sitemap", urls) + "</urlset>", 1)
    for path, content in changes.items():
        path.write_text(content, encoding="utf-8")


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Path to an isolated static portfolio checkout")
    parser.add_argument("--data", type=Path, default=DATA_FILE, help="Optional private QA fixture")
    args = parser.parse_args()
    apply_approved_3d(args.output, args.data)
