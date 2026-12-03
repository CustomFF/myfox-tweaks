// "Reopen in Container" in a tab's context menu, after Firefox's "Open in
// New Container Tab": the same list of containers, but the tab is opened
// again in the chosen one in its own place (its group, pinned or not,
// selected or not) and the old one closed, where Firefox's keeps it, a
// duplicate. The page loads anew: its back and forward history stays with
// the old tab (another container can't take it).
(function (MyFox) {
  const { t } = MyFox;
  const ID = "myfox-context_reopenInContainerMove";

  // The principal the new tab loads its page with, as Firefox's own item
  // makes it (TabContextMenu.reopenInContainer): the page's, in the new
  // container; a lazy tab's from SessionStore.
  function principalFor(win, tab, userContextId) {
    let ssm = Services.scriptSecurityManager;
    let principal;
    if (tab.linkedPanel) {
      principal = tab.linkedBrowser.contentPrincipal;
    } else {
      try {
        let state = JSON.parse(win.SessionStore.getTabState(tab));
        principal = win.E10SUtils.deserializePrincipal(state.triggeringPrincipal_base64);
      } catch (e) {
        return null;
      }
    }
    if (!principal || principal.isNullPrincipal) return ssm.createNullPrincipal({ userContextId });
    if (principal.isContentPrincipal) return ssm.principalWithOA(principal, { userContextId });
    return principal;
  }

  function reopen(win, tabs, userContextId) {
    let gBrowser = win.gBrowser;
    for (let tab of tabs) {
      if (Number(tab.getAttribute("usercontextid") || 0) === userContextId) continue;
      let triggeringPrincipal = principalFor(win, tab, userContextId);
      if (!triggeringPrincipal) continue;
      // Opened from the old tab (its opener): a tab manager (Sidebery)
      // places it as one opened from that tab, by it, not as a new tab at
      // the end of the list.
      let newTab = gBrowser.addTab(tab.linkedBrowser.currentURI.spec, {
        userContextId,
        pinned: tab.pinned,
        tabIndex: tab.index + 1,
        openerBrowser: tab.linkedBrowser,
        triggeringPrincipal,
      });
      // In the old one's group, right after it.
      if (tab.group && newTab.group !== tab.group) gBrowser.moveTabToExistingGroup(newTab, tab.group);
      gBrowser.moveTabTo(newTab, { tabIndex: tab.index + 1 });
      if (tab.muted && !newTab.muted) newTab.toggleMuteAudio(tab.muteReason);
      if (gBrowser.selectedTab === tab) gBrowser.selectedTab = newTab;
      gBrowser.removeTab(tab, { animate: false });
    }
  }

  function initWindow(win) {
    const doc = win.document;
    const firefoxItem = doc.getElementById("context_reopenInContainer");
    const tabMenu = doc.getElementById("tabContextMenu");
    if (!firefoxItem || !tabMenu || doc.getElementById(ID)) return;

    let menu = doc.createXULElement("menu");
    menu.id = ID;
    menu.setAttribute("label", t("tabmenu.reopenInContainer"));
    let popup = doc.createXULElement("menupopup");
    menu.append(popup);
    firefoxItem.after(menu);

    // The containers as in Firefox's submenu, the tab's own left out.
    popup.addEventListener("popupshowing", e => {
      if (e.target !== popup) return;
      win.createUserContextMenu(e, {
        isContextMenu: true,
        excludeUserContextId: win.TabContextMenu.contextTab.getAttribute("usercontextid"),
      });
    });
    popup.addEventListener("command", e => {
      let id = e.target.getAttribute("data-usercontextid");
      if (id === null) return;
      reopen(win, win.TabContextMenu.contextTabs, parseInt(id));
    });
    // Shown and enabled when Firefox's is (containers on, not a private
    // window, the tab not hidden); Firefox sets its item on the same event.
    tabMenu.addEventListener("popupshowing", e => {
      if (e.target !== tabMenu) return;
      menu.hidden = !Services.prefs.getBoolPref("privacy.userContext.enabled", false)
        || win.PrivateBrowsingUtils.isWindowPrivate(win);
      menu.disabled = !!win.TabContextMenu.contextTab?.hidden;
    });
  }
  MyFox.windowInits.push(initWindow);
})(globalThis.MyFox);
