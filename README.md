# Home Assistant Template Functions — `llms.txt`

A machine-readable [`llms.txt`](https://llmstxt.org) file for the [Home Assistant Template Functions](https://www.home-assistant.io/template-functions/) reference, plus the Python script that generates it.

Feed `llms.txt` to any LLM tool — Claude Code, Cursor, Copilot, or a RAG pipeline — and it instantly knows every custom Jinja2 function, filter, and test that Home Assistant provides, with direct links to the official documentation for each one.

---

## Files

| File | Description |
|------|-------------|
| `llms.txt` | Ready-to-use LLM-friendly reference (regenerate anytime) |
| `generate_ha_llms_txt.py` | Script that fetches and parses the HA docs to produce `llms.txt` |

---

## What is `llms.txt`?

[`llms.txt`](https://llmstxt.org) is a proposed standard (analogous to `robots.txt` for crawlers) that places a concise, Markdown-formatted summary of a site's most important content at a well-known URL. LLM tools and AI coding assistants can fetch it to get accurate, structured context without having to parse full HTML pages.

This repo applies that standard to the Home Assistant template functions reference so that AI tools always have an up-to-date, token-efficient snapshot of every available function.

---

## Quickstart

### Use the pre-generated file

Just grab `llms.txt` from this repo and point your tool at it:

```bash
# Claude Code — reference it in a session
claude --context llms.txt "How do I get all entities in a specific area?"

# Or copy it into your HA project
cp llms.txt ~/my-ha-project/llms.txt
```

### Regenerate from the live docs

```bash
# Install dependencies (one-time)
pip install requests beautifulsoup4

# Write llms.txt in the current directory
python generate_ha_llms_txt.py

# Custom output path
python generate_ha_llms_txt.py --output docs/ha-template-functions.txt

# Preview in terminal without writing a file
python generate_ha_llms_txt.py --preview
```

---

## How the script works

The Home Assistant template functions index page contains two complementary data sources. The script uses both in a deliberate two-pass strategy:

**Pass 1 — flat alphabetical list** (source of truth for names and descriptions)

The bottom of the page has a clean, untruncated `<ul>` of every function in alphabetical order. The script parses this first to build an index keyed by URL. Descriptions here are complete and free of the rendering artefacts that occasionally appear in the categorised section.

**Pass 2 — categorised H3 sections** (source of truth for grouping)

The top of the page organises functions into logical categories (Areas, Math, Strings, Date & Time, etc.) using `<h3>` headings. The script walks these sections to determine which functions belong to which category, but looks up each function's name and description from the flat index built in Pass 1.

An `<h2>` tag acts as a sentinel that stops the category walk before it reaches the flat list, preventing duplicates. The result is a `llms.txt` that has correct grouping *and* accurate, complete text for every entry.

```
Page structure                Script output
─────────────────────         ─────────────────────────────────
### Areas          ──────┐    ## Areas
  area_devices            │   - [`area_devices`](...): Returns ...
  areas                   │   - [`areas`](...): Returns ...
### Math           ──┐   │
  abs                │   │    ## Math
  ...                │   │    - [`abs`](...): Returns ...
                     │   │
## All functions    │   │    (flat list used as source of truth,
  [`abs`] - ...  ───┘   │     not included in output)
  [`area_devices`] - ... ┘
```

---

## Keeping `llms.txt` up to date

Home Assistant releases new versions frequently. Run the script after each HA release (or on a schedule) to pick up any newly added template functions:

```bash
python generate_ha_llms_txt.py && git add llms.txt && git commit -m "chore: regenerate llms.txt"
```

Or automate it with a GitHub Actions workflow:

```yaml
# .github/workflows/regenerate.yml
name: Regenerate llms.txt

on:
  schedule:
    - cron: "0 6 1 * *"   # first day of every month at 06:00 UTC
  workflow_dispatch:        # also allow manual runs

jobs:
  regenerate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - run: pip install requests beautifulsoup4

      - run: python generate_ha_llms_txt.py

      - name: Commit if changed
        run: |
          git config user.name  "github-actions[bot]"
          git config user.email "github-actions[bot]@users.noreply.github.com"
          git diff --quiet llms.txt || (
            git add llms.txt &&
            git commit -m "chore: regenerate llms.txt [skip ci]" &&
            git push
          )
```

---

## Requirements

- Python 3.10+
- [`requests`](https://pypi.org/project/requests/)
- [`beautifulsoup4`](https://pypi.org/project/beautifulsoup4/)

---

## Related

- [llmstxt.org](https://llmstxt.org) — the `llms.txt` standard proposal
- [Home Assistant Templating docs](https://www.home-assistant.io/docs/templating/) — how to use templates in HA
- [Home Assistant Template Functions index](https://www.home-assistant.io/template-functions/) — the source page this repo parses
- [IBM Docling](https://github.com/docling-project/docling) — alternative approach: convert any doc page to Markdown for LLM consumption

---

## License

The generated `llms.txt` content is derived from [Home Assistant documentation](https://www.home-assistant.io), which is licensed under the [Creative Commons Attribution-NonCommercial-ShareAlike 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) license.

The `generate_ha_llms_txt.py` script is released under the [MIT License](https://opensource.org/licenses/MIT).
