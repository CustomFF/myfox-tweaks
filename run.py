#!/usr/bin/env python3
"""Puts a Firefox with the tweaks through the map (map.py) and checks it.
check.sh runs it the usual way: on a clone of the repository at master.

    run.py --tweaks DIR ...     the tweaks to check: a checkout of
        myfox-tweaks (its autoconfig/ and chrome/, and its
        scripts/css-report.js for which rules apply)

    run.py --firefox DIR --themes DIR     a Firefox install of its own
        (a copy or a download: the tweaks' autoconfig is written into it),
        started headless on a new profile with the tweaks and MyFox's
        themes (myfox-dark.xpi, myfox-light.xpi from a themes-* release)
        (--port N: its debugger server's port, 6123 if not given)
    run.py --port N                       a Firefox already running
        with a debugger server (devtools.chrome.enabled, no prompt): a test
        profile, never one in use, as the scenarios change its prefs

    --only TEXT     only the scenarios whose name has TEXT (no coverage check)
    --update        write what the scenarios reach now into covered.json
    --update-from DIR   the same from the reports in DIR (and below), with no
                    run: another system's, from a CI run's artifacts
    --out DIR       report-<system>-<channel>.json there: the failures, the rules no scenario
                    reaches, the merged scan

Fails (exit 1) if a check of a scenario fails, or a rule covered.json has
for this system and Firefox channel (linux-stable...) no longer applies in any scenario.
Rules nothing reaches are listed, not failed: each is a state the map
doesn't have yet, or a rule that has outlived what it was for.

--compare DIR: after a whole run, what our rules newly hit since the reports
there (report-<system>-<channel>.json, a release's): a rule that began to hit
another kind of element, with a Firefox update or a change of ours. Printed,
never failed: many are meant. In --out, new-elements-<system>-<channel>.md.

Headless on Linux; on Windows in a window, as there Firefox draws its frame
and menus with the system's (Mica), which headless doesn't have.
"""
import argparse
import glob
import importlib.util
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import map as MAP  # noqa: E402

COVERED = os.path.join(HERE, "covered.json")
RESULT = "globalThis.__myfoxTestResult"
PREFS = {
    "devtools.chrome.enabled": True,
    "devtools.debugger.remote-enabled": True,
    "devtools.debugger.prompt-connection": False,
    "browser.startup.homepage_override.mstone": "ignore",
    "datareporting.policy.dataSubmissionPolicyBypassNotification": True,
    "app.update.disabledForTesting": True,
    "extensions.autoDisableScopes": 0,
    "browser.shell.checkDefaultBrowser": False,
    # Wherever the machine is (GitHub's are in several countries): search
    # engines and parts of Settings differ by region.
    "browser.region.network.url": "",
    "browser.region.update.enabled": False,
    "browser.search.region": "US",
}


def load_css_report(tweaks):
    path = os.path.join(tweaks, "scripts", "css-report.py")
    if not os.path.exists(path):
        sys.exit("No %s: --tweaks is a checkout of myfox-tweaks" % path)
    spec = importlib.util.spec_from_file_location("css_report", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def launch(ROOT, firefox, themes, port):
    """A new profile with the tweaks, Firefox started on it; the process."""
    shutil.copy(os.path.join(ROOT, "autoconfig", "myfox.cfg"), firefox)
    shutil.copy(os.path.join(ROOT, "autoconfig", "autoconfig.js"), os.path.join(firefox, "defaults", "pref"))
    shutil.rmtree(os.path.join(firefox, "myfox"), ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, "autoconfig", "myfox"), os.path.join(firefox, "myfox"))
    profile = tempfile.mkdtemp(prefix="myfox-test-")
    open(os.path.join(profile, ".myfox"), "w").close()
    shutil.copytree(os.path.join(ROOT, "chrome"), os.path.join(profile, "chrome"))
    ext = os.path.join(profile, "extensions")
    os.makedirs(ext)
    for name in ("dark", "light"):
        xpi = os.path.join(themes or "", "myfox-%s.xpi" % name)
        if themes and os.path.exists(xpi):
            shutil.copy(xpi, os.path.join(ext, "myfox-%s-theme@daydve.github.io.xpi" % name))
    with open(os.path.join(profile, "user.js"), "w") as f:
        for k, v in PREFS.items():
            f.write("user_pref(%s, %s);\n" % (json.dumps(k), json.dumps(v)))
    env = dict(os.environ, MOZ_HEADLESS_WIDTH="1366", MOZ_HEADLESS_HEIGHT="768")
    if os.name == "nt":
        # Firefox's launcher process stays while the browser runs: stop()
        # ends the two by its id.
        args = [os.path.join(firefox, "firefox.exe"), "--wait-for-browser", "-width", "1366", "-height", "768"]
    else:
        args = [os.path.join(firefox, "firefox"), "--headless"]
    proc = subprocess.Popen(args + ["-no-remote", "-profile", profile,
                                    "--start-debugger-server", str(port), "about:blank"],
                            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(120):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
            break
        except OSError:
            time.sleep(1)
    else:
        stop(proc, profile)
        sys.exit("Firefox didn't open its debugger server on %d" % port)
    return proc, profile


def stop(proc, profile):
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        proc.kill()
    try:
        proc.wait(30)
    except subprocess.TimeoutExpired:
        pass
    shutil.rmtree(profile, ignore_errors=True)


def browser(css_report):
    """The debugger connection (css-report.py's), with the map's steps."""
    class Browser(css_report.Firefox):
        def call(self, script, params):
            """A script of ours (an async function's body) with params; its JSON."""
            with open(os.path.join(HERE, script)) as f:
                body = f.read()
            code = "async (w, d) => {%s\n}" % params["js"] if params.get("js") else "null"
            self.eval("%s = null; { const params = %s; const stepCode = %s; (%s).then(v => %s = v, e => %s = 'ERROR ' + e + '\\n' + e.stack); } 'started'"
                      % (RESULT, json.dumps(params), code, body.strip().rstrip(";"), RESULT, RESULT))
            while self.eval("%s === null ? 'running' : 'done'" % RESULT) == "running":
                time.sleep(0.3)
            text = self.eval(RESULT)
            if text.startswith("ERROR "):
                sys.exit("Firefox: " + text[6:])
            return json.loads(text)

        def ready(self):
            """The window started, and MyFox's first-start work done (the theme
            on, the sidebar's tools set: both wait on Firefox)."""
            for _ in range(90):
                if self.eval("!!Services.wm.getMostRecentWindow('navigator:browser')?.gBrowserInit?.delayedStartupFinished"
                             " && Services.prefs.getBoolPref('myfox.themeApplied', false)"
                             " && Services.prefs.getBoolPref('myfox.sidebarToolsInitialized', false)"):
                    time.sleep(1)
                    return
                time.sleep(1)
            sys.exit("The browser window or MyFox's first start didn't finish")

        def system(self):
            name = self.eval("Services.appinfo.OS")
            return {"WINNT": "windows", "Darwin": "mac"}.get(name, name.lower())

        def channel(self):
            ch = self.eval("Services.prefs.getDefaultBranch('').getCharPref('app.update.channel', '')")
            return "beta" if ch in ("beta", "aurora") else "stable"

    return Browser


def key(rule):
    return rule["file"] + " | " + rule["selector"]


def merge(into, report):
    for r in report["rules"]:
        k = key(r)
        if k not in into:
            into[k] = {"file": r["file"], "line": r["line"], "selector": r["selector"], "matches": {}}
        for d, n in r["matches"].items():
            into[k]["matches"][d] = max(into[k]["matches"].get(d, 0), n)


def kinds(rule):
    """The kinds of element a rule hit, without the numbers Firefox puts in
    ids (a tab's, a panel's), which differ from run to run."""
    return {re.sub(r"\d+", "N", d) for d in rule["matches"]}


def compare(old, rules):
    """{element kind: [rules that hit it now and didn't]}, for the rules that
    were there and hit something."""
    before = {key(r): kinds(r) for r in old["rules"] if r["matches"]}
    new = {}
    for k, r in sorted(rules.items()):
        for d in sorted(kinds(r) - before[k]) if k in before else ():
            new.setdefault(d, []).append(k)
    return new


def compare_text(old, rules, version, target):
    new = compare(old, rules)
    known = {key(r) for r in old["rules"]}
    # A rewritten selector is another rule here: what it hits, in short.
    added = sorted(k for k, r in rules.items() if k not in known and r["matches"])
    head = "%s: new elements under our rules since Firefox %s" % (target, old["firefox"])
    if old["firefox"] != version:
        head += " (now %s)" % version
    lines = ["%s: %s" % (head, len(new) or "none"), ""]
    for d, ks in sorted(new.items()):
        lines.append("- `%s`: %d rule%s" % (d, len(ks), "" if len(ks) == 1 else "s"))
        lines += ["  - `%s`" % k for k in ks[:5]]
        if len(ks) > 5:
            lines.append("  - and %d more" % (len(ks) - 5))
    if added:
        lines += ["", "New or rewritten rules, and the kinds of element they hit: %d" % len(added), ""]
        for k in added:
            hit = sorted(kinds(rules[k]))
            lines.append("- `%s`: %d (%s%s)" % (k, len(hit), "; ".join(hit[:3]), "; ..." if len(hit) > 3 else ""))
    return "\n".join(lines).rstrip() + "\n"


def load_covered():
    if not os.path.exists(COVERED):
        return {}
    with open(COVERED) as f:
        return json.load(f)


def save_covered(target, reached):
    covered = load_covered()
    covered[target] = reached
    with open(COVERED, "w") as f:
        json.dump(covered, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    print("\ncovered.json: %d rules for %s" % (len(reached), target))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tweaks", metavar="DIR", help="a checkout of myfox-tweaks")
    p.add_argument("--firefox", metavar="DIR")
    p.add_argument("--themes", metavar="DIR", help="myfox-dark.xpi and myfox-light.xpi")
    p.add_argument("--port", type=int)
    p.add_argument("--only", metavar="TEXT")
    p.add_argument("--update", action="store_true")
    p.add_argument("--update-from", metavar="DIR")
    p.add_argument("--compare", metavar="DIR")
    p.add_argument("--out", metavar="DIR")
    a = p.parse_args()
    if a.update_from:
        for path in sorted(glob.glob(os.path.join(a.update_from, "**", "report-*.json"), recursive=True)):
            with open(path) as f:
                report = json.load(f)
            if report["only"] or report["failures"]:
                sys.exit("%s isn't a whole run with no failed check" % path)
            save_covered(report["target"], sorted(key(x) for x in report["rules"] if x["matches"]))
        return
    if not a.tweaks:
        p.error("--tweaks")
    if not a.firefox and not a.port:
        p.error("--firefox or --port")
    if a.firefox and not a.themes:
        p.error("--firefox needs --themes: the tabs' and controls' styles are only for MyFox's themes")

    tweaks = os.path.abspath(a.tweaks)
    Browser = browser(load_css_report(tweaks))
    proc = profile = None
    port = a.port or 6123
    if a.firefox:
        proc, profile = launch(tweaks, a.firefox, a.themes, port)
    try:
        ff = Browser(port)
        ff.ready()
        system = ff.system()
        target = system + "-" + ff.channel()
        version = ff.eval("Services.appinfo.version")
        theme = ff.eval("Services.prefs.getStringPref('extensions.activeThemeID', '')")
        print("Firefox %s (%s), theme %s" % (version, target, theme))
        if not theme.startswith("myfox-"):
            sys.exit("Not a MyFox theme: the tabs' and controls' styles would be off")

        failures, rules, no_baseline = [], {}, False
        scenarios = [s for s in MAP.SCENARIOS if (not a.only or a.only in s["name"])
                     and s.get("system", system) == system]
        prefs = sorted({k for s in MAP.SCENARIOS for st in s["steps"] for k in st.get("prefs", {})})
        for s in scenarios:
            bad = []
            for i, step in enumerate(s["steps"]):
                params = {k: step[k] for k in ("prefs", "js", "hover", "expect") if k in step}
                if i == 0:
                    params["reset"] = {"prefs": prefs}
                r = ff.call("map.js", params)
                bad += ["step %d: %s" % (i + 1, f) for f in r["failures"]]
                merge(rules, ff.run({}))
            print("%s  %s" % ("FAIL" if bad else "ok  ", s["name"]))
            for f in bad:
                print("        " + f)
            failures += [s["name"] + ", " + f for f in bad]
        # The pages and sidebar panels, from the window as it was at the start.
        ff.call("map.js", {"reset": {"prefs": prefs}})
        if not a.only:
            merge(rules, ff.run({"views": True}))
            print("ok    pages and sidebar panels (coverage only)")

        reached = sorted(k for k, r in rules.items() if r["matches"])
        never = sorted(k for k, r in rules.items() if not r["matches"])
        lost = []
        if not a.only:
            if a.update:
                save_covered(target, reached)
            else:
                covered = load_covered()
                no_baseline = target not in covered
                was = covered.get(target, [])
                lost = [k for k in was if k not in rules or not rules[k]["matches"]]
                new = [k for k in reached if k not in was]
                if lost:
                    print("\nApplied before, in no scenario now: %d" % len(lost))
                    for k in lost:
                        print("  " + k[:160])
                if new:
                    print("\nApplies now, not in covered.json (--update to add): %d" % len(new))
            print("\nRules no scenario reaches: %d (in report-%s.json with --out)" % (len(never), target))

        if a.out:
            os.makedirs(a.out, exist_ok=True)
            with open(os.path.join(a.out, "report-%s.json" % target), "w") as f:
                json.dump({"firefox": version, "target": target, "only": a.only, "failures": failures, "lost": lost,
                           "unreached": never, "rules": list(rules.values())}, f, ensure_ascii=False, indent=1)
        if a.compare and not a.only:
            path = os.path.join(a.compare, "report-%s.json" % target)
            if os.path.exists(path):
                with open(path) as f:
                    old = json.load(f)
                text = compare_text(old, rules, version, target)
            else:
                text = "%s: no report of a release to compare with\n" % target
            print("\n" + text)
            if a.out:
                with open(os.path.join(a.out, "new-elements-%s.md" % target), "w") as f:
                    f.write(text)
        if failures or lost or no_baseline:
            print("\nFAILED: %d check(s), %d rule(s) lost" % (len(failures), len(lost)))
            if no_baseline:
                print("covered.json has nothing for %s" % target)
            sys.exit(1)
        print("\nOK")
    finally:
        if proc:
            stop(proc, profile)


if __name__ == "__main__":
    main()
