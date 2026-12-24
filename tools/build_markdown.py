#!/usr/bin/env python3
"""Build Markdown copies of the ikariamethod.com pages for AI agents.

functions/_middleware.js serves them when a request sends Accept: text/markdown.
index.md is written by hand and left alone. Run after editing a page and commit
the output:

    python3 tools/build_markdown.py          # write the files
    python3 tools/build_markdown.py --check  # exit 1 if any file is stale
"""
import pathlib
import re
import sys
from urllib.parse import urljoin

from bs4 import BeautifulSoup, NavigableString, Tag

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://ikariamethod.com/"
PAGES = ["about/index.html", "contact/index.html", "privacy/index.html", "start/index.html", "terms/index.html"]

# Purely visual pieces of the page that carry no information for a reader.
SKIP_TAGS = {"script", "style", "nav", "noscript", "svg", "img", "head"}
SKIP_CLASSES = {"marquee", "mbar", "ghost", "big-word", "photo-band", "duo", "ph-fig", "frame", "tag-stamp", "hero-photo", "map", "cimg", "simg", "bar", "arr", "n"}
BLOCK_TAGS = {"div", "section", "header", "footer", "main", "article", "figure", "ul", "ol", "li",
              "p", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "details", "summary", "iframe", "figcaption", "q"}


def page_url(rel):
    return SITE + rel[: -len("index.html")]


def skip(el):
    if not isinstance(el, Tag):
        return False
    if el.name in SKIP_TAGS or el.get("aria-hidden") == "true":
        return True
    return bool(SKIP_CLASSES & set(el.get("class") or []))


def clean(s):
    return re.sub(r"\s+", " ", s).strip()


def inline(el, base):
    """Markdown for inline content."""
    if isinstance(el, NavigableString):
        return re.sub(r"\s+", " ", str(el))
    if skip(el):
        return ""
    if el.name == "br":
        return " "
    inner = join(inline(c, base) for c in el.children)
    if el.name == "a" and el.get("href"):
        text = clean(inner)
        href = el["href"]
        if not text:
            return ""
        if not href.startswith(("tel:", "mailto:")):
            href = urljoin(base, href)
        return f"[{text}]({href})"
    if el.name == "small" and clean(inner):
        return f" ({clean(inner)})"
    if el.name in ("b", "strong") and clean(inner):
        return f"**{clean(inner)}**"
    if el.name in ("i", "em") and clean(inner):
        return f"*{clean(inner)}*"
    if el.name in ("span", "div") and inner and not inner.endswith(" "):
        return inner + " "  # stat blocks like <b>8</b>Max per class
    return inner


def join(pieces):
    """Concatenate inline pieces, keeping a space between a link or bold run and following words."""
    out = ""
    for p in pieces:
        if out and p and out[-1] in ")*" and (p[0].isalnum() or p[0] in "$“\"["):
            out += " "
        out += p
    return out


def has_block(el):
    return any(isinstance(c, Tag) and not skip(c) and (c.name in BLOCK_TAGS or has_block(c)) for c in el.children)


def blocks(el, base, out, depth=1):
    """Append Markdown blocks for el to out."""
    if not isinstance(el, Tag) or skip(el):
        if isinstance(el, NavigableString) and clean(str(el)):
            out.append(clean(str(el)))
        return
    n = el.name
    if n == "h1":
        parts = [clean(c.get_text(" ") if isinstance(c, Tag) else str(c)) for c in el.children]
        out.append("## " + " — ".join(p for p in parts if p))
        return
    if n in ("h2", "h3", "h4"):
        level = {"h1": 2, "h2": 2, "h3": 3, "h4": 4}[n]  # the page title is the only H1
        out.append("#" * level + " " + clean(el.get_text(" ")).replace("*", ""))
        return
    if n in ("ul", "ol"):
        items = [li for li in el.find_all("li", recursive=False) if not skip(li)]
        out.append("\n".join(("1." if n == "ol" else "-") + " " + clean(inline(li, base)) for li in items))
        return
    if n == "details":
        s = el.find("summary")
        out.append("### " + clean(s.get_text(" ")))
        for c in el.children:
            if c is not s:
                blocks(c, base, out, depth)
        return
    if n == "figure" and el.find("blockquote"):
        quote = clean(inline(el.find("blockquote"), base))
        cap = el.find("figcaption")
        out.append("> " + quote + (f"\n>\n> — {clean(inline(cap, base))}" if cap else ""))
        return
    if n == "iframe":
        if el.get("src") and "maps.google" not in el["src"]:
            out.append(f"[{el.get('title', 'Embedded content')}]({el['src'].replace('?isIframe=true', '')})")
        return
    if n == "q":
        out.append("- “" + clean(el.get_text()) + "”")
        return
    if has_block(el):
        for c in el.children:
            blocks(c, base, out, depth)
        return
    text = clean(inline(el, base))
    if text:
        out.append(text)


def page_markdown(rel):
    html = (ROOT / rel).read_text(encoding="utf-8")
    soup = BeautifulSoup(html, "html.parser")
    base = page_url(rel)
    title = clean(soup.title.get_text())
    desc = soup.find("meta", attrs={"name": "description"})
    out = [f"# {title}"]
    if desc and desc.get("content"):
        out.append("> " + clean(desc["content"]))
    out.append(f"HTML version: {base}")
    body = []
    blocks(soup.body, base, body)
    merged = []
    for b in body:
        if b.startswith("- “") and merged and merged[-1].startswith("- “"):
            merged[-1] += "\n" + b
        else:
            merged.append(b)
    out += merged
    out.append(f"---\n\nSite index for agents: {SITE}llms.txt · Sitemap: {SITE}sitemap.xml")
    return "\n\n".join(out) + "\n"


def main():
    check = "--check" in sys.argv
    stale = []
    for rel in PAGES:
        name = rel.replace(".html", ".md")
        content = page_markdown(rel)
        path = ROOT / name
        if path.exists() and path.read_text(encoding="utf-8") == content:
            continue
        stale.append(name)
        if not check:
            path.write_text(content, encoding="utf-8")
    if check and stale:
        print("Out of date, run python3 tools/build_markdown.py: " + ", ".join(stale))
        sys.exit(1)
    print("Up to date" if not stale else "Wrote " + ", ".join(stale))


if __name__ == "__main__":
    main()
