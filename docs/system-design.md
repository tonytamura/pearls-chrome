# System Design

**Describes**: `manifest.json` version `1.0.9.4`. The uncommitted UI upgrade this document previously also covered was reverted on 19 September 2026, so the popup described below is once again the pre-upgrade textarea one. A few engine-side additions from that work were deliberately kept and are flagged as unused where they appear. **Companion documents**: [Bug Fixing Plan](bug-fixing-plan.md) (known defects), [UI & UX Upgrade Plan](ui-ux-upgrade-plan.md) and [Word Finding & Highlighting Engine Upgrade](highlighting-engine-upgrade.md) (planned work), [Testing Guide](testing-guide.md), [Deployment Guide](deployment-guide.md).

This document describes the extension **as built**. Where a known defect contradicts the intended design, it is called out inline with a `BUG-nn` reference rather than glossed over.

---

## 1. Architecture Overview

Pearls is a Google Chrome extension that highlights a user-defined set of keywords on webpages automatically, without the user re-running a find on every page load. Keywords are stored in three scopes — global, per-domain, and per-page — and are merged on every highlight pass.

The extension runs on Manifest V3 and is composed of four contexts that communicate by message passing:

```javascript
┌─────────────┐   chrome.runtime.sendMessage    ┌─────────────────────┐
│    Popup     │────────────────────────────────>│   Service Worker      │
│ popup.html   │                                 │   pearlload.js        │
│ popup.js     │<──────────────────────────────│                       │
└──────┬───────┘                                 └───────────┬───────────┘
       │                                                     │
       │  chrome.tabs.sendMessage                            │ chrome.tabs.sendMessage
       │  (hilight / next / prev / wordsColors)              │ (hilight)
       │                                                     │
       v                                                     v
┌─────────────────────────────────────────────────────────────────┐
│                   Content Script (per top-level frame)                 │
│                   logs.js + pearlscript.js + pearlsstyle.css           │
└─────────────────────────────────────────────────────────────────┘

                       ┌──────────────────────────┐
                       │ Offscreen Document          │  one-time MV2 → MV3
                       │ offscreen.html/.js          │  storage migration
                       └──────────────────────────┘
```

Both the popup and the service worker read and write the same `chrome.storage.local` through the shared `pearlstorage.js` module; neither owns the state.

---

## 2. Component Design

### 2.1 Background Service Worker — `pearlload.js`

**Role**: navigation listener and migration coordinator.

- Loads `logs.js`, `pearlstorage.js`, and `pearlupdate.js` via `importScripts`.
- Listens on `chrome.tabs.onUpdated`; when `change.status === 'complete'` and the extension is toggled on, it calls `updatePage(tab)` to re-highlight that tab.
- Manages the lifecycle of an **offscreen document** used once, on first run after the MV3 upgrade, to read the extension's MV2 `localStorage` (unreachable from a service worker) and hand it to the worker for copying into `chrome.storage.local`.
- Handles two messages: `migrateV3` (payload from the offscreen document) and `requestManualMigration`.

> **BUG-16**: `pearlupdate.js` is imported here but contains `movePage`, which touches `document`. It is never called in this context, so the extension works — but the module is not actually service-worker-safe.

### 2.2 Content Script — `pearlscript.js`, `logs.js`, `pearlsstyle.css`

**Role**: the highlighting and in-page navigation engine. Injected into `http://*/*`, `https://*/*`, and local files at `document_idle`.

- **Guard**: returns immediately if `window != top`. `all_frames` is not set in the manifest, so the script is only injected into top-level frames anyway; same-origin iframes are reached from the top frame by iterating `window.frames` inside `hilightWords()`. Cross-origin frames throw and are swallowed.
- **Highlighting** (`hilightWords` → `hiliteElement` → `walkElements`): compiles the keyword list into two alternation regexes — one case-insensitive, one case-sensitive for keywords the user wrapped in `"double quotes"` — then walks text nodes manually, using `splitText()` to wrap each match in an inline `<font class="pearl-hilighted-word">` element with `color`/`background` set inline from a hardcoded ten-entry palette. Colours are assigned per distinct matched string, in first-seen order.
- **Word boundaries**: in *exact* mode each keyword is fenced with `\b` (or a lookaround when the keyword starts or ends with a non-word character, which is what makes CJK and punctuation-adjacent keywords work). In *partial* mode the keyword is matched bare.
- **Unhighlighting** (`unhighlite`): replaces each wrapper with a plain text node and calls `normalize()` on the parent so the DOM returns to its original shape.
- **Ordering**: after a pass, `hilightedNodes` is sorted top-to-bottom, left-to-right using `findPosXY`, an `offsetParent` accumulation loop.
- **Navigation**: `goToNextHilightedNode` / `goToPrevHilightedNode` move a `currentPos` cursor, restyle the outgoing and incoming nodes, scroll with `window.scroll(x, y)`, and return the numeric `absolutePos()`. `scrollToWord(word)` cycles through only the matches for one keyword and scrolls with `scrollIntoView({behavior: 'smooth', block: 'center'})` — but **nothing sends that message any more**. Its only caller was the tag-chip click handler, removed in the UI revert.

> **BUG-01 / BUG-02 / BUG-09**: the `currentPos` cursor is reset inconsistently, the per-word cursor `wordIndices` is never reset, and the navigation helpers contain unreachable branches. See [Bug Fixing Plan](bug-fixing-plan.md).

> Two scroll mechanisms still exist in the code — Next/Prev jump via `window.scroll`, `scrollToWord` glides via `scrollIntoView` — though only the first is reachable today. Unifying them is Work Package 4 of [Word Finding & Highlighting Engine Upgrade](highlighting-engine-upgrade.md).

**Message API** (all handled by the single `chrome.runtime.onMessage` listener):

| `type` | Payload | Response |
| --- | --- | --- |
| `hilight` | `wordsString`, `toggled`, `exact` | `{total}` — or `{total: 0}` after unhighlighting when toggled off |
| `nextHilightedNode` | — | `absolutePos()` — a bare number, or `-1` |
| `prevHilightedNode` | — | `absolutePos()` — a bare number, or `-1` |
| `scrollToWord` | `word` | `{word, pos, totalWordMatches, globalPos, total}` — handler present but unreachable; no sender |
| `wordsColors` | — | `{wordsColors, wordCounts}` |

`wordsColors` is a flat, comma-joined string of `word,fg,bg` triples that the popup parses back into a map; `wordCounts` is a per-word match tally keyed by the lowercased matched text. `wordCounts` is still computed and returned, but nothing reads it — the chip counters it fed were reverted. The numeric Next/Prev response is what the restored `pearlupdate.js` expects, since it tests `response > -1`.

### 2.3 Popup — `popup.html`, `popup.js`

**Role**: keyword management and match navigation. 600px wide, laid out with floated `<span>`s and inline styles from a `<style>` block inside `popup.html`. It links no stylesheet at all.

- **Keyword editing**: three `<textarea>` elements — `#localpearls` (this page), `#domainpearls` (this domain), `#globalpearls` (every page). Each is wired on `focus`, `keydown` and `change`; a change calls `savePearlsAndUpdateMatches(pearltype)`, which writes the comma-separated value to storage and re-runs the highlight pass. They ship `disabled` and are enabled by `setPearls()` once their value has loaded, so a slow read cannot be typed over. `#wordsConfig` wraps all three and is shown or hidden by the **Pearls** button (`hideUnhideConfig`).
- **Navigation**: **Previous** and **Next** call `myMovePage(type)` → `movePage`, which writes the returned position into the `#pos` text input as `response + 1`.
- **Header controls**: **Pearls** (show/hide the editor), Previous, Next, the `#pos` readout, Exact/Partial (`turnExactPartial`), On/Off (`turnOnOff`), and `?` (`toggleWarningDisplay`), which reveals the `#warning` strip holding **Backup** and **Restore**.
- **Match display**: `setFoundPearls()` requests `wordsColors` and renders each matched keyword into `#pearlsFound` as a `<FONT>` span tinted with the colour the content script assigned, revealing `#wordsFound` only when there is at least one.
- **Saved indicator**: `#loaded` ("Pearls Saved") is faded in and out by `animateFade` / `fade` after a write.

> There are no scope tabs, tag chips, per-keyword counts, compact mode or settings drawer — all of those belonged to the reverted upgrade, recorded in [UI & UX Upgrade Plan](ui-ux-upgrade-plan.md). **BUG-03 and BUG-04 no longer apply**: they described defects in that build. Here `hideUnhide` is defined, `helpBtn` is wired to `toggleWarningDisplay`, and there is no drag-and-drop target at all.

- **State model**: storage is the source of truth. `setPearls(pearltype)` fills each textarea when the popup opens and every edit writes straight back; there is no in-memory cache.

### 2.4 Storage and Shared Utilities

**`pearlstorage.js`** — promise wrappers over `chrome.storage.local`, plus key derivation.

- `loadValue` / `saveValue` resolve rather than reject on `chrome.runtime.lastError`, returning `""` / `false`. Callers therefore never see a rejected promise, which keeps the call sites simple but hides failures.
- `getKey(pearlType)` maps a scope name to a storage key from the current URL.
- `loadAllPearls()` merges the three scopes into one deduplicated, comma-separated string.
- `loadToggle` / `loadExact` default to `true`; `loadMigratedV3` defaults to `false`.
- Backup/restore helpers exist in two flavours: `*_local` for `chrome.storage.local`, and the MV2 `localStorage` originals retained for the migration path.
- `loadPearlsArray` / `savePearlsArray` are array-shaped accessors added for the reverted tag UI. They remain in the module, unit-tested by `__tests__/pearlstorage_array.test.js`, but **nothing calls them**.
- `saveTagColors` / `loadTagColors` are present and unit-tested but **currently unused** — see BUG-13.

> **BUG-07**: the current URL is held in a module-level mutable global set by `setUrl()`. In the popup this is safe; in the service worker one global is shared by every tab, so concurrent navigations can race and highlight a tab with another tab's page keywords.<br><br>**BUG-08**: the page-scope key is the full URL including query string and fragment, so tracking parameters silently orphan a page's keywords.

**`pearlupdate.js`** — the shared "recompute and push" operation.

- `updatePage(tab)` resolves keywords, toggle, and exact state, then sends `hilight` to the tab, retrying up to three times at 500ms intervals to cover the window before the content script is listening. On response it sets the action badge to the match count.
- `movePage(elementId, type, tab)` sends a navigation message and writes the result into a popup DOM element. Popup-only despite living in a shared module (BUG-16).

**`logs.js`** — `logError` (always on, with a stack trace) and `dlogInfo` (gated on the `debug` flag), both detecting service-worker vs page context. Loaded first in every context.

> **BUG-15**: `debug` is assigned without a declaration in three separate files.

### 2.5 Offscreen Document — `offscreen.html`, `offscreen.js`

A minimal page whose only purpose is to read the extension's MV2 `localStorage`, which a service worker cannot access. It serialises everything to JSON and posts it to the worker as a `migrateV3` message. The worker writes the values, sets `migrated_v3`, and closes the document. It is created once, guarded by both the `migrated_v3` flag and a `chrome.runtime.getContexts` existence check.

---

## 3. Storage Data Model

Everything lives in `chrome.storage.local` as a flat key/value map. Keyword keys are *the URL patterns themselves*, which is why there is no namespacing.

| Key | Type | Meaning |
| --- | --- | --- |
| `http?://*/*` | string | Global keywords, comma-separated. A literal key, not a pattern match. |
| `<scheme>//<host>` — e.g. `https//example.com` | string | Domain keywords. Derived by splitting the URL on runs of `/`. |
| `<full url>` | string | Page keywords, keyed by the complete URL (BUG-08). |
| `toggled` | boolean \| string | Master on/off. Absent or `"true"` ⇒ on. |
| `exact` | boolean \| string | Exact vs partial matching. Absent or `"true"` ⇒ exact. |
| `migrated_v3` | boolean | MV2 → MV3 migration completed. Guards offscreen document creation. |
| `tag_colors` | object | Reserved for per-tag colour overrides. **Written and read by nothing** (BUG-13). |

The boolean flags accept both real booleans and their string forms because MV2 stored everything in `localStorage` as strings and migrated values were copied verbatim. Every reader normalises with an explicit `=== false || === 'false'` comparison.

**Not implemented**: `profiles` and `active_profile`, specified in [UI & UX Upgrade Plan](ui-ux-upgrade-plan.md) Tier 3.

---

## 4. Workflow: Highlighting a Page

1. **Trigger** — one of: a tab finishes loading (service worker); the popup opens; the user adds or removes a keyword; the user flips the On/Off or Exact/Partial control.
2. **Resolve** — `updatePage(tab)` calls `loadAllPearls()`, `loadToggle()`, and `loadExact()` in parallel. `loadAllPearls` merges page, domain, and global keywords in that order, deduplicating while preserving first-seen order.
3. **Dispatch** — `chrome.tabs.sendMessage(tab.id, {type: 'hilight', wordsString, toggled, exact})`, with three retries at 500ms.
4. **Execute** — the content script clears existing highlights, compiles the regexes, walks the text nodes, wraps matches, then sorts the collected nodes into reading order.
5. **Feed back** — the reply `{total}` sets the action badge for that tab. Separately, the popup asks for `wordsColors` to render the matched keywords into `#pearlsFound`, each tinted with the colour the page actually used.

**Known failure mode**: every step past 3 assumes the content script is present. On pages loaded before install, and on restricted origins, the message goes nowhere, the retries expire, and the popup shows zeros with no explanation (BUG-14).

---

## 5. Permissions

| Permission | Why |
| --- | --- |
| `storage` | The entire data model. |
| `tabs` | Reading `tab.url` in `onUpdated`, and querying the active tab from the popup. |
| `offscreen` | The one-time MV2 migration. Removable once migration is retired. |
| `activeTab` | Currently requested but **unused** — no `chrome.scripting` calls exist. It would become meaningful under BUG-14 option (b). |

Content scripts are declared for `http://*/*`, `https://*/*`, and `file://*`. The last is an invalid match pattern and is rejected by Chrome (BUG-06).

`"content_security_policy": {}` is an empty object — inert, and can be deleted.

---

## 6. Styling and CSS Isolation

There is now one stylesheet, and the reason it stays alone matters:

- **`pearlsstyle.css`** is injected into *every page the user visits*. It must therefore stay minimal and scoped to `.pearl-hilighted-word` / `.pearl-current-hilighted-word`. It must never contain `html`/`body` selectors, universal selectors, or fixed widths — those would leak into and visibly break arbitrary websites.
- **`popup.css`** no longer exists. It held the reverted upgrade's design system and was deleted with it; popup styling is once again an inline `<style>` block in `popup.html`, which is why the fixed `600px` width and the float-based layout live there.

This separation is enforced by a test — `__tests__/css_isolation_and_formatting.test.js` asserts that `pearlsstyle.css` contains no `html, body`, no `width: 600px`, and no universal selector. Treat that test as a guard rail: if it fails, popup styling has leaked into the content script's stylesheet.

`popup.html` links neither stylesheet — it styles itself inline — so `pearlsstyle.css` reaches only the pages the content script runs on, which is exactly what the guard test protects.

Note that highlight colours are applied as **inline styles** by `pearlscript.js`, so the `color: blue` rule in `pearlsstyle.css` is effectively dead for highlighted words. The current-match rule uses `!important` specifically to win against those inline styles.

---

## 7. Known Architectural Debt

Recorded here so it is not rediscovered from scratch each time:

1. **Shared mutable URL state** (BUG-07) — the single most consequential design flaw. Storage key derivation depends on a global that a multi-tab service worker cannot own safely.
2. **Errors are swallowed into empty values.** `loadValue` resolves `""` on failure, so a storage error is indistinguishable from "no keywords set".
3. **The DOM-mutating highlight engine** conflicts with SPA frameworks that re-render over the injected `<font>` wrappers. This is the motivation for [Word Finding & Highlighting Engine Upgrade](highlighting-engine-upgrade.md).
4. **No `run_at` or SPA re-highlight trigger.** Highlighting fires on `chrome.tabs.onUpdated` `'complete'`; client-side route changes and lazily loaded content are never re-scanned. There is no `MutationObserver`.
5. **Version is duplicated** between `manifest.json` (`1.0.9.4`) and `package.json` (`1.0.0`), and neither is derived from the other (BUG-11).
