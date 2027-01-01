"""Daily update: re-read each chain's official menu page, keep the data only when it passes the checks, rebuild docs/.

Usage:  python update.py [--offline]      (--offline: rebuild docs/ from data/ without fetching)
For each chain: fetch the official page, parse it, and check that every price line sits under its item in the
official text. A page that fails to load or parse, fails that check, or suddenly lists far fewer items keeps the
old data (nothing wrong is published) and the run ends with exit code 1, so GitHub marks it failed and emails.
Unchanged prices only move the check date forward; changed prices also move the 'changed' date and are logged.

Shops whose own website prints the menu (kind official_site, 2026-12-02): OFFICIAL ones are read by their own module
the same way (every page re-read, every price checked against the page, the old data kept when anything does not
read); WATCHED ones print the menu as images, so the bot only compares the menu page and the images with what was there
when a person typed them out, and moves the check date only when nothing changed. robots.txt is read first. Their
problems are logged (data/changes.log for a changed menu, the run log otherwise) but do not fail the run.
"""
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tw import kebuke, louisa, pages, shuang_lian, wumamii
from tw.text import page_text

ROOT = Path(__file__).resolve().parent
CHAINS = [kebuke, louisa]
OFFICIAL = [wumamii]
WATCHED = [shuang_lian]
UA = {"User-Agent": "Mozilla/5.0 (compatible; MenuCheckBot/1.0; +https://alpha-0619.github.io/taiwan-menus/)"}
DATES = ("first_seen", "changed", "checked", "info_checked")


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
        return r.read()


_robots = {}


def robots_ok(url):
    """The site's robots.txt, read with our own User-Agent: 404 means no rules, 401/403 means keep out."""
    p = urllib.parse.urlsplit(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            rp.parse(fetch(base + "/robots.txt").decode("utf-8", "replace").splitlines())
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                rp.disallow_all = True
            else:
                rp.allow_all = True
        _robots[base] = rp
    return _robots[base].can_fetch("MenuCheckBot", url)


def get_all(urls):
    """Each URL in turn, 1.5 s apart, after robots.txt."""
    out = {}
    for n, url in enumerate(urls):
        if not robots_ok(url):
            raise ValueError(f"robots.txt disallows {url}")
        if n:
            time.sleep(1.5)
        out[url] = fetch(url)
    return out


def log_change(today, line):
    """One line in data/changes.log, not repeated while the same change is still waiting for a person."""
    log = ROOT / "data" / "changes.log"
    if line in log.read_text(encoding="utf-8"):
        return
    with log.open("a", encoding="utf-8", newline="\n") as f:
        f.write(f"{today} {line}\n")


def run_official(mod, today, notes):
    path = ROOT / "data" / f"{mod.SLUG}.json"
    old = json.loads(path.read_text(encoding="utf-8"))
    try:
        raws = get_all(list(mod.URLS.values()))
        texts = {k: page_text(raws[u]) for k, u in mod.URLS.items()}
        rec = mod.parse(texts)
        bad = mod.check(rec, texts)
        if bad:
            raise ValueError(f"the pages no longer read as before: {bad[:5]}")
    except Exception as e:  # noqa: BLE001  keep the old data, say why
        notes.append(f"{mod.SLUG}: {type(e).__name__}: {e} (old data kept)")
        return
    core = lambda r: {k: v for k, v in r.items() if k not in DATES}
    same = core(old) == core(rec)
    rec["first_seen"] = old.get("first_seen", today)
    rec["changed"] = old["changed"] if same else today
    rec["checked"] = rec["info_checked"] = today
    path.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    if not same:
        log_change(today, f"{mod.SLUG}: the shop's own pages changed; the page now follows them")
    print(f"{mod.SLUG}: {'unchanged' if same else 'CHANGED'}, checked {today}")


def run_watched(mod, today, notes):
    path = ROOT / "data" / f"{mod.SLUG}.json"
    old = json.loads(path.read_text(encoding="utf-8"))
    try:
        got = {u: mod.digest(u, raw) for u, raw in get_all(mod.WATCH).items()}
    except Exception as e:  # noqa: BLE001
        notes.append(f"{mod.SLUG}: {type(e).__name__}: {e} (old data kept)")
        return
    known = old.get("watch", {})
    moved = sorted(u for u in got if u in known and got[u] != known[u])
    if moved or not known:
        log_change(today, f"{mod.SLUG}: the shop's menu changed ({', '.join(moved) or 'nothing to compare with'}); "
                          "old data kept, a person has to read the new menu")
        print(f"{mod.SLUG}: CHANGED, old data kept")
        return
    first = [u for u in got if u not in known]  # first sight of a file: remember it, move the date from the next run
    old["watch"] = {**known, **got}
    if not first:
        old["checked"] = old["info_checked"] = today
    path.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"{mod.SLUG}: unchanged" + (f", started watching {len(first)} file(s)" if first else f", checked {today}"))


def read_chain(chain):
    """A chain with one menu page has URL; one with a page per category also has categories(), which reads from the page
    at URL which ones there are today (they are fetched one at a time)."""
    if hasattr(chain, "categories"):
        raws = {chain.URL: fetch(chain.URL)}
        for url, _ in chain.categories(raws[chain.URL]):
            time.sleep(1.5)
            raws[url] = fetch(url)
        return chain.parse(raws)
    return chain.parse(fetch(chain.URL))


def priced(rec):
    return [(s["name"], it["name_zh"], json.dumps(it["prices_by_list"], ensure_ascii=False, sort_keys=True))
            for s in rec["sections"] for it in s["items"]]


def main():
    today = datetime.now(timezone(timedelta(hours=8))).date().isoformat()  # Taiwan: UTC+8, no daylight saving
    failed = []
    for chain in CHAINS:
        path = ROOT / "data" / f"{chain.SLUG}.json"
        old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
        if "--offline" in sys.argv:
            continue
        try:
            rec, text = read_chain(chain)
            n_new = sum(len(s["items"]) for s in rec["sections"])
            n_old = sum(len(s["items"]) for s in old["sections"]) if old else 0
            bad = chain.check(rec, text)
            if bad:
                raise ValueError(f"price lines not under their item in the official text: {bad[:5]}")
            if n_new < 20 or (n_old and n_new < 0.7 * n_old):
                raise ValueError(f"only {n_new} items (was {n_old}): the page may have changed shape")
        except Exception as e:  # noqa: BLE001  keep the old data, report, go on with the next chain
            failed.append(f"{chain.SLUG}: {type(e).__name__}: {e}")
            continue
        same = old is not None and priced(old) == priced(rec)
        rec["first_seen"] = (old or {}).get("first_seen", today)
        rec["changed"] = old["changed"] if same else today
        rec["checked"] = today
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
        (ROOT / "snapshots").mkdir(exist_ok=True)
        (ROOT / "snapshots" / f"{chain.SLUG}.txt").write_text(text, encoding="utf-8", newline="\n")
        if not same and old is not None:
            before, after = set(priced(old)), set(priced(rec))
            with (ROOT / "data" / "changes.log").open("a", encoding="utf-8", newline="\n") as log:
                log.write(f"{today} {chain.SLUG}: {len(after - before)} new or changed, {len(before - after)} gone\n")
        print(f"{chain.SLUG}: {'unchanged' if same else 'CHANGED'}, {sum(len(s['items']) for s in rec['sections'])} items, checked {today}")
    notes = []
    if "--offline" not in sys.argv:
        for mod in OFFICIAL:
            run_official(mod, today, notes)
        for mod in WATCHED:
            run_watched(mod, today, notes)
    urls = pages.build(ROOT)
    print(f"built {len(urls)} pages")
    if notes:
        print("NOT READ (old data kept, the run still counts as done):\n  " + "\n  ".join(notes))
    if failed:
        print("FAILED (old data kept):\n  " + "\n  ".join(failed))
        sys.exit(1)


if __name__ == "__main__":
    main()
