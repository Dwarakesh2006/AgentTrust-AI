"""Check automatic local model detection and an approved CPU report using Chromium."""

from playwright.sync_api import sync_playwright
import subprocess, os, sys, tempfile

with tempfile.TemporaryDirectory() as tmp:
    env = dict(os.environ, PYTHONPATH=os.getcwd())
    env.pop("AGENTTRUST_MODEL", None)
    server = subprocess.Popen(
        [sys.executable, "-u", "-m", "backend.app"],
        cwd=tmp,
        env=env,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        code = server.stdout.readline().strip().split()[-1]
        with sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path=os.environ.get("CHROMIUM"), args=["--no-sandbox"]
            )
            page = browser.new_page()
            page.goto("http://127.0.0.1:8000")
            page.locator("input").fill(code)

            def click(label):
                page.get_by_role("button", name=label, exact=True).click(timeout=8000)

            click("Open dashboard")
            page.get_by_text(
                "qwen2.5:0.5b with offline fallback", exact=False
            ).wait_for(timeout=4000)
            click("Describe an issue")
            page.locator("textarea").fill("Our CPU is under heavy load")
            click("Match incident")
            page.get_by_text("Matched · CPU").wait_for()
            click("Run task")
            page.get_by_text("Review before the timer runs out").wait_for(timeout=26000)
            page.locator(".review").get_by_text(
                "Local LLM · qwen2.5:0.5b", exact=False
            ).wait_for(timeout=2500)
            click("Approve local save & +10 trust")
            click("Reports")
            page.get_by_text("Decision details · Local LLM · qwen2.5:0.5b").wait_for(
                timeout=4000
            )
            print("LIVE MODEL BROWSER OK")
            browser.close()
    finally:
        server.terminate()
        server.wait()
