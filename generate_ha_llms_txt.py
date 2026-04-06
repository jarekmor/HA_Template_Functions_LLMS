#!/usr/bin/env python3
"""
Generate llms.txt for Home Assistant Template Functions.

Fetches https://www.home-assistant.io/template-functions/, parses the two
sections of the page:
  1. Categorised H3 sections  → used for the ## Category groupings
  2. Flat alphabetical list   → used as the source of truth for exact
                                function names, URLs and descriptions

Usage:
    pip install requests beautifulsoup4
    python generate_ha_llms_txt.py                  # writes llms.txt
    python generate_ha_llms_txt.py --output out.txt # custom path
    python generate_ha_llms_txt.py --preview        # print to stdout only
"""

import argparse
import re
import sys
from datetime import date
from urllib.parse import urljoin, urlparse

try:
    import requests
    from bs4 import BeautifulSoup, NavigableString
except ImportError:
    sys.exit(
        "Missing dependencies. Run:\n"
        "  pip install requests beautifulsoup4"
    )

# ── constants ────────────────────────────────────────────────────────────────

BASE_URL   = "https://www.home-assistant.io"
INDEX_URL  = f"{BASE_URL}/template-functions/"
HEADERS    = {"User-Agent": "llms-txt-generator/1.0 (+https://llmstxt.org)"}

PREAMBLE = """\
# Home Assistant Template Functions
> Complete reference for all custom Jinja2 functions, filters, and tests \
provided by Home Assistant.

Home Assistant extends the Jinja2 template engine with functions for areas, \
devices, entities, states, floors, labels, date/time, math, strings, regex, \
encoding, and more. Each link leads to a dedicated page with full parameter \
descriptions, return values, and practical examples.

Source:    {source}
Generated: {generated}
""".strip()

RELATED = f"""\
## Related Documentation
- [Templating Overview]({BASE_URL}/docs/templating/): Introduction to \
Home Assistant templates and the Jinja2 engine
- [Template Functions Index]({INDEX_URL}): Full categorised index \
(this file's source page)
"""


# ── fetching ─────────────────────────────────────────────────────────────────

def fetch(url: str) -> BeautifulSoup:
    """Download *url* and return a BeautifulSoup parse tree."""
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    return BeautifulSoup(resp.text, "html.parser")


# ── parsing ───────────────────────────────────────────────────────────────────

def _is_template_function_url(href: str) -> bool:
    """True when *href* points to a /template-functions/<slug>/ page."""
    parsed = urlparse(href)
    parts  = [p for p in parsed.path.split("/") if p]
    return (
        parsed.netloc in ("", "www.home-assistant.io")
        and len(parts) == 2
        and parts[0] == "template-functions"
    )


def parse_flat_list(soup: BeautifulSoup) -> dict[str, dict]:
    """
    Parse the flat alphabetical <ul> near the bottom of the page.

    Returns a dict keyed by URL:
        { "https://.../area_devices/": {"name": "area_devices",
                                        "url":  "https://...",
                                        "desc": "Returns ..."} }

    This is the *source of truth* — names and descriptions here are
    exactly as the HA team wrote them, with no truncation artefacts.
    """
    index: dict[str, dict] = {}

    for li in soup.find_all("li"):
        a = li.find("a", href=True)
        if not a:
            continue
        href = urljoin(BASE_URL, a["href"])
        if not _is_template_function_url(href):
            continue

        # Function name is the link text (wrapped in backticks on the page)
        name = a.get_text(strip=True).strip("`")

        # Description follows " - " after the link in the same <li>
        desc = ""
        for node in a.next_siblings:
            chunk = (
                node.get_text(" ", strip=True)
                if hasattr(node, "get_text")
                else str(node)
            ).strip()
            if chunk:
                # strip leading dash/hyphen separator the page uses
                desc = re.sub(r"^[-–—]\s*", "", chunk)
                break

        if name and href not in index:
            index[href] = {"name": name, "url": href, "desc": desc}

    return index


def parse_categories(soup: BeautifulSoup, flat: dict[str, dict]) -> list[tuple[str, list[dict]]]:
    """
    Walk the H3-headed sections and collect functions per category.

    For each <a> found inside an <h3>-section <ul>, look up the
    canonical entry from *flat* (matched by URL). Falls back to the
    text scraped directly from the section list if the URL is absent
    from the flat index (shouldn't happen, but safe).

    Returns an ordered list of (category_name, [function_dict, ...]).
    """
    categories: list[tuple[str, list[dict]]] = []
    seen_urls: set[str] = set()          # avoid cross-category duplicates

    content = (
        soup.find("article")
        or soup.find("main")
        or soup.body
    )

    current_cat: str | None = None
    current_fns: list[dict] = []

    in_categories = True
    for tag in content.find_all(["h3", "ul", "h2"]):
        # H2 signals the end of the categorised section (flat list follows)
        if tag.name == "h2":
            if current_cat and current_fns:
                categories.append((current_cat, current_fns))
                current_cat = None
                current_fns = []
            in_categories = False
            break

        if tag.name == "h3":
            if current_cat and current_fns:
                categories.append((current_cat, current_fns))
            current_cat = tag.get_text(strip=True)
            current_fns = []
            continue

        if tag.name == "ul" and current_cat:
            for li in tag.find_all("li", recursive=False):
                a = li.find("a", href=True)
                if not a:
                    continue
                href = urljoin(BASE_URL, a["href"])
                if not _is_template_function_url(href):
                    continue
                if href in seen_urls:
                    continue
                seen_urls.add(href)

                # Prefer canonical data from the flat index
                if href in flat:
                    current_fns.append(flat[href])
                else:
                    # Fallback: build from section list text
                    code = a.find("code")
                    name = (
                        code.get_text(strip=True)
                        if code
                        else a.get_text(strip=True).split()[-1]
                    )
                    desc_parts = [
                        node.get_text(" ", strip=True)
                        for node in li.children
                        if node != a
                        and not isinstance(node, NavigableString)
                        and node.get_text(strip=True)
                    ]
                    # Also grab bare text nodes
                    desc_parts += [
                        str(node).strip()
                        for node in li.children
                        if isinstance(node, NavigableString)
                        and str(node).strip()
                    ]
                    current_fns.append({
                        "name": name,
                        "url":  href,
                        "desc": " ".join(desc_parts).strip(),
                    })

    # Flush last category if the loop ended without hitting an H2
    if current_cat and current_fns:
        categories.append((current_cat, current_fns))

    return categories


# ── rendering ────────────────────────────────────────────────────────────────

def render_llms_txt(categories: list[tuple[str, list[dict]]]) -> str:
    total = sum(len(fns) for _, fns in categories)
    lines = [
        PREAMBLE.format(source=INDEX_URL, generated=date.today().isoformat()),
        f"Functions: {total}",
        "",
        RELATED,
    ]

    for cat, fns in categories:
        lines.append(f"## {cat}")
        for fn in fns:
            desc_part = f": {fn['desc']}" if fn["desc"] else ""
            lines.append(f"- [`{fn['name']}`]({fn['url']}){desc_part}")
        lines.append("")

    return "\n".join(lines)


# ── CLI ───────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate llms.txt for Home Assistant Template Functions."
    )
    parser.add_argument(
        "--output", "-o",
        default="llms.txt",
        help="Output file path (default: llms.txt)",
    )
    parser.add_argument(
        "--preview", "-p",
        action="store_true",
        help="Print to stdout instead of writing a file",
    )
    args = parser.parse_args()

    print(f"Fetching {INDEX_URL} …", file=sys.stderr)
    soup = fetch(INDEX_URL)

    print("Parsing flat function index …", file=sys.stderr)
    flat = parse_flat_list(soup)
    print(f"  → {len(flat)} functions found in flat index", file=sys.stderr)

    print("Parsing categories …", file=sys.stderr)
    categories = parse_categories(soup, flat)
    total = sum(len(fns) for _, fns in categories)
    print(
        f"  → {len(categories)} categories, {total} categorised functions",
        file=sys.stderr,
    )

    content = render_llms_txt(categories)

    if args.preview:
        print(content)
    else:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(content)
        size_kb = len(content.encode()) / 1024
        print(
            f"✓ Written to {args.output}  ({size_kb:.1f} KB)",
            file=sys.stderr,
        )


if __name__ == "__main__":
    main()
