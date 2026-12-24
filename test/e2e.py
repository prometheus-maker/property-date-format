#!/home/prometheus/.local/venv-pw/bin/python
"""End-to-end test in real Obsidian (headless, tools/obsidian/rig.py): display, typing, Enter, blur, and Escape cancel.
Usage: test/e2e.py"""
import pathlib, sys, tempfile
sys.path.insert(0, str(pathlib.Path.home() / "prometheus/tools/obsidian"))
from rig import Obsidian

HERE = pathlib.Path(__file__).parent
vault = pathlib.Path(tempfile.mkdtemp(prefix="pdf-"))
(vault / "Test.md").write_text("---\ndue: 2026-08-15\nmeeting: 2026-03-09T14:05\ntitle: hello\n---\nBody\n")
data = vault / ".obsidian/plugins/property-date-format/data.json"
data.parent.mkdir(parents=True)
data.write_text('{"dateFormat": "DD.MM.YYYY", "timeFormat": "HH:mm"}')
results = []
errs = []

def check(name, ok, detail=""):
    results.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name, detail, flush=True)

def note():
    return (vault / "Test.md").read_text()

with Obsidian(vault, plugins=[HERE.parent]) as w:
    w.set_default_timeout(15000)
    w.on("pageerror", lambda e: errs.append(str(e)[:200]))
    w.evaluate("async () => { await app.workspace.getLeaf(false).openFile(app.vault.getAbstractFileByPath('Test.md')); }")
    w.wait_for_timeout(2000)
    check("plugin loaded", w.evaluate("!!app.plugins.plugins['property-date-format']"))

    vals = lambda: w.evaluate("() => [...document.querySelectorAll('.pdf-text')].map(e => e.value)")
    bad = lambda: w.evaluate("() => [...document.querySelectorAll('.pdf-text')].map(e => e.classList.contains('pdf-bad'))")
    check("dates shown in own format", vals() == ["15.08.2026", "09.03.2026 14:05"], str(vals()))

    t0, t1 = w.locator(".pdf-text").nth(0), w.locator(".pdf-text").nth(1)

    # 1. Escape cancels a valid edit: old value shown, note not saved.
    t0.click(); w.keyboard.press("Control+a"); w.keyboard.type("24.12.2026"); w.keyboard.press("Escape")
    w.wait_for_timeout(1500)
    check("Escape cancels a valid edit: note unchanged", "due: 2026-08-15" in note())
    check("Escape cancels a valid edit: old value shown", vals()[0] == "15.08.2026", str(vals()))
    check("Escape leaves no error mark", not any(bad()), str(bad()))

    # 2. Invalid text then Escape: field returns to the old value without the error mark.
    t0.click(); w.keyboard.press("Control+a"); w.keyboard.type("31.02.2026"); w.keyboard.press("Enter")
    w.wait_for_timeout(1000)
    check("invalid date is marked bad and not saved", bad()[0] and "due: 2026-08-15" in note(), str(bad()))
    t0.click(); w.keyboard.press("Escape")
    w.wait_for_timeout(1000)
    check("Escape clears the error and restores the old value", vals()[0] == "15.08.2026" and not any(bad()), f"{vals()} {bad()}")

    # 3. Valid date + Enter saves it.
    t0.click(); w.keyboard.press("Control+a"); w.keyboard.type("24.12.2026"); w.keyboard.press("Enter")
    w.wait_for_timeout(2000)
    check("Enter saves a typed date", "due: 2026-12-24" in note(), note())
    check("field shows the saved date", vals()[0] == "24.12.2026", str(vals()))

    # 4. Valid datetime + blur (leaving the field) saves it.
    t1.click(); w.keyboard.press("Control+a"); w.keyboard.type("01.04.2027 09:30"); w.keyboard.press("Tab")
    w.wait_for_timeout(2000)
    check("blur saves a typed date & time", "meeting: 2027-04-01T09:30" in note(), note())
    check("no page errors", not errs, str(errs))

print(f"{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
