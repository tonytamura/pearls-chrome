# Testing Guide

This document describes the test infrastructure: what exists, what it covers, how to run it, and the known gaps.

**Inventory current as of** `manifest.json` version `1.0.9.4` with the uncommitted UI upgrade applied — 14 suites in `__tests__/`.

---

## 1. Testing Strategy

Two layers:

- **Unit / integration (Jest + jsdom)** — 13 suites. Exercises the highlighting engine, storage layer, and popup logic in a simulated DOM with `chrome.*` mocked. Fast, and where nearly all real coverage lives.
- **End-to-end (Puppeteer)** — 1 suite. Launches real Chrome with the extension loaded to verify the service worker and content-script injection actually work together.

**What jsdom cannot test.** Bear this in mind when a change "passes the tests":

- All geometry is zero — `offsetTop`, `offsetLeft`, and `getBoundingClientRect()` return `0`, so match ordering, `findPosXY`, and every scroll path are effectively untested.
- There is no real message passing; `chrome.tabs.sendMessage` is a mock that invokes the callback synchronously, so retry logic and race conditions do not surface.
- Badge text, popup sizing, and CSS rendering are invisible to it.

Manual verification in Chrome remains mandatory for anything touching layout, scrolling, badges, or messaging.

---

## 2. Requirements

- **Node.js** v14+ and **npm**
- `npm install`

> **Note**: `node` is not currently installed on the primary development machine, even though `node_modules/` is checked out. Install Node before attempting any of the commands below.

Key dev dependencies:

| Package | Purpose |
| --- | --- |
| `jest`, `jest-environment-jsdom` | Test runner and simulated DOM (v27) |
| `jest-chrome` | Mocks the `chrome.*` namespace |
| `puppeteer` | Real headless Chrome for the E2E suite |
| `http-server` | Static server for E2E fixtures |

### How the suites load source files

There are two loading styles in the suite, and new tests should follow whichever matches their target:

- **`module.exports` + `require`** — used by `pearlstorage.test.js`, `pearlstorage_array.test.js`, and `pearlscript.test.js`. Each source file has a guarded `if (typeof module !== 'undefined')` export block at the bottom.
- **`eval.call(global, code)` via a local `loadScript()` helper** — used by the newer suites that need several extension scripts sharing one global scope, the way the browser loads them. This is how popup tests get `popup.js`, `pearlstorage.js`, and `pearlupdate.js` to see each other.

If you add a function that needs testing, add it to the relevant `module.exports` block — `goToNextHilightedNode` and `scrollToWord`, for instance, are not currently exported.

`jest.setup.js` provides the `jest-chrome` globals, a `setImmediate` shim, and a mock of the CSS Custom Highlight API (`CSS.highlights` / `Highlight`) in preparation for [Word Finding & Highlighting Engine Upgrade](highlighting-engine-upgrade.md).

---

## 3. Suite Inventory

### Highlighting engine

| Suite | Covers |
| --- | --- |
| `pearlscript.test.js` | `normalizeWords` regex escaping; `getWords` parsing including Unicode, CJK, and numerics; `hiliteElement` wrapping and multi-match-per-text-node; `unhighlite` restoring the DOM to a single normalised text node; accented-character matching; tier-agnostic highlight counting via `getActiveHighlightsCount()` |
| `highlight_root_causes.test.js` | Empty and whitespace-only keyword arrays must not match or loop; the `onMessage` listener must highlight when `toggled` is omitted |
| `highlight_bugs.test.js` | `getWords(null/undefined)` does not throw; `getKey` survives an empty or undefined URL; `loadAllPearls` never emits `undefined` |
| `highlight_regression.test.js` | Adding a page keyword saves under the page URL key *and* dispatches a `hilight` message containing it |
| `live_update.test.js` | Editing keywords re-highlights a live DOM without a page reload, in both directions (add and remove); `toggled` accepts `true` and `"true"` |
| `css_isolation_and_formatting.test.js` | **Guard rail**: `pearlsstyle.css` must not contain `html, body`, `width: 600px`, or a universal selector, because it is injected into every page the user visits. Also covers `loadAllPearls` string hygiene and `unhighlite` not disturbing sibling elements |

### Storage

| Suite | Covers |
| --- | --- |
| `pearlstorage.test.js` | `loadValue`/`saveValue` happy paths and `chrome.runtime.lastError` handling; `migrateV3` success and failure; all four backup/restore helpers |
| `pearlstorage_array.test.js` | `loadPearlsArray` string→array conversion and whitespace handling; `savePearlsArray` serialisation; `saveTagColors`/`loadTagColors` round-trip (note: those two helpers have no production caller — see BUG-13) |

### Popup

| Suite | Covers |
| --- | --- |
| `popup.test.js` | `turnOnOff` sends `toggled: true` to the active tab when switching on |
| `popup_tags.test.js` | `addTag` persists and renders; tab switching changes scope and re-renders; the settings drawer toggles its `open` class |
| `popup_layout.test.js` | Popup is 600px wide with no horizontal overflow; containers start flush at `left: 0`; textareas do not overflow their box |
| `tag_colors_counts_compact.test.js` | `setFoundPearls` applies colours and counts to chips; `setCompactMode(true)` hides the header, tab bar, and editor and relabels the button; `myMovePage` collapses the popup |
| `navigation_and_tab_counts.test.js` | Per-scope tab badges aggregate match counts; clicking a chip sends `scrollToWord` and updates `#pos`; `movePage` formats `word (pos/total)` |

### End-to-end

| Suite | Covers |
| --- | --- |
| `e2e.test.js` | Launches Chrome with `--load-extension`, seeds storage through the service worker, navigates to a fixture, and asserts keywords are highlighted |

> ⚠️ **`e2e.test.js` is currently ineffective.** It points `--load-extension` at the repository root, which has no `manifest.json` — the manifest is in `pearls/`. The extension never loads. See BUG-10 in [Bug Fixing Plan](bug-fixing-plan.md). Do not treat a green E2E run as evidence until that is fixed.

`__tests__/test_page.html` is a fixture, not a suite.

---

## 4. Running the Tests

```bash
npm test                                    # everything, including Puppeteer
npx jest __tests__/pearlscript.test.js      # one suite
npx jest highlight                          # all suites matching a pattern
npx jest --watch                            # re-run on change
```

`npm test` runs the E2E suite too, which downloads and launches Chrome — noticeably slower and network-dependent on a cold cache. For a fast inner loop:

```bash
npx jest --testPathIgnorePatterns e2e
```

### A caveat about `testMatch`

`jest.config.js` uses `testMatch: ['**/__tests__/**/*.[jt]s?(x)', …]`, which treats **every** `.js` file under `__tests__/` as a suite — not only `*.test.js`. A shared helper module dropped in that directory will be executed as a test file and fail with "Your test suite must contain at least one test." Put helpers in a subdirectory and add it to `testPathIgnorePatterns`, or narrow the pattern to `*.test.js`.

---

## 5. Adding New Tests

- Regex or matching changes in `pearlscript.js` → `pearlscript.test.js`, or `highlight_root_causes.test.js` for edge cases that previously caused hangs or empty matches.
- Storage key or schema changes → `pearlstorage.test.js`, plus `pearlstorage_array.test.js` for the array-shaped helpers.
- Popup interactions → `popup_tags.test.js`, or `navigation_and_tab_counts.test.js` when the content script is involved.
- Messaging protocol or manifest changes → `e2e.test.js`.
- **Bug fixes** → a regression test named after the defect, per §4 of [Bug Fixing Plan](bug-fixing-plan.md).

Expose any newly tested function through the `module.exports` block at the bottom of its source file, keeping the `typeof module !== 'undefined'` guard so the file still loads in the browser.

---

## 6. Known Gaps

Worth knowing before trusting a green run:

1. **The E2E suite does not load the extension** (BUG-10) — the entire browser layer is effectively uncovered.
2. **No layout, ordering, or scroll coverage.** jsdom geometry is all zeros, so `findPosXY`, the reading-order sort, and every scroll call are untested. This is the largest blind spot, and it is exactly what [Word Finding & Highlighting Engine Upgrade](highlighting-engine-upgrade.md) Work Package 4 rewrites.
3. **No SPA / virtual-DOM tests.** Nothing verifies behaviour when a framework re-renders over injected highlight wrappers — the central motivation for [the engine rewrite](highlighting-engine-upgrade.md).
4. **No multi-tab or concurrency tests**, which is why BUG-07 (the shared mutable URL global) went unnoticed.
5. **No iframe coverage.** The `window.frames` loop in `hilightWords` is untested.
6. **`CSS.highlights` is never cleared between tests.** Harmless while the registry stays empty, but it will leak state across tests the moment Tier 1 lands. Add `CSS.highlights.clear()` to the relevant `beforeEach`.
7. **Migration is only tested at the unit level.** The offscreen-document round trip has no integration coverage.
