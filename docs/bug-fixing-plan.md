# Bug Fixing Plan

**Status**: Proposed, none applied. **Scope**: Defects found by auditing the code in `pearls/` against the design documents in `doc/`. **Baseline**: `manifest.json` version `1.0.9.4`, working tree with the uncommitted UI upgrade applied.

This document is the remediation backlog. It is deliberately separate from [UI & UX Upgrade Plan](ui-ux-upgrade-plan.md) and [Word Finding & Highlighting Engine Upgrade](highlighting-engine-upgrade.md), which describe *new* work; everything here is something that is already built and wrong.

> **Verification caveat**: `node` and `npm` are not installed on the current development machine, so the Jest suite could not be executed while this plan was written. Every fix below must be validated with `npm test` before it is committed. Line numbers refer to the working tree as audited and will drift as fixes land — always re-locate by symbol name.

---

## 1. Priority Summary

| ID | Priority | Defect | Files |
| --- | --- | --- | --- |
| BUG-01 | **P0** | First *Next* click skips match #1 | `pearlscript.js` |
| BUG-02 | P1 | `wordIndices` survives re-highlighting | `pearlscript.js` |
| BUG-03 | **P0** | `?` button throws `ReferenceError` (`hideUnhide` undefined) | `popup.js` |
| BUG-04 | **P0** | Drag-and-drop zone is inert but advertised | `popup.html`, `popup.js` |
| BUG-05 | P1 | Restore accepts unvalidated JSON, throws on malformed files | `pearlstorage.js`, `popup.js` |
| BUG-06 | **P0** | Invalid match pattern `file://*` in the manifest | `manifest.json` |
| BUG-07 | P1 | Shared mutable `url` global races across tabs | `pearlstorage.js`, `pearlupdate.js` |
| BUG-08 | P2 | Page-scope keys include query string and fragment | `pearlstorage.js` |
| BUG-09 | P3 | Vestigial dead logic in navigation helpers | `pearlscript.js` |
| BUG-10 | P1 | E2E test loads the extension from the repo root | `__tests__/e2e.test.js` |
| BUG-11 | **P0** | Shipped release ZIP is missing `popup.css` | build artifacts |
| BUG-12 | P1 | Test-build ZIP nests everything under `pearls/` | build artifacts |
| BUG-13 | P2 | `tag_colors` storage helpers are dead code | `pearlstorage.js` |
| BUG-14 | P2 | No recovery when the content script is absent | `popup.js`, `pearlupdate.js` |
| BUG-15 | P3 | Implicit globals throughout | all scripts |
| BUG-16 | P3 | `movePage` uses `document` inside the service worker | `pearlupdate.js` |

**Suggested execution order**: P0 batch → P1 batch → decide P2 → P3 hygiene sweep. BUG-07 and BUG-08 touch the same function and should be done together.

---

## 2. Detailed Defects

### BUG-01 — First *Next* click skips the first match  (P0)

**Symptom**: After keywords are highlighted, the first click on **Next** jumps to the *second* match on the page. The first match can only be reached by then clicking **Previous**. **Previous** from the same fresh state correctly lands on match #1, so the two controls are asymmetric.

**Location**: `pearls/pearlscript.js:24`, `:33`, `:264`

**Root cause**: `currentPos` is initialised to `-1` at line 24, but `resetGlobals()` resets it to `null` at line 33. `hilightWords()` calls `unhighlite()`, which calls `resetGlobals()`, so `currentPos` is `null` after every highlight pass. `nextHilightedNode()` then computes `null + 1`, which JavaScript coerces to `1` rather than `0`.

**Fix**: make `resetGlobals()` agree with the declaration.

```javascript
function resetGlobals() {
  wordsColorsStr = '';
  hilightedNodes = Array();
  wordsColors = {};
  wordCounts = {};
  total = 0;
  currentNode = null;
  currentPos = -1;      // was: null
  wordIndices = {};     // see BUG-02
}
```

**Test to add** (`__tests__/navigation_and_tab_counts.test.js` or a new `__tests__/navigation_index.test.js`):

```javascript
test('first nextHilightedNode after a fresh highlight selects match #1, not #2', () => {
  document.body.innerHTML = '<p>alpha and alpha and alpha</p>';
  hilightWords('alpha');
  const result = goToNextHilightedNode();
  expect(result.pos).toBe(1);
});
```

`goToNextHilightedNode` is not currently exported; add it to the `module.exports` block at `pearlscript.js:418-426` as part of this fix.

**Risk**: Very low. No existing test asserts on `currentPos` or on navigation indices.

---

### BUG-02 — `wordIndices` is never reset  (P1)

**Symptom**: Clicking a tag chip cycles through that keyword's matches. After the page is re-highlighted (keyword edited, toggle flipped, page reloaded), the cycle resumes from a stale offset instead of the first match.

**Location**: `pearls/pearlscript.js:61` (declaration), `:77-78` (use), `:26-34` (`resetGlobals`)

**Root cause**: `wordIndices` is a module global tracking a per-word cursor for `scrollToWord()`, but it was added after `resetGlobals()` was written and never added to it.

**Fix**: add `wordIndices = {};` to `resetGlobals()` (shown in BUG-01 above). `var` hoisting makes the declaration order irrelevant.

**Test to add**:

```javascript
test('re-highlighting resets per-word scroll cursors', () => {
  document.body.innerHTML = '<p>alpha and alpha</p>';
  hilightWords('alpha');
  scrollToWord('alpha');                       // advances cursor to match 1
  hilightWords('alpha');                       // re-highlight
  expect(scrollToWord('alpha').pos).toBe(1);   // back to the first match
});
```

**Risk**: Very low. Bundle with BUG-01.

---

### BUG-03 — The `?` button throws `ReferenceError`  (P0)

**Symptom**: Clicking the `?` button in the popup header does nothing; the popup console shows `Uncaught ReferenceError: hideUnhide is not defined`.

**Location**: `pearls/popup.js:374-376` (`toggleWarningDisplay`), `:378-381` (`hide`), `pearls/popup.html:28` (`#helpBtn`), `:75` (`#warning`)

**Root cause**: `toggleWarningDisplay()` calls `hideUnhide('warning')`, which is defined nowhere in the codebase. A one-way `hide(eid)` helper exists but is never called. The function was presumably lost during the popup rewrite.

**Note on intent**: `#warning` no longer holds a warning — it now wraps the Backup and Restore buttons inside the settings drawer, and is `display: block` by default. Decide which of these is wanted before fixing:

- **(a) Restore the toggle** — define `hideUnhide` and keep `?` toggling the backup buttons. Minimal change, but the label `?` no longer describes the behaviour.
- **(b) Repurpose `?`** as genuine help — point it at a short usage blurb, and drop `toggleWarningDisplay` entirely. *(Recommended: matches what a `?` button should do.)*

**Fix (a)**:

```javascript
function hideUnhide(eid) {
  const el = getid(eid);
  if (!el) return;
  el.style.display = (el.style.display === 'none') ? 'block' : 'none';
}
```

**Fix (b)**: remove `toggleWarningDisplay` and the `#helpBtn` handler at `popup.js:526`, add a `#helpText` block to `popup.html`, and toggle that instead.

**Test to add** (`__tests__/popup_tags.test.js`):

```javascript
test('help button toggles its target without throwing', () => {
  registerHandlers();
  expect(() => getid('helpBtn').click()).not.toThrow();
});
```

**Risk**: Low. Confirm the chosen behaviour manually in the popup.

---

### BUG-04 — The drag-and-drop zone does nothing  (P0)

**Symptom**: The settings drawer renders a styled box reading *"Drag & Drop backup JSON file here or use buttons below"*. Dropping a file on it navigates the popup away to the file (default browser behaviour) or silently does nothing. The feature is advertised in the UI but was never wired up.

**Location**: `pearls/popup.html:72-74` (`#dropZone`), `pearls/popup.js:481-527` (`registerHandlers`, no drop handlers)

**Root cause**: Tier 3 of [UI & UX Upgrade Plan](ui-ux-upgrade-plan.md) specified the drop zone; the markup and CSS landed but the JavaScript did not.

**Fix**: either implement it or remove the markup. Shipping inert UI is worse than shipping neither. Implementation, to add inside `registerHandlers()`:

```javascript
const dropZone = getid('dropZone');
if (dropZone) {
  ['dragenter', 'dragover'].forEach(evt => {
    dropZone.addEventListener(evt, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropZone.classList.add('drop-zone-active');
    });
  });

  ['dragleave', 'drop'].forEach(evt => {
    dropZone.addEventListener(evt, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropZone.classList.remove('drop-zone-active');
    });
  });

  dropZone.addEventListener('drop', (e) => {
    const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (!file) return;
    readBackupFile(file);          // shared with restorePearls(), see BUG-05
  });
}
```

This requires factoring the `FileReader` block out of `restorePearls()` (`popup.js:453-479`) into a reusable `readBackupFile(file)` — do it together with BUG-05, which rewrites that same block.

A `.drop-zone-active` rule must be added to `popup.css` (a border/background change is enough).

**Test to add** (`__tests__/popup_tags.test.js`): dispatch a synthetic `drop` event carrying a stub `dataTransfer` and assert `chrome.storage.local.set` was called.

**Risk**: Low, but jsdom's `DataTransfer` support is limited — the test may need a hand-rolled event object.

---

### BUG-05 — Restore accepts anything and crashes on malformed input  (P0/P1)

**Symptom**: Restoring a file that is not valid JSON throws an unhandled exception inside the `FileReader.onload` callback; the popup gives no feedback and the user cannot tell the restore failed. A syntactically valid but hostile or corrupt file overwrites *every* storage key, including the control keys `toggled`, `exact`, and `migrated_v3` — resetting `migrated_v3` re-triggers the MV2 offscreen migration.

**Location**: `pearls/pearlstorage.js:186-196` (`loadAllValuesJSON`, `loadAllValuesJSON_local`), `pearls/popup.js:453-479` (`restorePearls`)

**Root cause**: `JSON.parse` is called bare, and the parsed object is handed straight to `chrome.storage.local.set` with no shape or type checking.

**Fix**: validate in the storage layer and report in the popup.

```javascript
// pearlstorage.js
function parseBackupJSON(json) {
  let values;
  try {
    values = JSON.parse(json);
  } catch (error) {
    logError('Restore failed, file is not valid JSON: ' + error);
    return null;
  }
  if (!values || typeof values !== 'object' || Array.isArray(values)) {
    logError('Restore failed, backup must be a JSON object of key/value pairs');
    return null;
  }
  return values;
}

function loadAllValuesJSON_local(json) {
  const values = parseBackupJSON(json);
  if (!values) return false;

  const clean = {};
  for (const key in values) {
    const value = values[key];
    // Keyword scopes are strings or arrays; control flags are booleans or
    // their legacy string forms; tag_colors is a plain object.
    if (typeof value === 'string' || typeof value === 'boolean' ||
        Array.isArray(value) || (value && typeof value === 'object')) {
      clean[key] = value;
    } else {
      logError('Restore skipped unsupported value for key: ' + key);
    }
  }

  chrome.storage.local.set(clean);
  return true;
}
```

Apply the same guard to `loadAllValuesJSON` (the MV2 `localStorage` path).

In `popup.js`, surface the outcome — reuse the existing `#loaded` badge and `fade()` rather than adding new UI:

```javascript
reader.onload = readerEvent => {
  const ok = loadAllValuesJSON_local(readerEvent.target.result);
  const badge = getid('loaded');
  if (badge) {
    badge.textContent = ok ? 'Restored' : 'Invalid backup';
    badge.style.backgroundColor = ok ? '#52c41a' : '#d4380d';
    badge.style.opacity = '1';
    fade('loaded');
  }
  if (ok) loadAllScopeTags();
};
```

Note `#loaded` currently has the literal text `Saved` in `popup.html:62-64`; setting `textContent` is what makes it reusable.

**Existing test to preserve**: `__tests__/pearlstorage.test.js:228-234` asserts `loadAllValuesJSON_local('{"key":"value"}')` calls `chrome.storage.local.set({key: 'value'})`. The fix keeps that behaviour — string values pass the filter unchanged.

**Tests to add**: malformed JSON returns `false` and does not throw; a JSON array is rejected; a `null`/numeric value is dropped from the object handed to `set`.

**Risk**: Low. Watch the existing assertion above.

---

### BUG-06 — Invalid match pattern in the manifest  (P0)

**Symptom**: Chrome reports an invalid match pattern when the extension is loaded, and the content script is not injected into local files.

**Location**: `pearls/manifest.json:19`

**Root cause**: `"file://*"` is not a legal match pattern — the path component is mandatory. The correct form is `"file:///*"`.

**Fix**:

```json
"matches": [
  "http://*/*",
  "https://*/*",
  "file:///*"
]
```

**Verification**: load the unpacked extension at `chrome://extensions` and confirm no "Invalid value for 'content\_scripts\[0\].matches\[2\]'" error appears. Note that file URL access additionally requires the user to enable *"Allow access to file URLs"* on the extension's details page — worth stating in the store listing, because there is no way for the extension to request it.

**Risk**: None.

---

### BUG-07 — Shared mutable `url` global races across tabs  (P1)

**Symptom**: With several tabs finishing navigation at nearly the same moment, a tab can be highlighted using another tab's page-scoped keyword list. Rare, non-deterministic, and easy to mistake for "highlighting is flaky".

**Location**: `pearls/pearlstorage.js:1` (`var url`), `:4-6` (`setUrl`), `:47-65` (`getKey`); `pearls/pearlupdate.js:8` (`setUrl(tab.url)`)

**Root cause**: `pearlstorage.js` holds the current URL in a module-level global that `getKey()` reads. In the popup that is harmless — one popup, one active tab. In the service worker there is a *single* shared context for *all* tabs, and `updatePage()` is asynchronous: it calls `setUrl(tab.url)` and then awaits `loadAllPearls()`. A second `chrome.tabs.onUpdated` event for a different tab can overwrite `url` before the first promise chain resolves, so the first tab's keys are computed from the second tab's URL.

**Fix**: thread the URL explicitly, keeping `setUrl()` for backward compatibility so the popup and the existing tests are unaffected.

```javascript
// pearlstorage.js — accept an explicit URL, fall back to the module global
function getKey(pearlType, pageUrl) {
  const target = (typeof pageUrl === 'string' && pageUrl) ? pageUrl : url;
  if (pearlType === "globalpearls") return "http?://*/*";
  if (!target || typeof target !== 'string') return "http?://*/*";
  if (pearlType === "localpearls") return target;
  if (pearlType === "domainpearls") {
    const parts = target.split(/\/+/g);
    return parts.length >= 2 ? parts[0] + "//" + parts[1] : target;
  }
  return "http?://*/*";
}

function loadPearls(pearlType, pageUrl)            { return loadValue(getKey(pearlType, pageUrl)); }
async function savePearls(pearlType, value, pageUrl) { return await saveValue(getKey(pearlType, pageUrl), value); }

function loadAllPearls(pageUrl) {
  return Promise.all([
    loadPearls("localpearls",  pageUrl),
    loadPearls("domainpearls", pageUrl),
    loadPearls("globalpearls", pageUrl)
  ]).then(/* …existing dedupe/merge unchanged… */);
}
```

```javascript
// pearlupdate.js — pass the tab's URL down instead of mutating shared state
function updatePage(tab) {
  return Promise.all([loadAllPearls(tab.url), loadToggle(), loadExact()])
    .then(([wordsString, toggled, exact]) => { /* …unchanged… */ });
}
```

`loadPearlsArray` / `savePearlsArray` should gain the same optional parameter.

**Compatibility**: every existing call site omits the new argument and keeps working. Tests calling `setUrl('http://example.com')` followed by `loadAllPearls()` are unaffected (`__tests__/css_isolation_and_formatting.test.js:29`, `highlight_bugs.test.js:34-47`, `pearlstorage_array.test.js:39`, `popup.test.js:71`, `popup_tags.test.js:64`, `tag_colors_counts_compact.test.js:60`, `navigation_and_tab_counts.test.js:78`).

Once every caller passes a URL explicitly, `setUrl` and the `url` global should be deleted. Track that as a follow-up, not part of this fix.

**Test to add** (`__tests__/highlight_regression.test.js`): call `updatePage` for two tabs with different URLs and interleaved storage resolution, and assert each `chrome.tabs.sendMessage` receives its own tab's keywords.

**Risk**: Medium — it touches every storage read path. The optional-parameter shape is what keeps it safe; do not change the call signatures to required parameters in the same pass.

---

### BUG-08 — Page-scope keys include the query string and fragment  (P2 — needs a decision)

**Symptom**: Keywords saved for a page silently stop applying when the same page is reached with different tracking parameters (`?utm_source=…`, `?fbclid=…`) or a different anchor. The user sees their page keywords "disappear".

**Location**: `pearls/pearlstorage.js:54-56` — `localpearls` returns the raw URL verbatim.

**Root cause**: The page scope key is the complete URL, so any variation in the query or fragment produces a different storage key.

**This is a product decision, not a clear-cut bug.** Changing key derivation moves where existing users' keywords live. The options:

| Option | Behaviour | Cost |
| --- | --- | --- |
| **A. Leave as-is** | Document the behaviour and move on | Users keep losing keywords to tracking params |
| **B. Strip the fragment only** | `#anchor` ignored | Breaks hash-routed SPAs (`#/inbox` and `#/sent` would share one set) |
| **C. Origin + pathname** *(recommended)* | Query and fragment both ignored | Query-identified pages (`?id=123`) share one keyword set — usually desirable for this tool |

If **C** is chosen, a read fallback is mandatory so existing data is not orphaned:

```javascript
function normalizePageKey(pageUrl) {
  try {
    const parsed = new URL(pageUrl);
    return parsed.origin + parsed.pathname;
  } catch (error) {
    return pageUrl;             // file:// and malformed URLs keep the raw key
  }
}

async function loadPearls(pearlType, pageUrl) {
  const key = getKey(pearlType, pageUrl);
  const value = await loadValue(key);
  if (value || pearlType !== 'localpearls') return value;

  // Back-compat: before normalisation, page keys were the full URL.
  const raw = (typeof pageUrl === 'string' && pageUrl) ? pageUrl : url;
  return (typeof raw === 'string' && raw !== key) ? await loadValue(raw) : value;
}
```

Writes go to the normalised key. Because the popup loads the merged list into `tagCache` and saves the whole array back, a user's first edit on a page migrates their legacy data to the new key automatically. No destructive migration step is needed.

**Test to add**: a keyword saved for `http://a.com/x` is found for `http://a.com/x?utm=1`; a keyword stored under a legacy full-URL key is still readable.

**Risk**: Medium and user-visible. Do it with BUG-07 (same function) or not at all.

---

### BUG-09 — Vestigial dead logic in the navigation helpers  (P3)

**Symptom**: None. This is maintenance debt that makes the navigation code read as though it handles a case it cannot.

**Location**: `pearls/pearlscript.js:265` and `:274` (`while (… .className == "")`), `:279-286` (`absolutePos`)

**Root cause**: Every node in `hilightedNodes` is created with `className = 'pearl-hilighted-word'` (`:170`) and only ever changes to `'pearl-current-hilighted-word'`. The `className == ""` skip loops can never advance, and `absolutePos()` therefore always returns the plain array index — the same value as `currentPos`.

**Fix**: collapse to the actual behaviour.

```javascript
function nextHilightedNode() {
  if (hilightedNodes.length === 0) { currentNode = null; currentPos = -1; return; }
  currentPos = Math.min(currentPos + 1, hilightedNodes.length - 1);
  currentNode = hilightedNodes[currentPos];
}

function prevHilightedNode() {
  if (hilightedNodes.length === 0) { currentNode = null; currentPos = -1; return; }
  currentPos = Math.max(currentPos - 1, 0);
  currentNode = hilightedNodes[currentPos];
}
```

Delete `absolutePos()` and use `currentPos` directly in the return values of `goToNextHilightedNode` / `goToPrevHilightedNode` (`:322-328`, `:347-353`). This also makes those two functions consistent with `scrollToWord`, which already assigns `currentPos = hilightedNodes.indexOf(targetNode)` (`:92`).

**Risk**: Low, but it changes the empty-page edge case (previously `hilightedNodes[-1]` returned `undefined`). Bundle with BUG-01, which touches the same functions.

---

### BUG-10 — The E2E test loads the extension from the repo root  (P1)

**Symptom**: `npx jest __tests__/e2e.test.js` launches Chrome with an extension path that contains no `manifest.json`, so the extension never loads and the test either fails to find a service worker target or passes vacuously.

**Location**: `__tests__/e2e.test.js:11`

```javascript
const extensionPath = path.resolve(__dirname, '..');   // → pearls-chrome/  (no manifest.json)
```

**Root cause**: The manifest lives in `pearls/`, one level below the repo root.

**Fix**:

```javascript
const extensionPath = path.resolve(__dirname, '../pearls');
```

**Risk**: None — but expect previously-hidden failures to surface once the extension actually loads. Budget time for that.

---

### BUG-11 — The shipped release ZIP is missing `popup.css`  (P0)

**Symptom**: Installing `pearls-release-v1.0.9.4.zip` produces a completely unstyled popup — no design tokens, no tag chips, no dark mode.

**Location**: `pearls-release-v1.0.9.4.zip`, and the file list in [Deployment Guide](deployment-guide.md) §2

**Root cause**: The ZIP was built before `popup.css` was split out of `pearlsstyle.css`, and the [deployment guide](deployment-guide.md)'s inventory was never updated, so the omission was not caught.

**Fix**: rebuild the archive from the current `pearls/` directory, and replace the manual `zip` instruction with a script so the inventory cannot drift again. Add to `package.json`:

```json
"scripts": {
  "test": "jest",
  "package": "cd pearls && zip -r ../pearls-release-v$npm_package_version.zip . -x '*.DS_Store'"
}
```

Setting `package.json`'s `version` to match `manifest.json` (currently `1.0.0` vs `1.0.9.4`) makes `$npm_package_version` correct — see also BUG-12. Alternatively read the version out of `manifest.json` in a small Node build script; that removes the duplicate-version problem entirely and is the better long-term answer.

**Verification**: `unzip -l` the archive and confirm all four of `popup.html`, `popup.js`, `popup.css`, `pearlsstyle.css` are present, then load it unpacked and open the popup.

**Risk**: None.

---

### BUG-12 — Test-build ZIP nests everything under `pearls/`  (P1)

**Symptom**: `pearls-test-build.zip` contains `pearls/manifest.json` rather than `manifest.json`. The Chrome Web Store requires the manifest at the archive root and rejects the upload.

**Location**: `pearls-test-build.zip`, `pearls-test-build-contents.zip`

**Root cause**: The archive was created from the parent directory (`zip -r out.zip pearls/`) instead of from inside `pearls/`.

**Fix**: the `npm run package` script in BUG-11 (`cd pearls && zip -r ../…  .`) produces the correct layout. Delete the stale test-build archives, or add `*.zip` to `.gitignore` so build artifacts stop being committed at all — they are reproducible from source.

**Risk**: None.

---

### BUG-13 — `tag_colors` storage helpers are dead code  (P2 — needs a decision)

**Symptom**: None at runtime. `saveTagColors` / `loadTagColors` exist and are unit-tested, but nothing reads or writes `tag_colors`: the popup has no colour picker and `pearlscript.js` assigns colours from its own hardcoded palette (`:6-16`) with no lookup of stored overrides.

**Location**: `pearls/pearlstorage.js:214-221`, tested at `__tests__/pearlstorage_array.test.js:59`

**Root cause**: Tier 2 of [UI & UX Upgrade Plan](ui-ux-upgrade-plan.md) specified per-tag colour customisation. The storage layer landed; the UI and the content-script consumption did not.

**Options**:

- **Keep** the helpers as scaffolding for the unbuilt feature, and mark them as such in [UI & UX Upgrade Plan](ui-ux-upgrade-plan.md) (done — that plan now carries status annotations). Zero cost. *Recommended while the feature is still planned.*
- **Remove** them and their test if per-tag colours are being dropped from the roadmap.

Either way the resolution is a documentation change, not a code fix — do not leave it silently ambiguous.

---

### BUG-14 — No recovery when the content script is absent  (P2)

**Symptom**: On any page loaded before the extension was installed or updated — and on `chrome://` pages, the Web Store, PDF viewer, and other restricted origins — the popup shows zero matches for every keyword, with no explanation. The README's advice to "reload your pages after installing" is the current workaround.

**Location**: `pearls/pearlupdate.js:14-31` (`trySendMessage` retries three times, then logs and gives up), `pearls/popup.js:85-103` (`setFoundPearls` silently returns when `response` is falsy)

**Root cause**: All popup↔page communication assumes an injected content script. There is no detection of, or recovery from, its absence.

**Fix options**, cheapest first:

- **(a) Tell the user.** When `chrome.runtime.lastError` indicates no receiving end, show a one-line hint in the popup ("Reload this page to start highlighting"). Small, honest, and covers the restricted-origin case where nothing else can help.
- **(b) Inject on demand.** The manifest already requests `activeTab`; add `"scripting"` and call `chrome.scripting.executeScript` to inject `logs.js` + `pearlscript.js` when the ping fails, then retry. Fixes the "installed while tabs were open" case properly. Requires a new permission, which affects store review.

Recommend (a) now and (b) alongside the engine rewrite in [Word Finding & Highlighting Engine Upgrade](highlighting-engine-upgrade.md).

Note that `updatePage` also leaves a stale badge when all retries fail — clear it in the failure branch (`pearlupdate.js:19-21`) regardless of which option is chosen.

---

### BUG-15 — Implicit globals throughout  (P3)

**Symptom**: None yet. Assignments without `var`/`let`/`const` create properties on the global object, which is shared across all scripts in a context — a latent collision.

**Locations**: `logs.js:1` and `pearlload.js:1` and `pearlstorage.js:2` (`debug = false`, assigned three times); `popup.js:1` (`getid = function …`); `pearlscript.js:136` (`word`), `:161` (`curColor`), `:154-155` (`qre_inse`, `qre_sens`), `:308`/`:334` (`val`), `:317`/`:342` (`pos`); `offscreen.js:1` (`json_values`).

**Root cause**: Accumulated across a decade of edits; nothing runs in strict mode.

**Fix**: declare each of them properly. `debug` should be declared once, in `logs.js` (loaded first everywhere), and simply read by the other scripts. Then add `'use strict';` at the top of each file to prevent regressions.

**Risk**: Low individually, but touching `debug` affects all three contexts — verify the service worker, popup, and content script each still log correctly with `debug = true`.

---

### BUG-16 — `movePage` uses `document` inside the service worker  (P3)

**Symptom**: None today. `pearlupdate.js` is loaded into the service worker via `importScripts` (`pearlload.js:5`), where `document` does not exist. `movePage` is only ever called from the popup, so the landmine has not been stepped on.

**Location**: `pearls/pearlupdate.js:40-55`

**Root cause**: One module mixes a service-worker-safe function (`updatePage`) with a DOM-dependent one (`movePage`).

**Fix**: move `movePage` into `popup.js`, which is its only caller, and leave `pearlupdate.js` purely service-worker-safe. `__tests__/navigation_and_tab_counts.test.js:118` calls `movePage` directly and will keep working — that suite already loads `popup.js`.

Alternatively have `movePage` return the response and let the caller touch the DOM, which is the cleaner separation but a larger change to the test.

**Risk**: Low.

---

## 3. Cross-References to Other Plans

Some issues raised during the audit are *not* in this document because they belong to planned work rather than remediation:

- **Layout thrashing in `hilightWords`'s sort** (`pearlscript.js:378-383` calls `findPosXY` twice per comparison) — covered by [Word Finding & Highlighting Engine Upgrade](highlighting-engine-upgrade.md) Work Package 4.
- **`<font>` tag injection and manual DOM recursion** — covered by [Word Finding & Highlighting Engine Upgrade](highlighting-engine-upgrade.md) Work Package 3.
- **Next/Prev jumping with `window.scroll` while tag-click uses smooth `scrollIntoView`** — the inconsistency is real, but the fix belongs with WP4 rather than here, so that the scroll model is changed once.
- **Unbuilt features** (preset profiles, drag tags between scopes, per-tag match flags, the `pearl-scroll-focus` pulse animation, toggle switches) — tracked with status annotations in [UI & UX Upgrade Plan](ui-ux-upgrade-plan.md).

---

## 4. Definition of Done

A fix is complete when all of the following hold:

1. `npm test` passes with no new failures, including `__tests__/e2e.test.js` (which needs BUG-10 fixed first to be meaningful).
2. A regression test exists for the specific defect, named after it.
3. The extension has been loaded unpacked from `pearls/` in Chrome and the affected behaviour verified by hand — the Jest suite runs in jsdom and cannot see layout, scrolling, badges, or real message passing.
4. If the fix changes anything described in [System Design](system-design.md), that document is updated in the same commit.
