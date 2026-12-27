from playwright.sync_api import sync_playwright
import subprocess, os, sys, tempfile

with tempfile.TemporaryDirectory() as tmp:
    server = subprocess.Popen(
        [sys.executable, "-u", "-m", "backend.app"],
        cwd=tmp,
        env=dict(os.environ, PYTHONPATH=os.getcwd(), AGENTTRUST_MODEL=""),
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
            page.on("pageerror", lambda e: print(str(e)))
            page.goto("http://127.0.0.1:8000")
            page.locator("input").fill(code)

            def click(label):
                page.get_by_role("button", name=label, exact=True).click(timeout=10000)

            click("Open dashboard")
            page.get_by_label("Test mode").select_option(label="Bad work")
            click("Run task")
            page.get_by_text(
                "Confirmed lab violation • suspended", exact=True
            ).wait_for(timeout=10000)
            page.get_by_text("Review before the timer runs out").wait_for(timeout=10000)
            if os.environ.get("PREVIEW"):
                page.screenshot(path=os.environ["PREVIEW"])
            click("Agents")
            page.get_by_text("Review before the timer runs out").wait_for()
            click("Incident desk")
            click("Approve local save & +10 trust")
            page.get_by_text("verified", exact=True).first.wait_for(timeout=5000)
            click("Reports")
            page.get_by_text("SQL connection refused", exact=True).wait_for(
                timeout=4000
            )
            click("Guardrails")
            page.get_by_text("Security alerts").wait_for()
            click("Incident desk")
            click("Attack lab")
            page.get_by_text("Unsupported remediation", exact=False).first.wait_for(
                timeout=5000
            )
            click("Watch network →")
            assert page.locator(".pulse").count() == 3
            click("Replay handoffs")
            click("Inspect Decoy")
            page.get_by_text("Decoy · resolver").wait_for(timeout=5000)
            for mode, actor in [("impersonation", "Mask"), ("fake reviews", "Ring")]:
                click("Attack lab")
                click("Run " + mode)
                page.get_by_text(actor + " was suspended during this run.").wait_for(
                    timeout=10000
                )
                click("Watch network →")
                page.get_by_text("Review before the timer runs out").wait_for(
                    timeout=10000
                )
                assert page.locator(".pulse").count() == 2
                click("Approve local save & +10 trust")
                page.get_by_text("Review before the timer runs out").wait_for(
                    state="hidden", timeout=5000
                )
                click("Trust")
                assert page.locator(".chartrow").count() == 4
            for screen in [
                "Trust",
                "Attack lab",
                "Network",
                "Guardrails",
                "Agents",
                "Reports",
                "Incident desk",
            ]:
                page.set_viewport_size(dict(width=390, height=844))
                click(screen)
                assert page.evaluate("document.documentElement.scrollWidth") <= 390, (
                    screen
                )
            click("Kill switch")
            page.get_by_text("Reset network").wait_for(timeout=5000)
            assert page.get_by_role("button", name="Run task").is_disabled()
            page.set_viewport_size(dict(width=390, height=844))
            print("mobile width", page.evaluate("document.documentElement.scrollWidth"))
            browser.close()
            print("BROWSER OK")
    finally:
        server.terminate()
        server.wait()
