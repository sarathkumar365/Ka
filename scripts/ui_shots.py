"""Retake the real-app screenshots shown beside each section of context/design/components.html.

Run: uv run python scripts/ui_shots.py

Builds the UI, seeds a throwaway data folder with made-up content (scripts/ui_demo_data.py),
starts `ka serve` on a free port against it, signs in through the API and drives the installed
Google Chrome through Playwright. One PNG per section and theme goes to context/design/shots/.
The server and the temp folder are removed at the end, also after a failure. Live data and
port 8000 are never touched. Exit code 1 if any section fails.
"""

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

import httpx
from playwright.sync_api import Page, Route, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.ui_demo_data import seed

SHOTS = ROOT / "context" / "design" / "shots"
DESKTOP = {"width": 1280, "height": 800}
PHONE = {"width": 390, "height": 844}
THEMES = ("dark", "light")
COOKIE = "ka_session"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_server(config: Path, workdir: Path, port: int) -> subprocess.Popen:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("KA_", "OPENROUTER", "OPENAI"))}
    env["KA_CONFIG"] = str(config)
    env["OPENROUTER_API_KEY"] = "demo-key-never-used"  # the adapter wants one; no call is made
    ka = Path(sys.executable).parent / "ka"
    log = (workdir / "server.log").open("w")
    # cwd is the scratch folder, so no .env of the project is read
    return subprocess.Popen(
        [str(ka), "serve", "--port", str(port)], cwd=workdir, env=env, stdout=log, stderr=log
    )


def wait_ready(base: str, proc: subprocess.Popen) -> None:
    for _ in range(100):
        if proc.poll() is not None:
            raise RuntimeError("ka serve exited early; see its log in the scratch folder")
        try:
            if httpx.get(f"{base}/api/auth/status", timeout=1).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.2)
    raise RuntimeError("ka serve did not come up")


def clip_of(page: Page, selector: str, view: dict) -> dict:
    """The element's box cut to the window, so a tall page gives a window-sized shot."""
    box = page.locator(selector).first.bounding_box()
    assert box, f"{selector} has no box"
    x, y = max(box["x"], 0), max(box["y"], 0)
    w = min(box["x"] + box["width"], view["width"]) - x
    h = min(box["y"] + box["height"], view["height"]) - y
    return {"x": x, "y": y, "width": w, "height": h}


def settle(page: Page) -> None:
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(500)


class Shooter:
    def __init__(self, page: Page, base: str, chats: list[str], theme: str, view: dict) -> None:
        self.page, self.base, self.chats, self.theme, self.view = page, base, chats, theme, view

    def go(self, path: str) -> None:
        self.page.goto(self.base + path)
        settle(self.page)

    def save(self, name: str, selector: str, fit: str | None = None) -> None:
        """Save the clip of `selector`; with `fit`, cut it below that element's end (plus room
        for the menu or shadow under it), so a short page is not a window of empty colour."""
        SHOTS.mkdir(parents=True, exist_ok=True)
        clip = clip_of(self.page, selector, self.view)
        if fit:
            end = self.page.locator(fit).first.bounding_box()
            assert end, f"{fit} has no box"
            clip["height"] = min(clip["height"], end["y"] + end["height"] + 32 - clip["y"])
        self.page.screenshot(path=str(SHOTS / f"{name}-{self.theme}.png"), clip=clip)

    # one method per section: the name is the section name with - as _
    def controls(self) -> None:
        self.go("/settings")
        self.save("controls", "main.screen")

    def cards(self) -> None:
        self.go("/pending")
        self.save("cards", "main.screen", fit=".pcard[data-pos=current]")

    def rows(self) -> None:
        self.go("/loops")
        self.save("rows", "main.screen", fit=".tasks")

    def menus(self) -> None:
        self.go("/loops")
        self.page.locator("button[aria-haspopup=menu]").first.click()
        self.page.wait_for_timeout(300)
        self.save("menus", "main.screen", fit="[role=menu]")

    def nav(self) -> None:
        self.go(f"/chat/{self.chats[0]}")
        self.save("nav", "aside.c-sidebar")

    def nav_phone(self) -> None:
        self.go(f"/chat/{self.chats[0]}")
        self.save("nav-phone-bar", "header.c-topbar")  # the open drawer covers New chat
        self.page.get_by_role("button", name="Open menu").click()
        self.page.wait_for_timeout(500)
        self.save("nav-phone", "body")

    def chat(self) -> None:
        self.go(f"/chat/{self.chats[0]}")
        self.page.locator(".activity-pill").first.click()
        self.page.wait_for_timeout(600)
        self.save("chat", "main.screen")

    def notices(self) -> None:
        def refuse(route: Route) -> None:
            route.fulfill(
                status=502, content_type="application/json",
                body='{"detail": "Ka could not reach the model. Try again in a minute."}',
            )  # fmt: skip

        self.page.route("**/api/intake/onboarding", refuse)
        self.go("/onboarding")
        for _ in range(3):
            self.page.get_by_role("button", name="Continue").click()
            self.page.wait_for_timeout(250)
        self.page.locator("textarea").first.fill("I like morning walks.\nI keep a short weekly plan.")
        self.page.get_by_role("button", name="Continue").click()
        self.page.wait_for_timeout(400)
        self.page.get_by_role("button", name="Send to Ka").click()
        self.page.get_by_role("alert").wait_for()
        self.page.wait_for_timeout(1200)  # the ring flies back into the button
        self.save("notices", "main.screen", fit=".obskip")
        self.page.unroute("**/api/intake/onboarding")

    def loading(self) -> None:
        def started(route: Route) -> None:
            # Run now answers 202 at once and the button stays busy until a newer run has ended.
            # Answering here (the server never sees it) means no run ever ends: busy for the shot.
            route.fulfill(status=202, content_type="application/json", body='{"started": true}')

        self.page.route("**/api/loops/*/run", started)
        self.go("/loops")
        self.page.get_by_role("button", name="Run", exact=True).first.click()
        self.page.wait_for_selector("[aria-busy=true]")
        self.page.wait_for_timeout(400)
        self.save("loading", "main.screen", fit=".tasks")
        self.page.unroute("**/api/loops/*/run")


SECTIONS: list[tuple[str, dict]] = [
    ("controls", DESKTOP), ("cards", DESKTOP), ("rows", DESKTOP), ("menus", DESKTOP),
    ("nav", DESKTOP), ("nav_phone", PHONE), ("chat", DESKTOP), ("notices", DESKTOP),
    ("loading", DESKTOP),
]  # fmt: skip


def take_all(base: str, token: str, chats: list[str]) -> list[str]:
    failures: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")  # the installed Chrome; nothing downloaded
        try:
            for theme in THEMES:
                for name, view in SECTIONS:
                    ctx = browser.new_context(viewport=view, reduced_motion="reduce")
                    ctx.add_cookies([{"name": COOKIE, "value": token, "url": base}])
                    ctx.add_init_script(f"localStorage.setItem('ka-theme', '{theme}')")
                    page = ctx.new_page()
                    try:
                        run: Callable[[], None] = getattr(Shooter(page, base, chats, theme, view), name)
                        run()
                        print(f"ok   {name}-{theme}")
                    except Exception as e:  # noqa: BLE001  keep going, report at the end
                        failures.append(f"{name}-{theme}: {type(e).__name__}: {str(e)[:200]}")
                        print(f"FAIL {name}-{theme}")
                    finally:
                        ctx.close()
        finally:
            browser.close()
    return failures


def main() -> int:
    subprocess.run(["npm", "run", "build"], cwd=ROOT / "ui", check=True, capture_output=True)
    work = Path(tempfile.mkdtemp(prefix="ka-shots-"))
    proc: subprocess.Popen | None = None
    try:
        login = seed(work / "demo")
        port = free_port()
        base = f"http://127.0.0.1:{port}"
        proc = start_server(login.config_path, work, port)
        wait_ready(base, proc)
        res = httpx.post(
            f"{base}/api/auth/login", json={"username": login.username, "password": login.password}
        )
        res.raise_for_status()
        token = res.cookies[COOKIE]
        chats = [c["id"] for c in httpx.get(f"{base}/api/conversations", cookies={COOKIE: token}).json()]
        failures = take_all(base, token, chats)
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(10)
            except subprocess.TimeoutExpired:
                proc.kill()
        shutil.rmtree(work, ignore_errors=True)
    for f in failures:
        print(f, file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
