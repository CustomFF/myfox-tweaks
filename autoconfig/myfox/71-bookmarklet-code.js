// The bookmarklets' code in the bookmarks (ddblm): a bookmarklet the user
// dragged from the gallery gets ddblm's newer code when there is one, unless
// it was edited by hand. MyFox (or the button in about:myfox) puts ddblm's
// list of them, chrome/blm_bookmarklets.json, beside its style; the rules
// are ddblm's SPEC.md, section 7. Applied at startup when the list is newer
// than the one last applied (no network: an update from the terminal with
// Firefox closed), and when about:myfox has just put in a new one.
(function (MyFox) {
  const { Cc, Ci, prefs, os, wm, whenPlacesReady } = MyFox;
  // IOUtils, TextEncoder and PlacesUtils are a window's (the modules'
  // sandbox has none of them).
  const win = () => wm.getMostRecentWindow("navigator:browser");
  const APPLIED = "myfox.bookmarklets.applied";
  const MARKER = /\/\*ddblm:([a-z0-9-]+):([0-9a-f]{16})(?::(\d+))?\*\/$/;
  const TOKEN = /^[A-Za-z0-9._~-]+$/;

  // The first 16 hex digits of the SHA-256 of the string's bytes (ASCII).
  function hash(s) {
    let ch = Cc["@mozilla.org/security/hash;1"].createInstance(Ci.nsICryptoHash);
    ch.init(Ci.nsICryptoHash.SHA256);
    let bytes = new (win().TextEncoder)().encode(s);
    ch.update(bytes, bytes.length);
    let bin = ch.finish(false);
    let hex = "";
    for (let i = 0; i < 8; i++) hex += bin.charCodeAt(i).toString(16).padStart(2, "0");
    return hex;
  }

  // The token at `at` (up to the next quote) and the URL with the
  // placeholder there instead; null when what's there is no token.
  function takeToken(url, at, placeholder) {
    let token = /^[^'"`]*/.exec(url.slice(at))[0];
    if (!TOKEN.test(token)) return null;
    return { token, url: url.slice(0, at) + placeholder + url.slice(at + token.length) };
  }

  // The bookmark's token ("" for a bookmarklet without one) if its code is
  // ddblm's, unmodified, of any version; null if it isn't.
  function proven(url, b) {
    let m = MARKER.exec(url);
    if (m) {
      let body = url.slice(0, m.index), token = "";
      if (m[3] !== undefined) {
        if (!b.token) return null;
        let t = takeToken(body, Number(m[3]), b.token);
        if (!t) return null;
        ({ token, url: body } = t);
      }
      return hash(body) === m[2] ? token : null;
    }
    for (let p of b.previous_hashes || []) {
      let whole = url, token = "";
      if (p.token_at !== undefined) {
        if (!b.token) continue;
        let t = takeToken(url, p.token_at, b.token);
        if (!t) continue;
        ({ token, url: whole } = t);
      }
      if (hash(whole) === p.hash) return token;
    }
    return null;
  }

  async function readList() {
    let file = MyFox.profileDir.clone();
    file.append("chrome");
    file.append("blm_bookmarklets.json");
    try {
      return JSON.parse(await win().IOUtils.readUTF8(file.path));
    } catch(e) {
      return null;
    }
  }

  // Every bookmark with a javascript: URL brought to the list's code: by the
  // id in its marker, or (made before there were markers) by its title.
  async function apply(list) {
    let { PlacesUtils } = win();
    let byId = new Map(list.bookmarklets.map(b => [b.id, b]));
    let byLabel = new Map();
    for (let b of list.bookmarklets) {
      for (let label of [b.label, ...(b.previous_labels || [])]) byLabel.set(label, b);
    }
    let db = await PlacesUtils.promiseDBConnection();
    let rows = await db.executeCached(
      `SELECT b.guid, b.title, h.url FROM moz_bookmarks b JOIN moz_places h ON h.id = b.fk
       WHERE b.type = 1 AND h.url LIKE :scheme`, { scheme: "javascript:%" });
    for (let row of rows) {
      let guid = row.getResultByName("guid"), title = row.getResultByName("title") || "";
      let url = row.getResultByName("url");
      let m = MARKER.exec(url);
      let b = m ? byId.get(m[1]) : byLabel.get(title);
      if (!b) continue;
      let token = proven(url, b);
      if (token === null) continue;
      // A bookmark with the placeholder itself (no token given) keeps it.
      let change = { guid };
      let newUrl = b.token && token ? b.url.replace(b.token, token) : b.url;
      if (newUrl !== url) change.url = newUrl;
      if (title !== b.label && (b.previous_labels || []).includes(title)) change.title = b.label;
      if (change.url || change.title) {
        try { await PlacesUtils.bookmarks.update(change); } catch(e) {}
      }
    }
    prefs.setStringPref(APPLIED, list.version);
  }

  async function applyNewer() {
    let list = await readList();
    if (list?.version && list.version > prefs.getStringPref(APPLIED, "")) await apply(list);
  }

  // whenPlacesReady may call twice (either of its two events).
  let started = false;
  whenPlacesReady(() => {
    if (started) return;
    started = true;
    applyNewer().catch(() => {});
  });
  // about:myfox has just put in a new list.
  os.addObserver({ observe() { applyNewer().catch(() => {}); } }, "myfox-bookmarklets-list", false);
})(globalThis.MyFox);
