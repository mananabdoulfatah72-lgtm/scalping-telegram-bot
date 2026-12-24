"""The practice of `exercice/`, done as a person does it: the real command, a real browser, the twelve files at once, the answers, the erasing, Ctrl+C.

    uv run --extra scans --with playwright python tests/journey.py --browser msedge

`--browser`: a browser of this computer (msedge, chrome) or the path of one. `--screens`: a folder for a picture of every step.
"""

from __future__ import annotations

import argparse
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import Dialog, Page, expect, sync_playwright
from practice import FOLDER

NAME = "Boulangerie du Quai"
WINDOWS = sys.platform == "win32"
# Ctrl+C is not a message one program can send to another: it is typed in the console of the program, so this joins that console first
TYPE_CTRL_C = "import ctypes, sys; k = ctypes.windll.kernel32; k.FreeConsole(); k.AttachConsole(int(sys.argv[1])) or sys.exit(1); k.SetConsoleCtrlHandler(None, True); k.GenerateConsoleCtrlEvent(0, 0)"
AMOUNTS = ("22,20", "284,60", "18,00", "9,50", "9,20", "6,15")
ANSWERS = ("Erreur, à réclamer", "Je ne l’avais pas vu", "Je ne l’avais pas vu", "Je le savais", "Fausse alerte", "Je ne l’avais pas vu")


class Program:
    """The command of the README, in its own window."""

    def __init__(self, folder: Path, port: int) -> None:
        self.said = folder / "window.txt"
        command = [os.environ.get("UV", "uv"), "run", "--extra", "scans", "owedback", "--data", str(folder), "trial", "--no-browser", "--port", str(port)]
        alone = {"creationflags": subprocess.CREATE_NEW_CONSOLE} if WINDOWS else {"start_new_session": True}
        with self.said.open("wb") as window:
            self.process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=window, stderr=subprocess.STDOUT, **alone)

    def link(self) -> str:
        """The address it gives, as soon as it gives it."""
        for _ in range(1200):
            if found := re.search(r"http://127\.0\.0\.1:\d+/trial/\S+", self.text()):
                return found[0]
            assert self.process.poll() is None, self.text()
            time.sleep(0.1)
        raise AssertionError(f"no link after two minutes: {self.text()}")

    def text(self) -> str:
        return self.said.read_text(encoding=None, errors="replace")  # the encoding of this computer: the one its window uses

    def stop(self) -> float:
        """Ctrl+C, and the seconds it takes."""
        start = time.monotonic()
        if WINDOWS:
            subprocess.run([sys.executable, "-c", TYPE_CTRL_C, str(self.process.pid)], check=True, timeout=20)
        else:
            os.killpg(self.process.pid, signal.SIGINT)
        assert self.process.wait(30) == 0, self.text()
        return time.monotonic() - start


def journey(page: Page, folder: Path, port: int, screens: Path | None) -> None:
    clock = time.monotonic()

    def step(told: str) -> None:
        print(f"{time.monotonic() - clock:6.1f} s  {told}", flush=True)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "the page is wider than the window"
        if screens:
            step.count += 1
            page.screenshot(path=screens / f"{step.count}.png", full_page=True)

    step.count = 0
    program = Program(folder, port)
    link = program.link()
    site = link.split("/trial/")[0]
    page.goto(link)
    step("the first page is there")
    print(program.text())

    page.fill("#name", NAME)
    page.check("input[name=agreed]")
    page.click("form.panel button.button")
    page.wait_for_url(re.compile(r"/app"))
    page.goto(f"{site}/app")
    files = sorted(path for path in FOLDER.iterdir() if path.suffix in (".pdf", ".jpg"))
    assert len(files) == 12
    sending, reading = page.evaluate("() => (({ reading, later }) => [reading, later])(document.querySelector('#files').dataset)")
    page.set_input_files("#files", files)
    expect(page.locator(".tray li")).to_have_count(12)
    for wait in (sending, reading):
        expect(page.locator(".tray li", has_text=wait)).to_have_count(0, timeout=600_000)
    page.wait_for_timeout(2000)  # the list asks for the last news
    step("the twelve files are read")
    for file in page.locator(".tray li").all_inner_texts():
        print("         ", re.sub(r"\s*\n+\s*", " | ", file.strip()))

    page.goto(f"{site}/app/summary")
    left = page.locator("#left-out a.who")
    assert left.count() == 1, left.all_inner_texts()
    left.click()
    expect(page.locator("main")).to_contain_text("Le total hors taxes et la TVA ne donnent pas le total")
    step("one invoice to confirm")
    page.get_by_role("button", name="Les chiffres sont justes").click()
    page.wait_for_load_state()
    page.goto(f"{site}/app/summary")
    told = page.locator("main").inner_text().replace("\u202f", " ").replace("\u00a0", " ")
    assert [amount for amount in AMOUNTS if f"{amount} €" not in told] == [], told
    questions = page.locator("fieldset.answers")
    assert questions.count() == len(ANSWERS), told
    for place, answer in enumerate(ANSWERS):
        questions.nth(place).get_by_text(answer).click()
        page.wait_for_timeout(300)
    step("the summary holds the six problems, and the six answers")

    page.get_by_role("button", name="Effacer sans garder de résultat").click()
    page.wait_for_load_state()
    step("everything is erased")
    kept = [path for path in (folder / "trial").rglob("*") if path.is_file()]
    assert [path for path in kept if "files" in path.relative_to(folder).parts] == [], kept
    assert [path for path in kept if NAME.encode() in path.read_bytes()] == [], "the name of the business is still on the disk"
    assert not (folder / "trials.csv").exists(), "a practice must not count as a trial"

    print(f"          Ctrl+C: {program.stop():.1f} s")
    program = Program(folder, port)  # at once and at the same address, while the browser is still open
    page.goto(program.link())
    expect(page.locator("#name")).to_have_value("")
    step("started again at the same address: nothing is left of the practice")
    print(f"          Ctrl+C: {program.stop():.1f} s")


def main() -> None:
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("--browser", default="msedge" if WINDOWS else "chrome")
    options.add_argument("--port", type=int, default=8080)
    options.add_argument("--screens", type=Path)
    chosen = options.parse_args()
    if chosen.screens:
        chosen.screens.mkdir(parents=True, exist_ok=True)
    sys.stdout.reconfigure(encoding="utf-8")
    which = {"executable_path": chosen.browser} if Path(chosen.browser).exists() else {"channel": chosen.browser}
    wrong: list[str] = []
    with tempfile.TemporaryDirectory(prefix="owedback-journey-", ignore_cleanup_errors=True) as folder, sync_playwright() as tools:
        browser = tools.chromium.launch(**which)
        page = browser.new_context(locale="fr-FR", viewport={"width": 1280, "height": 900}).new_page()
        page.on("console", lambda message: wrong.append(message.text) if message.type == "error" else None)
        page.on("pageerror", lambda problem: wrong.append(str(problem)))

        def agree(question: Dialog) -> None:
            print("          asked:", question.message)
            question.accept()

        page.on("dialog", agree)
        journey(page, Path(folder), chosen.port, chosen.screens)
        browser.close()
    assert wrong == [], wrong
    print("Everything went as LISEZ-MOI.md says.")


if __name__ == "__main__":
    main()
