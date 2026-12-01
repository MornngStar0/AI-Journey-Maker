"""
End-to-end Playwright browser test exercising the live FastAPI backend + Next.js frontend UI:
Register -> Create Project -> Capture Session -> Upload Transcript & Record Event ->
Run AI Processing -> Inspect Journey Builder -> Approve in Review Queue ->
Step through QA Interactive Viewer -> Export PDF & capture UI screenshots.
"""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from alembic import command
from alembic.config import Config
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[2]
API_DIR = REPO_ROOT / "services" / "api"
WEB_DIR = REPO_ROOT / "apps" / "web"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
ARTIFACTS_DIR = Path(
    os.environ.get(
        "E2E_SCREENSHOT_DIR",
        str(REPO_ROOT / "test-results" / "e2e-screenshots"),
    )
)


def wait_for_http(url: str, timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            r = httpx.get(url, timeout=2.0)
            if r.status_code < 500:
                return
        except Exception:
            pass
        time.sleep(0.5)
    raise TimeoutError(f"Service did not become ready at {url}")


def test_full_ui_user_journey():
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp_path = Path(tmp)
        db_file = tmp_path / "e2e.sqlite"
        storage_dir = tmp_path / "storage"
        storage_dir.mkdir(parents=True, exist_ok=True)

        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{db_file.as_posix()}"
        env["STORAGE_BACKEND"] = "local"
        env["LOCAL_STORAGE_PATH"] = str(storage_dir)
        env["CELERY_TASK_ALWAYS_EAGER"] = "true"
        env["AI_PROVIDER"] = "local_dev"
        env["APP_ENV"] = "test"
        env["JWT_SECRET_KEY"] = "e2e-secret-key-at-least-32-bytes-long-9999"
        env["CORS_ORIGINS"] = "http://localhost:3100,http://127.0.0.1:3100"
        env["PYTHONPATH"] = f"{REPO_ROOT}{os.pathsep}{API_DIR}"

        # Run Alembic migrations cleanly
        alembic_cfg = Config(str(API_DIR / "alembic.ini"))
        alembic_cfg.set_main_option("script_location", str(API_DIR / "alembic"))
        alembic_cfg.set_main_option("sqlalchemy.url", env["DATABASE_URL"])
        os.environ["DATABASE_URL"] = env["DATABASE_URL"]
        command.upgrade(alembic_cfg, "head")

        api_log = open(tmp_path / "api.log", "w", encoding="utf-8")
        web_log = open(tmp_path / "web.log", "w", encoding="utf-8")

        python_exe = str(API_DIR / ".venv" / "Scripts" / "python.exe")
        api_proc = subprocess.Popen(
            [python_exe, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
            cwd=str(API_DIR),
            env=env,
            stdout=api_log,
            stderr=subprocess.STDOUT,
        )
        web_env = os.environ.copy()
        web_env["NEXT_PUBLIC_API_URL"] = "http://localhost:8000/api/v1"
        web_env["PORT"] = "3100"
        npm_cmd = "npm.cmd" if sys.platform == "win32" else "npm"
        web_proc = subprocess.Popen(
            [npm_cmd, "run", "start", "--", "-p", "3100"],
            cwd=str(WEB_DIR),
            env=web_env,
            stdout=web_log,
            stderr=subprocess.STDOUT,
        )

        try:
            wait_for_http("http://localhost:8000/health/live", timeout=30)
            wait_for_http("http://localhost:3100/", timeout=40)

            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_page(viewport={"width": 1366, "height": 840})
                console_logs: list[str] = []
                page.on("console", lambda m: console_logs.append(f"[{m.type}] {m.text}"))
                page.on("pageerror", lambda e: console_logs.append(f"[pageerror] {e}"))
                page.on("request", lambda req: console_logs.append(f"[req] {req.method} {req.url}") if ":8000" in req.url else None)
                page.on("response", lambda r: console_logs.append(f"[http {r.status}] {r.url}") if ":8000" in r.url or r.status >= 400 else None)

                # 1. Landing Page
                page.goto("http://localhost:3100/", wait_until="networkidle")
                page.screenshot(path=str(ARTIFACTS_DIR / "01-landing.png"))

                # 2. Register & Create Organization -> redirects straight to Create Project onboarding
                page.goto("http://localhost:3100/register", wait_until="networkidle")
                page.fill('input[placeholder="Priya Sharma"]', "Aarav QA Lead")
                page.fill('input[placeholder="priya@acme.com"]', "aarav.e2e@example.com")
                page.fill('input[placeholder="Minimum 8 characters"]', "StrongPassword!123")
                page.fill('input[placeholder="Acme QA Engineering"]', "E2E QA Labs")
                page.click('button[type="submit"]')
                page.wait_for_url("**/app/projects**", timeout=15000)

                # Verify Dashboard Quick Start banner
                page.goto("http://localhost:3100/app", wait_until="networkidle")
                page.wait_for_selector("text=Welcome back, Aarav QA Lead")
                page.wait_for_selector("text=Create your first project to start capturing in 1 click")
                page.screenshot(path=str(ARTIFACTS_DIR / "02-dashboard.png"))

                # 3. Create Project with Default App URL -> auto-redirects to Capture Center Step 2
                page.goto("http://localhost:3100/app/projects", wait_until="networkidle")
                page.fill('input[placeholder*="Application name"]', "Billing Portal")
                page.fill('input[placeholder*="Default App URL"]', "https://billing.example.com")
                page.fill('input[placeholder*="Description"]', "Invoice & Subscription App")
                page.click('button:has-text("Create Project")')
                page.wait_for_url("**/app/capture**", timeout=15000)
                page.wait_for_selector("text=Quick Capture Launch", timeout=15000)
                page.wait_for_selector("text=Billing Portal Journey", timeout=15000)
                page.screenshot(path=str(ARTIFACTS_DIR / "03-projects.png"))

                # 4. Expand Manual Capture, Create Session, Record Event, Upload Transcript, Run Processing
                page.click('button:has-text("Show Manual Capture")')
                page.fill('input[placeholder*="Session title"]', "Invoice Creation Walkthrough")
                page.click('button:has-text("Create Session")')
                page.wait_for_selector("text=Invoice Creation Walkthrough")
                page.click('button:has-text("Record Event")')
                page.wait_for_selector("text=Events: 1")
                page.fill(
                    'textarea[placeholder*="First open"]',
                    "Aarav QA Lead: Click Submit Order and the invoice status must become Pending.",
                )
                page.click('button:has-text("Upload Transcript")')
                page.wait_for_selector("text=Transcript segments saved")
                page.screenshot(path=str(ARTIFACTS_DIR / "04-capture-center.png"))

                page.click('button:has-text("Run AI Processing Pipeline")')
                page.wait_for_url("**/app/processing", timeout=15000)
                page.wait_for_selector("text=completed", timeout=15000)
                page.screenshot(path=str(ARTIFACTS_DIR / "05-processing-center.png"))

                # 5. Workflows & Journey Builder
                page.goto("http://localhost:3100/app/workflows", wait_until="networkidle")
                page.wait_for_selector("text=Invoice Creation Walkthrough")
                page.click('a:has-text("Journey Builder")')
                page.wait_for_url("**/builder", timeout=15000)
                page.wait_for_selector("text=Step 1 Inspector", timeout=15000)
                page.screenshot(path=str(ARTIFACTS_DIR / "06-journey-builder.png"))

                # 6. Review Queue & Approve
                page.goto("http://localhost:3100/app/reviews", wait_until="networkidle")
                page.wait_for_selector("text=Approve & Publish", timeout=15000)
                page.click('button:has-text("Approve & Publish")')
                page.wait_for_selector("text=approved", timeout=15000)
                page.screenshot(path=str(ARTIFACTS_DIR / "07-reviews.png"))

                # 7. QA Interactive Viewer & Export PDF
                page.goto("http://localhost:3100/app/workflows", wait_until="networkidle")
                page.wait_for_selector("text=Invoice Creation Walkthrough")
                page.click('a:has-text("QA Viewer")')
                page.wait_for_url("**/viewer", timeout=15000)
                try:
                    page.wait_for_selector("text=Observed Result (Demo)", timeout=15000)
                except Exception:
                    page.screenshot(path=str(ARTIFACTS_DIR / "debug-viewer-timeout.png"))
                    print("DEBUG VIEWER URL:", page.url)
                    print("DEBUG VIEWER TEXT:", page.inner_text("body")[:1000])
                    print("CONSOLE LOGS:", console_logs[-20:])
                    raise
                page.screenshot(path=str(ARTIFACTS_DIR / "08-qa-viewer.png"))

                page.click('button:has-text("Export PDF")')
                page.wait_for_url("**/app/exports", timeout=15000)
                page.wait_for_selector("text=Download PDF", timeout=20000)
                page.screenshot(path=str(ARTIFACTS_DIR / "09-exports.png"))

                browser.close()
        finally:
            api_proc.terminate()
            web_proc.terminate()
            api_proc.wait(timeout=5)
            web_proc.wait(timeout=5)
            api_log.close()
            web_log.close()
