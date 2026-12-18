"""Build the three study guides (viva questions, code guide, UML diagrams) as PDFs.

    cd engine && .venv/bin/python ../docs/guides/build_pdfs.py

Markdown -> HTML (mermaid blocks drawn by mermaid.js in the page) -> PDF with
headless Chromium. Needs the network once, for mermaid from jsDelivr.
"""
from __future__ import annotations
import html
import re
import sys
from pathlib import Path

import markdown
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
GUIDES = [("viva-questions.md", "HaanJi-Viva-Questions.pdf"),
          ("code-guide.md", "HaanJi-Code-Guide.pdf"),
          ("uml-diagrams.md", "HaanJi-UML-Diagrams.pdf")]

CSS = """
@page { size: A4; margin: 16mm 15mm 18mm; }
body { font: 10.5pt/1.5 -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; color: #14213D; }
h1 { font-size: 21pt; color: #1B3B8C; margin: 0 0 4pt; line-height: 1.2; }
h2 { font-size: 14pt; color: #1B3B8C; border-bottom: 2px solid #F5B91E; padding-bottom: 3pt; margin: 18pt 0 8pt; break-after: avoid; }
h3 { font-size: 12pt; margin: 12pt 0 6pt; break-after: avoid; }
.byline { color: #555; margin: 0 0 12pt; }
p { margin: 0 0 7pt; }
p > strong:first-child { color: #1B3B8C; }
code { font: 9pt/1.4 "SF Mono", Menlo, Consolas, monospace; background: #F1F3F8; padding: 0 3px; border-radius: 3px; }
pre { background: #F1F3F8; padding: 8pt; border-radius: 6px; overflow: hidden; white-space: pre-wrap; }
pre code { background: none; padding: 0; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 9.5pt; break-inside: auto; }
th, td { border: 1px solid #CDD3E3; padding: 4pt 6pt; text-align: left; vertical-align: top; }
th { background: #EEF1F7; }
tr { break-inside: avoid; }
ol, ul { margin: 0 0 8pt 18pt; padding: 0; }
.mermaid { text-align: center; margin: 8pt 0 10pt; break-inside: avoid; }
.mermaid svg { max-width: 100%; height: auto; max-height: 180mm; }
"""


def render(md_text: str, title: str) -> str:
    blocks: list[str] = []

    def keep(m: re.Match) -> str:
        blocks.append(m.group(1))
        return f"\n\nMERMAIDBLOCK{len(blocks) - 1}\n\n"

    md_text = re.sub(r"```mermaid\n(.*?)```", keep, md_text, flags=re.S)
    # Python-Markdown wants a blank line before a list and four spaces for a nested one
    md_text = re.sub(r"(?m)^(?![ \t]*(?:[-*]|\d+\.)\s)(?!\|)(\S.*)\n((?:[-*]|\d+\.) )", r"\1\n\n\2", md_text)
    md_text = re.sub(r"(?m)^ {2,3}([-*] )", r"    \1", md_text)
    body = markdown.markdown(md_text, extensions=["tables", "fenced_code"])
    for i, src in enumerate(blocks):
        body = body.replace(f"<p>MERMAIDBLOCK{i}</p>", f'<pre class="mermaid">{html.escape(src)}</pre>')
    mermaid = ""
    if blocks:
        mermaid = ('<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>'
                   '<script>mermaid.initialize({startOnLoad: false, theme: "neutral", securityLevel: "strict",'
                   ' flowchart: {htmlLabels: true}});'
                   'mermaid.run({querySelector: ".mermaid"}).then(() => { document.body.dataset.ready = "1"; });</script>')
    return (f"<!doctype html><html lang='en'><head><meta charset='utf-8'><title>{html.escape(title)}</title>"
            f"<style>{CSS}</style></head><body>{body}{mermaid}</body></html>")


def main() -> int:
    out_dir = HERE
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        for src, pdf in GUIDES:
            text = (HERE / src).read_text(encoding="utf-8")
            title = text.splitlines()[0].lstrip("# ").strip()
            html_path = out_dir / (Path(src).stem + ".html")
            html_path.write_text(render(text, title), encoding="utf-8")
            page.goto(html_path.as_uri(), wait_until="networkidle")
            if "```mermaid" in text:
                page.wait_for_selector("body[data-ready='1']", timeout=60000)
            page.pdf(path=str(out_dir / pdf), format="A4", print_background=True,
                     display_header_footer=True, header_template="<span></span>",
                     footer_template="<div style='font-size:8px;width:100%;text-align:center;color:#777'>"
                                     f"{html.escape(title)} · <span class='pageNumber'></span> / <span class='totalPages'></span></div>",
                     margin={"top": "16mm", "bottom": "18mm", "left": "15mm", "right": "15mm"})
            html_path.unlink()
            print(f"wrote {pdf}")
        browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
