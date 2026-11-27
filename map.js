// Run by run.py inside Firefox's parent process (the debugger's console),
// with `params` set: puts the browser window into one step of a scenario of
// map.py and checks what the step expects. Returns a JSON string:
// {failures: [text...]}.
//
// params.reset: the window put back before anything else: the prefs named
// as they were before the first scenario, one tab, no sidebar, no locked
// :hover, no menu or panel open, the launcher expanded or not as at the
// start.
// params.prefs: {name: value} to set. params.js: code run with `w` (the
// window) and `d` (its document), run.py's stepCode. params.hover: selectors to lock :hover on.
// params.expect: the checks, as map.py describes them.
(async () => {
  const w = Services.wm.getMostRecentWindow("navigator:browser");
  const d = w.document;
  const failures = [];
  const wait = (ms) => new Promise(r => w.setTimeout(r, ms));
  const frame = () => new Promise(r => w.requestAnimationFrame(r));

  // Whatever moves (the sidebar's width, a button fading in) is put at its
  // end, and the layout given a moment for the modules' observers.
  async function settle() {
    for (let i = 0; i < 3; i++) {
      await frame();
      await frame();
      for (let a of d.getAnimations()) {
        try { a.finish(); } catch (e) {}
      }
      await wait(150);
    }
  }

  // "a >>> b": b in the shadow DOM of a (any number of levels).
  function find(sel, all) {
    let parts = sel.split(">>>").map(s => s.trim());
    let roots = [d];
    for (let i = 0; i < parts.length; i++) {
      let found = [];
      for (let r of roots) found.push(...r.querySelectorAll(parts[i]));
      if (i === parts.length - 1) return all ? found : found[0] || null;
      roots = found.map(e => e.openOrClosedShadowRoot).filter(Boolean);
    }
    return all ? [] : null;
  }

  const locked = w.__myfoxTestLocks || (w.__myfoxTestLocks = []);

  // Every pref the map touches, as the profile had it before the first
  // scenario: put back, not cleared (MyFox sets some of them once per
  // profile, sidebar.launcherAboveSidebar for one, and won't again).
  const setPref = (name, value) => {
    if (typeof value === "boolean") Services.prefs.setBoolPref(name, value);
    else if (Number.isInteger(value)) Services.prefs.setIntPref(name, value);
    else Services.prefs.setStringPref(name, value);
  };
  if (params.reset) {
    let start = w.__myfoxTestStart;
    if (!start) {
      start = w.__myfoxTestStart = { prefs: {}, expanded: w.SidebarController?._state?.launcherExpanded };
      for (let p of params.reset.prefs) {
        let type = Services.prefs.getPrefType(p);
        start.prefs[p] = !Services.prefs.prefHasUserValue(p) ? null
          : type === Services.prefs.PREF_BOOL ? Services.prefs.getBoolPref(p)
          : type === Services.prefs.PREF_INT ? Services.prefs.getIntPref(p)
          : Services.prefs.getStringPref(p);
      }
    }
    // A step's :hover holds through the scenario's later steps.
    for (let el of locked.splice(0)) InspectorUtils.removePseudoClassLock(el, ":hover");
    for (let [p, value] of Object.entries(start.prefs)) {
      if (value === null) Services.prefs.clearUserPref(p);
      else setPref(p, value);
    }
    let gb = w.gBrowser;
    for (let tab of [...gb.tabs]) {
      if (tab.pinned) gb.unpinTab(tab);
    }
    gb.selectedTab = gb.tabs[0];
    gb.removeAllTabsBut(gb.tabs[0], { animate: false });
    w.SidebarController?.hide?.();
    for (let popup of d.querySelectorAll("panel, menupopup")) {
      if (popup.state === "open" || popup.state === "showing") popup.hidePopup();
    }
    if (w.SidebarController?._state && start.expanded !== undefined) {
      w.SidebarController._state.launcherExpanded = start.expanded;
    }
    await settle();
  }

  for (let [name, value] of Object.entries(params.prefs || {})) setPref(name, value);
  if (params.prefs) await settle();
  // The step's code, put in by run.py as a function (the window's CSP
  // allows no Function()).
  if (params.js) {
    try {
      await stepCode(w, d);
    } catch (e) {
      failures.push("js: " + e);
    }
    await settle();
  }
  for (let sel of params.hover || []) {
    let el = find(sel);
    if (!el) { failures.push("hover: nothing matches " + sel); continue; }
    InspectorUtils.addPseudoClassLock(el, ":hover", true);
    locked.push(el);
  }
  if (params.hover) await settle();

  const rect = (sel) => {
    let el = find(sel);
    if (!el) throw new Error("nothing matches " + sel);
    return el.getBoundingClientRect();
  };
  const shown = (el) => {
    let r = el.getBoundingClientRect(), cs = w.getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.visibility !== "hidden" && parseFloat(cs.opacity) > 0;
  };
  const near = (a, b) => Math.abs(a - b) <= 1;
  const px = (r) => "x " + Math.round(r.left) + "–" + Math.round(r.right) + ", y " + Math.round(r.top) + "–" + Math.round(r.bottom);

  // Each check: [kind, ...args]; true or a text saying what is wrong.
  const CHECKS = {
    exists: (sel) => !!find(sel) || "missing",
    absent: (sel) => !find(sel) || "is there",
    inside: (sel, outer) => {
      let el = find(sel), o = find(outer);
      if (!el || !o) return (el ? outer : sel) + " missing";
      return o.contains(el) || "is in " + (el.parentNode?.id || el.parentNode?.localName);
    },
    // Shown: a size on screen, not made invisible or transparent.
    visible: (sel) => {
      let el = find(sel);
      if (!el) return "missing";
      return shown(el) || "not shown (" + px(el.getBoundingClientRect()) + ", opacity " + w.getComputedStyle(el).opacity + ")";
    },
    hidden: (sel) => {
      let el = find(sel);
      return !el || !shown(el) || "shown (" + px(el.getBoundingClientRect()) + ")";
    },
    // An edge of a against one of b: ["edge", a, "right", ">", b, "right"].
    edge: (a, ea, op, b, eb) => {
      let va = rect(a)[ea], vb = rect(b)[eb];
      let ok = op === ">" ? va > vb + 1 : op === "<" ? va < vb - 1 : op === "==" ? near(va, vb) : false;
      return ok || a + " " + ea + " " + Math.round(va) + ", " + b + " " + eb + " " + Math.round(vb);
    },
    // a's box within b's.
    within: (a, b) => {
      let ra = rect(a), rb = rect(b);
      return (ra.left >= rb.left - 1 && ra.right <= rb.right + 1 && ra.top >= rb.top - 1 && ra.bottom <= rb.bottom + 1)
        || a + " " + px(ra) + ", " + b + " " + px(rb);
    },
    // a's right edge at or before b's left: a is to the left of b.
    leftOf: (a, b) => {
      let ra = rect(a), rb = rect(b);
      return ra.right <= rb.left + 1 || a + " " + px(ra) + ", " + b + " " + px(rb);
    },
    above: (a, b) => {
      let ra = rect(a), rb = rect(b);
      return ra.bottom <= rb.top + 1 || a + " " + px(ra) + ", " + b + " " + px(rb);
    },
    width: (sel, op, n) => {
      let v = rect(sel).width;
      let ok = op === "==" ? near(v, n) : op === ">=" ? v >= n - 1 : op === "<=" ? v <= n + 1 : false;
      return ok || "width " + Math.round(v * 10) / 10;
    },
    // The same top and bottom.
    sameRow: (a, b) => {
      let ra = rect(a), rb = rect(b);
      return (near(ra.top, rb.top) && near(ra.bottom, rb.bottom)) || a + " " + px(ra) + ", " + b + " " + px(rb);
    },
    // At the window's edge, "start" (left) or "end" (right), `gap` px in.
    atEdge: (sel, side, gap = 0) => {
      let r = rect(sel);
      let dist = side === "start" ? r.left : w.innerWidth - r.right;
      return near(dist, gap) || px(r) + " in a window " + w.innerWidth + " wide";
    },
    // The same middle across.
    centered: (a, b) => {
      let ra = rect(a), rb = rect(b);
      return near(ra.left + ra.width / 2, rb.left + rb.width / 2) || a + " " + px(ra) + ", " + b + " " + px(rb);
    },
    attr: (sel, name, value) => {
      let el = find(sel);
      if (!el) return "missing";
      let has = el.hasAttribute(name);
      if (value === true) return has || "no [" + name + "]";
      if (value === false) return !has || "[" + name + "=" + el.getAttribute(name) + "]";
      return el.getAttribute(name) === value || "[" + name + "=" + el.getAttribute(name) + "]";
    },
    style: (sel, prop, value, pseudo) => {
      let el = find(sel);
      if (!el) return "missing";
      let v = w.getComputedStyle(el, pseudo || null).getPropertyValue(prop);
      return v === value || prop + ": " + v;
    },
  };

  for (let check of params.expect || []) {
    let [kind, ...args] = check;
    let result;
    try {
      result = CHECKS[kind] ? CHECKS[kind](...args) : "unknown check";
    } catch (e) {
      result = String(e.message || e);
    }
    if (result !== true) failures.push(JSON.stringify(check) + ": " + result);
  }
  return JSON.stringify({ failures });
})()
