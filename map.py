"""The map: the window's states the tweaks change, and what has to be true
in each. run.py puts a fresh profile through every scenario here, in order.

A scenario is a name and steps. A step sets prefs (`prefs`), runs code in
the browser window (`js`, with `w` the window and `d` its document), locks
:hover on elements (`hover`) and checks (`expect`). Steps build on each
other (a :hover lock too); before each scenario the window is put back: every
pref the map sets as the profile had it, one tab, the sidebar closed.

Checks are about what the user sees, not the CSS's values: where things are
and in what order, what is inside what, what is shown. A selector `a >>> b`
is b in a's shadow DOM. The checks (map.js has them):

    ["exists", sel] ["absent", sel]      in the window or not
    ["inside", sel, outer]               sel is in outer
    ["visible", sel] ["hidden", sel]     shown or not (a size, not
                                         invisible, not transparent)
    ["within", a, b]                     a's box inside b's
    ["edge", a, "right", ">" | "<" | "==", b, "right"]  any edges of two boxes
    ["leftOf", a, b] ["above", a, b]     a ends where b starts or before
    ["sameRow", a, b]                    the same top and bottom
    ["width", sel, "==" | ">=" | "<=", px]
    ["atEdge", sel, "start" | "end", gap]  at the window's edge, gap px in
    ["centered", a, b]                   the same middle across
    ["attr", sel, name, value]           value: a string, True (there), False
    ["style", sel, property, value, pseudo]  a computed value, sparingly

A scenario with a `system` ("linux", "windows") runs on that one only.

After each scenario run.py also notes which of our CSS rules applied:
together the scenarios have to keep every rule they reached before
(covered.json), so a rule that stops applying fails the run, and a new rule
no scenario reaches is listed for a new scenario or step.
"""

PAGE = "#tabbrowser-tabbox"
LAUNCHER = "sidebar-main"
TABS = "#tabbrowser-tabs"
SELECTED = TABS + " .tabbrowser-tab[selected]"
OTHER = TABS + " .tabbrowser-tab:not([selected], [pinned])"
COLUMN = "#myfox-tabs-column"
SPLITTER = "#myfox-tabs-splitter"

MORE_TABS = "for (let i = 0; i < 3; i++) w.gBrowser.addTrustedTab('about:blank');"
EXPAND_LAUNCHER = "w.SidebarController._state.launcherExpanded = true;"
COLLAPSE_LAUNCHER = "w.SidebarController._state.launcherExpanded = false;"
HISTORY = "await w.SidebarController.show('viewHistorySidebar');"
SIDEBAR_BUTTON = "d.getElementById('sidebar-button').doCommand();"
FIRST_TOOL = LAUNCHER + " >>> moz-button"

VERTICAL = {"sidebar.revamp": True, "sidebar.verticalTabs": True, "sidebar.visibility": "always-show"}
APART = dict(VERTICAL, **{"myfox.sidebar.tabsApart": True})

# A tab's close button: shown only under the pointer, within the tab; in an
# expanded vertical tab at the row's end, after the icon, on either side of
# the window (70-vertical-tabs-close.css).
def close_button(tab):
    return [
        ["hidden", SELECTED + " .tab-close-button"],
        ["visible", tab + " .tab-close-button"],
        ["within", tab + " .tab-close-button", tab],
    ]


# Where the button is shows before it does (it fades in, in place).
TAB_ROW = [["leftOf", SELECTED + " .tab-icon-stack", SELECTED + " .tab-close-button"]]

PINNED_SELECTED = TABS + " .tabbrowser-tab[pinned][selected]"
PINNED_OTHER = TABS + " .tabbrowser-tab[pinned]:not([selected])"
SPLIT = "tab-split-view-wrapper"
MENU = "#toolbar-context-menu"
MENU_BOX = MENU + " >>> [part~='content']"
OPEN_MENU = "d.querySelector('%s').openPopup(d.getElementById('nav-bar'), 'after_start');" % MENU
GROUP = "tab-group"
VINTAGE = {"myfox.tabs.vintage": True}
# A tab's silhouette in the vintage tabs reaches half a hem past its box on
# both sides, over its neighbors' edges (52-vintage-tabs.css); the tabs
# themselves keep the layout Firefox gives them.
def silhouette(tab):
    return [
        ["edge", tab + " > .tab-stack > .tab-background", "left", "<", tab, "left"],
        ["edge", tab + " > .tab-stack > .tab-background", "right", ">", tab, "right"],
    ]

SCENARIOS = [
    {
        "name": "horizontal tabs, sidebar closed",
        "steps": [{
            "js": MORE_TABS,
            "expect": [
                ["attr", TABS, "orient", "horizontal"],
                ["absent", COLUMN],
                ["hidden", "#sidebar-box"],
                ["hidden", LAUNCHER],
                ["sameRow", SELECTED, OTHER],
            ],
        }, {
            "hover": [OTHER],
            "expect": close_button(OTHER),
        }],
    },
    {
        "name": "horizontal tabs, the launcher's row above the open sidebar",
        "steps": [{
            "prefs": {"sidebar.revamp": True, "sidebar.verticalTabs": False, "sidebar.launcherAboveSidebar": True},
            "js": HISTORY,
            "expect": [
                ["attr", LAUNCHER, "custom-launcher", "true"],
                ["inside", LAUNCHER, "#sidebar-box"],
                ["above", LAUNCHER, "#sidebar"],
                ["leftOf", "#sidebar-box", PAGE],
            ],
        }],
    },
    {
        "name": "vertical tabs on the left: expanded, collapsed, a tab under the pointer",
        "steps": [
            {
                "prefs": dict(VERTICAL, **{"sidebar.position_start": True}),
                "js": MORE_TABS + EXPAND_LAUNCHER,
                "expect": [
                    ["attr", TABS, "orient", "vertical"],
                    ["inside", TABS, LAUNCHER],
                    ["atEdge", LAUNCHER, "start", 0],
                    ["leftOf", LAUNCHER, PAGE],
                    ["width", LAUNCHER, ">=", 150],
                ] + TAB_ROW,
            },
            {
                "js": COLLAPSE_LAUNCHER,
                "expect": [
                    ["attr", TABS, "expanded", False],
                    ["width", LAUNCHER, "<=", 70],
                    ["leftOf", LAUNCHER, PAGE],
                ],
            },
            {
                "hover": [OTHER],
                "expect": close_button(OTHER),
            },
        ],
    },
    {
        "name": "vertical tabs on the right: expanded and collapsed, a tab under the pointer",
        "steps": [
            {
                "prefs": dict(VERTICAL, **{"sidebar.position_start": False}),
                "js": MORE_TABS + EXPAND_LAUNCHER,
                "expect": [
                    ["atEdge", LAUNCHER, "end", 0],
                    ["leftOf", PAGE, LAUNCHER],
                ] + TAB_ROW,
            },
            {
                "hover": [OTHER],
                "expect": close_button(OTHER) + [
                    ["leftOf", OTHER + " .tab-icon-stack", OTHER + " .tab-close-button"],
                ],
            },
            {
                # Collapsed, the button over the icon's corner on the
                # window's side.
                "js": COLLAPSE_LAUNCHER,
                "expect": close_button(OTHER) + [
                    ["atEdge", LAUNCHER, "end", 0],
                    ["edge", OTHER + " .tab-close-button", "right", ">", OTHER + " .tab-icon-stack", "right"],
                    ["edge", OTHER + " .tab-close-button", "left", ">", OTHER + " .tab-icon-stack", "left"],
                ],
            },
        ],
    },
    {
        "name": "tabs apart: sidebar left, tabs right; the sidebar open; icons; collapsed; off again",
        "steps": [
            {
                "prefs": dict(APART, **{"sidebar.position_start": True, "myfox.sidebar.tabsExpanded": True}),
                "js": MORE_TABS,
                "expect": [
                    ["attr", ":root", "myfox-tabs-apart", True],
                    ["attr", ":root", "myfox-tabs-end", True],
                    ["inside", "#vertical-tabs", COLUMN],
                    ["atEdge", COLUMN, "end", 0],
                    ["leftOf", PAGE, SPLITTER],
                    ["leftOf", SPLITTER, COLUMN],
                    ["width", COLUMN, "==", 240],
                    ["attr", TABS, "expanded", True],
                ] + TAB_ROW,
            },
            {
                # The sidebar on its own side, across the page from the tabs,
                # its buttons in a row above it.
                "js": HISTORY,
                "expect": [
                    ["leftOf", "#sidebar-box", PAGE],
                    ["leftOf", PAGE, COLUMN],
                    ["inside", LAUNCHER, "#sidebar-box"],
                    ["above", LAUNCHER, "#sidebar"],
                    ["absent", LAUNCHER + " #vertical-tabs"],
                ],
            },
            {
                # Its buttons a column of icons at the window's edge, 5px in,
                # as without vertical tabs.
                "prefs": {"sidebar.launcherAboveSidebar": False},
                "expect": [
                    ["attr", LAUNCHER, "myfox-plain-launcher", True],
                    ["atEdge", LAUNCHER, "start", 5],
                    ["leftOf", LAUNCHER, "#sidebar-box"],
                    ["leftOf", "#sidebar-box", PAGE],
                    ["centered", FIRST_TOOL, LAUNCHER],
                    ["attr", LAUNCHER, "expanded", False],
                ],
            },
            {
                "prefs": {"myfox.sidebar.tabsExpanded": False},
                "expect": [
                    ["attr", TABS, "expanded", False],
                    ["hidden", SPLITTER],
                    ["width", COLUMN, "==", 35],
                    ["atEdge", COLUMN, "end", 0],
                ],
            },
            {
                "prefs": {"myfox.sidebar.tabsApart": False},
                "expect": [
                    ["absent", COLUMN],
                    ["absent", SPLITTER],
                    ["attr", ":root", "myfox-tabs-apart", False],
                    ["inside", "#vertical-tabs", LAUNCHER],
                    ["atEdge", LAUNCHER, "start", 0],
                    ["leftOf", LAUNCHER, PAGE],
                ],
            },
        ],
    },
    {
        "name": "tabs apart: sidebar right, tabs left, the sidebar open; icons; the toolbar button",
        "steps": [{
            "prefs": dict(APART, **{"sidebar.position_start": False, "myfox.sidebar.tabsExpanded": True}),
            "js": MORE_TABS + HISTORY,
            "expect": [
                ["attr", ":root", "myfox-tabs-end", False],
                ["atEdge", COLUMN, "start", 0],
                ["leftOf", COLUMN, SPLITTER],
                ["leftOf", SPLITTER, PAGE],
                ["leftOf", PAGE, "#sidebar-box"],
                ["absent", LAUNCHER + " #vertical-tabs"],
            ] + TAB_ROW,
        }, {
            "prefs": {"sidebar.launcherAboveSidebar": False},
            "expect": [
                ["atEdge", LAUNCHER, "end", 5],
                ["leftOf", "#sidebar-box", LAUNCHER],
                ["leftOf", PAGE, "#sidebar-box"],
                ["centered", FIRST_TOOL, LAUNCHER],
            ],
        }, {
            # The sidebar's toolbar button collapses the tabs, not the
            # sidebar's buttons; and expands them again.
            "js": SIDEBAR_BUTTON,
            "expect": [
                ["attr", TABS, "expanded", False],
                ["width", COLUMN, "==", 35],
                ["attr", LAUNCHER, "expanded", False],
                ["atEdge", LAUNCHER, "end", 5],
                ["leftOf", COLUMN, PAGE],
            ],
        }, {
            "js": SIDEBAR_BUTTON,
            "expect": [
                ["attr", TABS, "expanded", True],
                ["width", COLUMN, "==", 240],
                ["attr", LAUNCHER, "expanded", False],
            ],
        }],
    },
    {
        "name": "split view: two pages side by side, horizontal and vertical tabs",
        "steps": [
            {
                "js": (
                    "let t1 = w.gBrowser.addTrustedTab('about:blank');"
                    "let t2 = w.gBrowser.addTrustedTab('about:blank');"
                    "w.gBrowser.addTabSplitView([t1, t2]);"
                    "w.gBrowser.selectedTab = t2;"
                ),
                "expect": [
                    ["attr", "#tabbrowser-tabpanels", "splitview", True],
                    ["attr", SPLIT, "hasactivetab", True],
                    ["leftOf", '.split-view-panel[column="0"]', ".split-view-splitter"],
                    ["leftOf", ".split-view-splitter", '.split-view-panel[column="1"]'],
                    ["sameRow", SPLIT + " > .tabbrowser-tab:first-child", SPLIT + " > .tabbrowser-tab:last-child"],
                    ["leftOf", SPLIT + " > .tabbrowser-tab:first-child", SPLIT + " > .tabbrowser-tab:last-child"],
                ],
            },
            {
                "prefs": dict(VERTICAL, **{"sidebar.position_start": True}),
                "js": EXPAND_LAUNCHER,
                "expect": [
                    ["above", SPLIT + " > .tabbrowser-tab:first-child", SPLIT + " > .tabbrowser-tab:last-child"],
                ],
            },
        ],
    },
    {
        "name": "tab groups: open and collapsed, horizontal and vertical tabs",
        "steps": [
            {
                "js": (
                    "let t1 = w.gBrowser.addTrustedTab('about:blank');"
                    "let t2 = w.gBrowser.addTrustedTab('about:blank');"
                    "w.gBrowser.addTabGroup([t1, t2], { label: 'Work' });"
                    "w.gBrowser.selectedTab = w.gBrowser.tabs[0];"
                ),
                "expect": [
                    ["visible", GROUP + " .tab-group-label"],
                    ["leftOf", GROUP + " .tab-group-label-container", GROUP + " > .tabbrowser-tab"],
                    ["sameRow", GROUP + " .tab-group-label-container", GROUP + " > .tabbrowser-tab"],
                ],
            },
            {
                "js": "d.querySelector('tab-group').collapsed = true;",
                "expect": [
                    ["attr", GROUP, "collapsed", True],
                    ["hidden", GROUP + " > .tabbrowser-tab"],
                ],
            },
            {
                "prefs": dict(VERTICAL, **{"sidebar.position_start": True}),
                "js": "d.querySelector('tab-group').collapsed = false;" + EXPAND_LAUNCHER,
                "expect": [
                    ["above", GROUP + " .tab-group-label-container", GROUP + " > .tabbrowser-tab"],
                    ["edge", GROUP + " > .tabbrowser-tab", "left", ">", GROUP + " .tab-group-label", "left"],
                ],
            },
        ],
    },
    {
        "name": "vintage tabs: the silhouette, containers, a tab under the pointer, groups, split view; not with vertical tabs",
        "steps": [
            {
                "prefs": VINTAGE,
                "js": (
                    "w.gBrowser.addTrustedTab('about:blank', { userContextId: 1 });"
                    "let t = w.gBrowser.addTrustedTab('about:blank', { userContextId: 2 });"
                    "w.gBrowser.addTrustedTab('about:blank');"
                    "w.gBrowser.selectedTab = t;"
                ),
                "hover": [TABS + " .tabbrowser-tab[usercontextid]:not([selected])"],
                "expect": [
                    ["attr", TABS, "orient", "horizontal"],
                    ["sameRow", SELECTED, OTHER],
                ] + silhouette(SELECTED) + silhouette(TABS + " .tabbrowser-tab[usercontextid]:not([selected])"),
            },
            {
                # a group with the selected tab in it: one big tab, its label
                # the silhouette's start
                "js": (
                    "let t1 = w.gBrowser.addTrustedTab('about:blank');"
                    "let t2 = w.gBrowser.addTrustedTab('about:blank', { userContextId: 1 });"
                    "let t3 = w.gBrowser.addTrustedTab('about:blank');"
                    "w.gBrowser.addTabGroup([t1, t2, t3], { label: 'Work' });"
                    "w.gBrowser.selectedTab = t2;"
                ),
                "expect": [
                    ["visible", GROUP + " .tab-group-label"],
                    ["leftOf", GROUP + " .tab-group-label-container", GROUP + " > .tabbrowser-tab"],
                    ["sameRow", GROUP + " .tab-group-label-container", GROUP + " > .tabbrowser-tab"],
                ] + silhouette(GROUP + " > .tabbrowser-tab[selected]"),
            },
            {
                # no tab of it selected: the label a flag on the line under its tabs
                "js": "w.gBrowser.selectedTab = w.gBrowser.tabs[0];",
                "expect": [
                    ["visible", GROUP + " .tab-group-label"],
                    ["leftOf", GROUP + " .tab-group-label-container", GROUP + " > .tabbrowser-tab"],
                ],
            },
            {
                "js": "d.querySelector('tab-group').collapsed = true;",
                "expect": [
                    ["attr", GROUP, "collapsed", True],
                    ["hidden", GROUP + " > .tabbrowser-tab"],
                    ["visible", GROUP + " .tab-group-label"],
                ],
            },
            {
                # collapsed with its selected tab shown
                "js": "let g = d.querySelector('tab-group'); w.gBrowser.selectedTab = g.tabs[1];",
                "expect": [
                    ["attr", GROUP, "hasactivetab", True],
                    ["leftOf", GROUP + " .tab-group-label-container", GROUP + " > .tabbrowser-tab[selected]"],
                ] + silhouette(GROUP + " > .tabbrowser-tab[selected]"),
            },
            {
                # a split view's pair: one silhouette drawn by its halves
                "js": (
                    "d.querySelector('tab-group').collapsed = false;"
                    "let t1 = w.gBrowser.addTrustedTab('about:blank', { userContextId: 1 });"
                    "let t2 = w.gBrowser.addTrustedTab('about:blank', { userContextId: 2 });"
                    "w.gBrowser.addTabSplitView([t1, t2]);"
                    "w.gBrowser.selectedTab = t2;"
                ),
                "expect": [
                    ["attr", SPLIT, "hasactivetab", True],
                    ["sameRow", SPLIT + " > .tabbrowser-tab:first-child", SPLIT + " > .tabbrowser-tab:last-child"],
                    ["leftOf", SPLIT + " > .tabbrowser-tab:first-child", SPLIT + " > .tabbrowser-tab:last-child"],
                    ["edge", SPLIT + " > .tabbrowser-tab:first-child > .tab-stack > .tab-background", "left", "<", SPLIT, "left"],
                    ["edge", SPLIT + " > .tabbrowser-tab:last-child > .tab-stack > .tab-background", "right", ">", SPLIT, "right"],
                ],
            },
            {
                # the setting is for horizontal tabs: vertical ones as without it
                "prefs": dict(VERTICAL, **{"sidebar.position_start": True}),
                "js": EXPAND_LAUNCHER + "w.gBrowser.selectedTab = w.gBrowser.tabs[0];",
                "expect": [
                    ["attr", TABS, "orient", "vertical"],
                    ["within", SELECTED + " > .tab-stack > .tab-background", LAUNCHER],
                ],
            },
        ],
    },
    {
        "name": "pinned tabs: the unpin button; horizontal, vertical expanded and collapsed",
        "steps": [
            {
                "js": (
                    "let t1 = w.gBrowser.addTrustedTab('about:blank');"
                    "let t2 = w.gBrowser.addTrustedTab('about:blank');"
                    "w.gBrowser.pinTab(t1);"
                    "w.gBrowser.pinTab(t2);"
                    "w.gBrowser.selectedTab = t2;"
                ),
                "hover": [PINNED_OTHER],
                "expect": [
                    ["inside", PINNED_OTHER + " .myfox-unpin-button", PINNED_OTHER + " .tab-icon-stack"],
                    ["visible", PINNED_OTHER + " .myfox-unpin-button"],
                    ["hidden", PINNED_SELECTED + " .myfox-unpin-button"],
                    ["hidden", PINNED_OTHER + " .tab-close-button"],
                ],
            },
            {
                "prefs": dict(VERTICAL, **{"sidebar.position_start": True}),
                "js": EXPAND_LAUNCHER,
                "expect": [
                    ["inside", PINNED_SELECTED, "#pinned-tabs-container"],
                    ["sameRow", PINNED_OTHER, PINNED_SELECTED],
                    ["leftOf", PINNED_OTHER, PINNED_SELECTED],
                    ["visible", PINNED_SELECTED + " .tab-label-container"],
                    ["hidden", PINNED_OTHER + " .tab-label-container"],
                    ["above", "#pinned-tabs-container", "#tabbrowser-arrowscrollbox"],
                ],
            },
            {
                "js": COLLAPSE_LAUNCHER,
                "expect": [
                    ["above", PINNED_OTHER, PINNED_SELECTED],
                ],
            },
        ],
    },
    {
        "name": "the launcher's row too narrow: its overflow button and menu",
        "steps": [
            {
                "prefs": {"sidebar.revamp": True, "sidebar.verticalTabs": False, "sidebar.launcherAboveSidebar": True},
                "js": HISTORY + "d.getElementById('sidebar-box').style.width = '110px';",
                "expect": [
                    ["attr", LAUNCHER, "myfox-overflow", True],
                    ["visible", LAUNCHER + " >>> .overflow-button"],
                    ["exists", LAUNCHER + " >>> moz-button[myfox-overflowed]"],
                ],
            },
            {
                "js": "d.querySelector('sidebar-main').shadowRoot.querySelector('.more-tools-button').click();",
                "expect": [
                    ["exists", "#myfox-launcher-overflow-menu > menuitem"],
                ],
            },
            {
                "js": (
                    "d.getElementById('myfox-launcher-overflow-menu')?.hidePopup();"
                    "d.getElementById('sidebar-box').style.width = '';"
                ),
                "expect": [
                    ["attr", LAUNCHER, "myfox-overflow", False],
                    ["hidden", LAUNCHER + " >>> .overflow-button"],
                ],
            },
        ],
    },
    {
        "name": "the extensions panel: the add-ons sidebar button by Manage extensions",
        "steps": [
            {
                "js": "w.gUnifiedExtensions.togglePanel();",
                "expect": [
                    ["visible", "#unified-extensions-view"],
                    ["inside", "#unified-extensions-manage-extensions", "#myfox-unified-extensions-manage-row"],
                    ["visible", "#myfox-unified-extensions-sidebar"],
                    ["within", "#myfox-unified-extensions-sidebar", "#myfox-unified-extensions-manage-row"],
                    ["leftOf", "#unified-extensions-manage-extensions", "#myfox-unified-extensions-sidebar"],
                ],
            },
            {
                "js": "d.getElementById('myfox-unified-extensions-sidebar').doCommand();",
                "expect": [
                    ["hidden", "#unified-extensions-view"],
                    ["visible", "#sidebar-box"],
                    ["attr", "#sidebar-box", "sidebarcommand", "viewAddonsSidebar"],
                ],
            },
        ],
    },
    # A menu (82-menu-rows.css): with room round it for the shadow, but on
    # Windows 11 filling the window the system draws, edge to edge.
    {
        "name": "a menu: room for its shadow",
        "system": "linux",
        "steps": [{
            "js": OPEN_MENU,
            "expect": [
                ["visible", MENU_BOX],
                ["edge", MENU_BOX, "top", ">", MENU, "top"],
                ["edge", MENU_BOX, "left", ">", MENU, "left"],
            ],
        }],
    },
    {
        "name": "a menu: the whole of the system's window",
        "system": "windows",
        "steps": [{
            "js": OPEN_MENU,
            "expect": [
                ["visible", MENU_BOX],
                ["sameRow", MENU_BOX, MENU],
                ["edge", MENU_BOX, "left", "==", MENU, "left"],
                ["edge", MENU_BOX, "right", "==", MENU, "right"],
                ["style", MENU_BOX, "border-top-left-radius", "0px"],
            ],
        }],
    },
]
