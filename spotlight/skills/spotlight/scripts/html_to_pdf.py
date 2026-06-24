#!/usr/bin/env python3
"""
Render a Spare-branded HTML file to PDF.

Usage:
    python3 html_to_pdf.py input.html output.pdf [--slide]

Strategy (first available wins):
    1. Playwright (Chromium)  — best fidelity, honors @page + web fonts
    2. A local Chrome/Chromium binary via --headless --print-to-pdf
    3. WeasyPrint              — pure-Python, no browser needed; ideal for reports
                                 (`pip install weasyprint`). Honors @page margin boxes.

--slide  : size the PDF to a single 1920x1080 landscape page (for deck slides).
           Omit for flowing reports (defaults to Letter).

Note for the WeasyPrint path: it ignores CSS clamp() and CSS grid is limited, so the
spotlight theme ships px fallbacks for headings. Size each report "page" to fit one
sheet (≈10.3in of content for Letter) — WeasyPrint fragments over-tall pages.
"""
import sys
import os
import shutil
import subprocess
import tempfile


def render_with_playwright(html_path, pdf_path, slide):
    # Returns False (so the next renderer is tried) if Playwright OR its browser
    # binary is unavailable — installing the module without `playwright install
    # chromium` must not break the whole chain.
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return False
    try:
        url = "file://" + os.path.abspath(html_path)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(url, wait_until="networkidle")
            page.emulate_media(media="print")
            if slide:
                page.pdf(path=pdf_path, width="1920px", height="1080px",
                         print_background=True, margin={"top": "0", "bottom": "0",
                                                        "left": "0", "right": "0"})
            else:
                page.pdf(path=pdf_path, format="Letter", print_background=True,
                         margin={"top": "0.5in", "bottom": "0.5in",
                                 "left": "0.5in", "right": "0.5in"})
            browser.close()
        return True
    except Exception:
        return False


def find_chrome():
    candidates = [
        "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ]
    for c in candidates:
        path = shutil.which(c) if os.path.basename(c) == c else (c if os.path.exists(c) else None)
        if path:
            return path
    return None


def render_with_chrome(html_path, pdf_path, slide):
    chrome = find_chrome()
    if not chrome:
        return False
    try:
        url = "file://" + os.path.abspath(html_path)
        with tempfile.TemporaryDirectory() as profile:
            # --no-sandbox is needed for headless Chrome under many container/CI
            # users; safe here as we only render local, trusted HTML we generated.
            cmd = [
                chrome, "--headless=new", "--disable-gpu", "--no-sandbox",
                f"--user-data-dir={profile}",
                "--no-pdf-header-footer", "--print-to-pdf-no-header",
                f"--print-to-pdf={os.path.abspath(pdf_path)}",
            ]
            if slide:
                cmd += ["--window-size=1920,1080"]
            cmd += [url]
            subprocess.run(cmd, check=True, timeout=120,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return os.path.exists(pdf_path)
    except Exception:
        return False


def render_with_weasyprint(html_path, pdf_path, slide):
    try:
        from weasyprint import HTML, CSS
    except Exception:
        return False
    # Honor --slide by forcing a single 1920x1080 landscape page; otherwise let
    # the document's own @page rules (or WeasyPrint's Letter default) apply.
    stylesheets = [CSS(string="@page { size: 1920px 1080px; margin: 0; }")] if slide else []
    HTML(filename=os.path.abspath(html_path)).write_pdf(pdf_path, stylesheets=stylesheets)
    return os.path.exists(pdf_path)


def main():
    args = [a for a in sys.argv[1:] if a != "--slide"]
    slide = "--slide" in sys.argv
    if len(args) < 2:
        print(__doc__)
        sys.exit(1)
    html_path, pdf_path = args[0], args[1]
    if not os.path.exists(html_path):
        print(f"error: {html_path} not found")
        sys.exit(1)

    if render_with_playwright(html_path, pdf_path, slide):
        print(f"✓ Rendered (playwright) → {pdf_path}")
        return
    if render_with_chrome(html_path, pdf_path, slide):
        print(f"✓ Rendered (chrome) → {pdf_path}")
        return
    if render_with_weasyprint(html_path, pdf_path, slide):
        print(f"✓ Rendered (weasyprint) → {pdf_path}")
        return
    print("error: no renderer available. Install Playwright "
          "(`pip install playwright && playwright install chromium`), "
          "a Chrome/Chromium binary, or WeasyPrint (`pip install weasyprint`).")
    sys.exit(2)


if __name__ == "__main__":
    main()
