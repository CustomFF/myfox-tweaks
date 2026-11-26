// Vertical tabs apart from the sidebar (experimental, off by default,
// MyFox.tabsApart() in 50-layout.js): the tab strip in a column of its own
// on the window's side away from the sidebar, the sidebar's launcher (its
// tool buttons) with the panel as without vertical tabs. Firefox keeps the
// tab strip (#vertical-tabs) in the launcher; here it is moved out into
// #myfox-tabs-column, which has its own width (a splitter, kept in
// myfox.sidebar.tabsWidth), and back when the setting is off.
//
// The root's [myfox-tabs-end] says which side the tabs are on, for the tabs'
// styles (with them in the launcher, the sidebar's side).
//
// Firefox has one "expanded" state for the launcher and the tabs in it. Here
// the launcher stays collapsed, a strip of icons or the row above the panel
// as without vertical tabs, and the tabs are expanded or collapsed on their
// own (myfox.sidebar.tabsExpanded), by the sidebar's toolbar button.
(function (MyFox) {
  const { prefs } = MyFox;
  const WIDTH_PREF = "myfox.sidebar.tabsWidth";
  const EXPANDED_PREF = "myfox.sidebar.tabsExpanded";
  const PREFS = [MyFox.TABS_APART_PREF, "sidebar.verticalTabs", "sidebar.visibility", "sidebar.position_start", EXPANDED_PREF];

  function initWindow(win) {
    const doc = win.document;
    let tabs = win.gBrowser?.tabContainer;
    let expandedObserver = null;
    let wasApart = false;

    // The sidebar's toolbar button, where it expands and collapses the
    // launcher ("always show" the sidebar): the tabs instead.
    let controller = win.SidebarController;
    if (controller?.handleToolbarButtonClick) {
      let original = controller.handleToolbarButtonClick;
      controller.handleToolbarButtonClick = function (...args) {
        if (MyFox.tabsApart() && this._state?.toolbarButtonTogglesExpanded) {
          prefs.setBoolPref(EXPANDED_PREF, !prefs.getBoolPref(EXPANDED_PREF, true));
          return undefined;
        }
        return original.apply(this, args);
      };
    }

    function update() {
      try {
        let browser = doc.getElementById("browser");
        let strip = doc.getElementById("vertical-tabs");
        let launcher = doc.querySelector("sidebar-main");
        if (!browser || !strip || !launcher) return;
        let apart = MyFox.tabsApart();
        let sidebarEnd = !prefs.getBoolPref("sidebar.position_start", true);
        let root = doc.documentElement;
        root.toggleAttribute("myfox-tabs-apart", apart);
        root.toggleAttribute("myfox-tabs-end", apart ? !sidebarEnd : sidebarEnd);

        let column = doc.getElementById("myfox-tabs-column");
        let splitter = doc.getElementById("myfox-tabs-splitter");
        if (!apart) {
          if (strip.parentNode !== launcher) launcher.appendChild(strip);
          column?.remove();
          splitter?.remove();
          expandedObserver?.disconnect();
          expandedObserver = null;
          // Back in the launcher, the tabs as they were here.
          if (wasApart && controller?._state) {
            controller._state.launcherExpanded = prefs.getBoolPref(EXPANDED_PREF, true);
          }
          wasApart = false;
          return;
        }
        wasApart = true;
        if (!column) {
          column = doc.createXULElement("vbox");
          column.id = "myfox-tabs-column";
          // The launcher's menu on its empty space: vertical tabs off, the
          // sidebar to the other side...
          column.setAttribute("context", "sidebar-context-menu");
          column.style.width = prefs.getIntPref(WIDTH_PREF, 240) + "px";
          splitter = doc.createXULElement("splitter");
          splitter.id = "myfox-tabs-splitter";
          splitter.className = "chromeclass-extrachrome sidebar-splitter";
          splitter.addEventListener("mouseup", () => {
            let width = Math.round(column.getBoundingClientRect().width);
            if (column.hasAttribute("expanded") && width > 0) prefs.setIntPref(WIDTH_PREF, width);
          });
          browser.insertBefore(splitter, browser.firstChild);
          browser.insertBefore(column, splitter);
        }
        // The splitter is between the column and the page whichever side
        // the column is on (41-tabs-apart.css orders them); it resizes the
        // column.
        let tabsEnd = root.hasAttribute("myfox-tabs-end");
        splitter.setAttribute("resizebefore", tabsEnd ? "none" : "sibling");
        splitter.setAttribute("resizeafter", tabsEnd ? "sibling" : "none");
        if (strip.parentNode !== column) column.appendChild(strip);

        // The launcher collapsed, the tabs expanded or not on their own;
        // whatever Firefox sets (restoring the window, its own toggles) is
        // put back. Collapsed tabs make the column as narrow as they are.
        tabs ??= win.gBrowser?.tabContainer;
        let sync = () => {
          if (!MyFox.tabsApart()) return;
          if (controller?._state?.launcherExpanded) controller._state.launcherExpanded = false;
          let expanded = prefs.getBoolPref(EXPANDED_PREF, true);
          if (tabs && tabs.hasAttribute("expanded") !== expanded) tabs.toggleAttribute("expanded", expanded);
          column.toggleAttribute("expanded", expanded);
          splitter.hidden = !expanded;
        };
        sync();
        if (!expandedObserver && tabs) {
          expandedObserver = new win.MutationObserver(sync);
          expandedObserver.observe(tabs, { attributes: true, attributeFilter: ["expanded"] });
          expandedObserver.observe(launcher, { attributes: true, attributeFilter: ["expanded"] });
        }
      } catch (e) {
        console.error(e);
      }
    }

    let observer = { observe: () => update() };
    for (let p of PREFS) prefs.addObserver(p, observer);
    win.addEventListener("unload", () => {
      for (let p of PREFS) prefs.removeObserver(p, observer);
      expandedObserver?.disconnect();
    }, { once: true });
    update();
    // The launcher may come later than the window's first paint.
    if (!doc.querySelector("sidebar-main")) win.setTimeout(update, 1000);
  }

  MyFox.windowInits.push(initWindow);
})(globalThis.MyFox);
