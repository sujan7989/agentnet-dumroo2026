"""Generate AgentNet_Proposal.pdf and record a live demo video (.webm) using Playwright."""

from __future__ import annotations

import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

import server

ROOT = Path(__file__).resolve().parent
PROPOSAL_HTML = ROOT / "proposal.html"
PROPOSAL_PDF = ROOT / "AgentNet_Proposal.pdf"
VIDEO_DIR = ROOT / "demo_video"
VIDEO_DIR.mkdir(exist_ok=True)


CHROME_EXE = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def generate_pdf(pw) -> None:
    browser = pw.chromium.launch(executable_path=CHROME_EXE)
    page = browser.new_page()
    page.goto(PROPOSAL_HTML.as_uri(), wait_until="networkidle")
    page.pdf(
        path=str(PROPOSAL_PDF),
        format="A4",
        print_background=True,
        margin={"top": "10mm", "bottom": "10mm", "left": "10mm", "right": "10mm"},
    )
    browser.close()
    size_kb = PROPOSAL_PDF.stat().st_size / 1024
    print(f"PDF_CREATED: {PROPOSAL_PDF} ({size_kb:.1f} KB)")


def record_demo_video(pw) -> None:
    server.reset_state()
    httpd = server.ThreadingHTTPServer(("127.0.0.1", 8799), server.AgentNetHandler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    time.sleep(0.3)
    try:
        browser = pw.chromium.launch(executable_path=CHROME_EXE)
        context = browser.new_context(
            viewport={"width": 1366, "height": 840},
            record_video_dir=str(VIDEO_DIR),
            record_video_size={"width": 1366, "height": 840},
        )
        page = context.new_page()
        page.goto("http://127.0.0.1:8799/", wait_until="networkidle")
        page.wait_for_timeout(1400)

        # 1. Run 3-Agent Teamwork
        page.get_by_role("button", name="Run 3-Agent Teamwork").click()
        page.wait_for_timeout(2400)

        # 2. Attack 1: Impersonation
        page.get_by_role("button", name="Attack 1: Impersonation").click()
        page.wait_for_timeout(2200)

        # 3. Attack 2: Fake Reviews
        page.get_by_role("button", name="Attack 2: Fake Reviews").click()
        page.wait_for_timeout(2200)

        # 4. Attack 3: Bad Work
        page.get_by_role("button", name="Attack 3: Bad Work").click()
        page.wait_for_timeout(2400)

        # 5. Scroll smoothly to show agent cards, quarantine, escrow, and audit log
        page.evaluate("window.scrollTo({top: 520, behavior: 'smooth'})")
        page.wait_for_timeout(2000)
        page.evaluate("window.scrollTo({top: 1050, behavior: 'smooth'})")
        page.wait_for_timeout(2000)

        # 6. Scroll back up and demonstrate Emergency Kill Switch
        page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
        page.wait_for_timeout(1000)
        page.locator("#killBtn").click()
        page.wait_for_timeout(1800)
        page.locator("#killBtn").click()
        page.wait_for_timeout(1000)

        video_path = page.video.path()
        context.close()
        browser.close()

        final_path = VIDEO_DIR / "AgentNet_Demo.webm"
        if Path(video_path).exists():
            if final_path.exists():
                final_path.unlink()
            Path(video_path).rename(final_path)
            size_mb = final_path.stat().st_size / (1024 * 1024)
            print(f"VIDEO_CREATED: {final_path} ({size_mb:.2f} MB)")
    finally:
        httpd.shutdown()


def main() -> None:
    with sync_playwright() as pw:
        generate_pdf(pw)
        record_demo_video(pw)


if __name__ == "__main__":
    main()
