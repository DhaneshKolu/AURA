"""Run the built UI against a disposable, same-origin API with real browser cookies."""

import os
import secrets
import socket
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def serve():
    # The subprocess always gets a fresh, temporary SQLite URL before importing AURA.
    import uvicorn
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles

    from app.database.base import Base
    from app.database.session import engine
    from app.main import app

    assert engine.dialect.name == "sqlite"
    Base.metadata.create_all(engine)
    dist = ROOT / "frontend" / "dist"
    app.mount("/assets", StaticFiles(directory=dist / "assets"))

    @app.get("/{path:path}")
    def index(path: str):
        return FileResponse(dist / "index.html")

    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[2]), log_level="warning")


def walk(browser, url, width):
    expect.set_options(timeout=12000)
    context = browser.new_context(viewport={"width": width, "height": 840})
    page = context.new_page()
    page.set_default_timeout(10000)
    errors = []
    page.on("pageerror", lambda error: errors.append(error))
    email = f"Reader{width}@example.org"
    password = secrets.token_urlsafe(22)
    new_password = secrets.token_urlsafe(22)

    def fill(label, text):
        page.get_by_label(label, exact=True).fill(text)

    def button(label):
        return page.get_by_role("button", name=label, exact=True)

    def signup(address):
        page.goto(url + "/register")
        fill("Email", address)
        fill("Password", password)
        fill("Confirm password", password)
        button("Create account").click()

    def login(secret):
        expect(page.get_by_role("heading", name="Welcome back")).to_be_visible()
        fill("Email", email.lower())
        fill("Password", secret)
        page.get_by_role("checkbox").check()
        button("Sign in").click()
        expect(button("Sign out")).to_be_visible()

    try:
        signup(email)
        expect(page.get_by_text("Account created.", exact=False)).to_be_visible()
        fill("Password", "wrong")
        button("Sign in").click()
        expect(page.get_by_role("alert")).to_contain_text("didn't match")
        signup(email.lower())
        expect(page.get_by_role("alert")).to_contain_text("already registered")
        page.get_by_text("Sign in instead").click()
        login(password)
        cookie = next(c for c in context.cookies() if c["name"] == "aura_session")
        assert (
            cookie["httpOnly"]
            and cookie["sameSite"] == "Strict"
            and cookie["expires"] > 0
        )
        assert not page.evaluate("localStorage.getItem('aura_access_token')")
        ask = page.get_by_label("Ask AURA")
        ask.fill("Hello")
        ask.press("Enter")
        expect(page.locator(".reply")).to_contain_text("Hi!")
        page.reload()
        expect(page.locator(".reply")).to_contain_text("Hi!")
        # A transient profile failure must not clear an authenticated session.
        page.route("**/api/v1/auth/me", lambda route: route.abort())
        page.reload()
        expect(page.get_by_role("alert")).to_contain_text("couldn’t check your account")
        page.unroute("**/api/v1/auth/me")
        button("Retry").click()
        expect(page.locator(".reply")).to_contain_text("Hi!")
        second = context.new_page()
        second.goto(url + "/app")
        expect(
            second.get_by_role("button", name="Sign out", exact=True)
        ).to_be_visible()
        button("Sign out").click()
        expect(page.get_by_role("heading", name="Welcome back")).to_be_visible()
        expect(second.get_by_role("heading", name="Welcome back")).to_be_visible()
        second.close()
        login(password)
        page.goto(url + "/app/settings")
        page.get_by_text("Change password", exact=True).click()
        fill("Current password", password)
        fill("New password", new_password)
        fill("Confirm new password", new_password)
        button("Update password").click()
        expect(page.get_by_text("Password updated.", exact=False)).to_be_visible()
        login(new_password)
        page.goto(url + "/app/history")
        expect(page.get_by_text("Hello", exact=True).first).to_be_visible()
        assert not errors, errors
        print(
            width,
            "registration, duplicate, failed login, cookie, chat reload, two-tab logout, password change, retained history OK",
            flush=True,
        )
    finally:
        context.close()


def main():
    with TemporaryDirectory() as folder:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        env = dict(
            os.environ,
            DATABASE_URL="sqlite:///" + (Path(folder) / "auth.db").as_posix(),
            APP_ENV="test",
            JWT_SECRET_KEY=secrets.token_urlsafe(48),
            EMBEDDING_WARMUP="false",
            DEBUG="false",
            PYTHONPATH=str(ROOT),
        )
        process = subprocess.Popen(
            [sys.executable, __file__, "serve", str(port)], cwd=folder, env=env
        )
        try:
            deadline = monotonic() + 25
            while monotonic() < deadline and process.poll() is None:
                try:
                    with urlopen(url + "/api/v1/health", timeout=1):
                        break
                except OSError:
                    sleep(0.2)
            else:
                raise RuntimeError("Isolated test API did not start.")
            with sync_playwright() as p:
                browser = p.chromium.launch(
                    executable_path=os.getenv("CHROMIUM_PATH"),
                    args=["--disable-dev-shm-usage", "--disable-gpu"],
                )
                try:
                    for width in (1366, 390):
                        walk(browser, url, width)
                finally:
                    browser.close()
        finally:
            process.terminate()
            process.wait(timeout=15)


if __name__ == "__main__":
    if sys.argv[1:2] == ["serve"]:
        serve()
    else:
        main()
