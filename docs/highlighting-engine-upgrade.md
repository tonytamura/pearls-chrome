# Word Finding & Highlighting Engine Upgrade

> **Status: Work Package 1 is already complete; Work Packages 2–5 are not started.** The `CSS.highlights` mock is in `jest.setup.js`, and `__tests__/pearlscript.test.js` already contains `getActiveHighlightsCount()`, the multi-match test, the DOM-integrity test, and the Tier-2 fallback test. The engine itself is untouched.<br><br>**This plan was originally written against a pre-UI-upgrade snapshot of `pearlscript.js` and has been corrected.** Three things changed in the revision: the line references were stale by roughly 50 lines and have been replaced with symbol names; the plan did not account for `scrollToWord` and `wordCounts`, which the UI upgrade added and which depend on highlights being DOM elements (now Work Package 3.5); and the proposed `::highlight()` styling used properties the specification does not support.<br><br>**Sequencing**: land the P0/P1 items in [Bug Fixing Plan](bug-fixing-plan.md) first. BUG-01 and BUG-09 rewrite the same navigation functions this plan rewrites again, and fixing them first means the rewrite starts from correct behaviour instead of preserving a bug.

## 1. Executive Summary & Vision

This document details the architectural plan to upgrade the keyword finding and highlighting engine in the **Pearls Chrome Extension**.

The current implementation in `pearlscript.js` relies on a legacy 2010s approach (manual DOM text node recursion, DOM splitting via `node.splitText()`, deprecated `<font>` tag injection, and synchronous offset-parent layout sorting).

### Target Architecture: Dual-Tier Highlighting Engine

To achieve maximum performance, 100% SPA compatibility, and universal browser support, we propose a **Dual-Tier Highlighting Engine**:

1. **Tier 1 (Primary - Modern Browsers)**: **Native CSS Custom Highlight API** (`CSS.highlights` + `Range`).
   - **Zero DOM Mutation**: Does not insert or alter any DOM nodes. Completely safe for React, Vue, Angular, Svelte, and Web Components.
   - **Native Engine Speed**: Styled via CSS `::highlight()` pseudo-elements inside the browser's native paint pipeline.
   - **Instant Cleanup**: `CSS.highlights.clear()` instantly clears highlights without layout reflows.
2. **Tier 2 (Fallback)**: **Native `TreeWalker` + Semantic `<mark>` Tags**.
   - Activated when `CSS.highlights` is unavailable.
   - Replaces manual DOM recursion with native `document.createTreeWalker()`.
   - Replaces deprecated `<font>` tags with HTML5 semantic `<mark class="pearl-hilighted-word">` tags.
   - Cleans up cleanly via `element.replaceWith(...element.childNodes)` and `parentNode.normalize()`.

### Is Tier 2 worth building? — decide before starting WP3

The original rationale for Tier 2 was "older browsers and the Jest JSDOM environment". Both halves are weaker than they look:

- **Browser support is not actually a concern.** Manifest V3 requires Chrome 88+, and `CSS.highlights` shipped in Chrome 105. The exposure is the narrow band of users on Chrome 88–104, which for a Chrome-only extension is small and shrinking.
- **JSDOM is not a user.** Building and maintaining a second production highlighting engine so that a test runner has something to exercise is the tail wagging the dog — especially since WP1 already added a `CSS.highlights` mock, and JSDOM returns `0` from `getBoundingClientRect()` regardless, so Tier 2 still cannot exercise the sorting or scrolling logic.

Two engines means every future change is written, tested, and debugged twice, permanently.

**Recommended**: build Tier 1 only, keep the existing `<font>`-based path untouched as the fallback behind a capability check, and delete it once telemetry or time makes Chrome \<105 irrelevant. If Tier 2 *is* built, treat the `<mark>` rewrite as a replacement for the legacy path, not a third code path.

The rest of this plan assumes both tiers are built, so that the option remains open. Where a task applies only to Tier 2 it is marked as such.

---

## 2. Detailed Breakdown of Required Code Changes

```javascript
┌────────────────────────────────────────────────────────────────────────┐
│                           pearlscript.js Entry Point                        │
│                                                                             │
│                   Is `CSS.highlights` supported in window?                  │
│                                 /          \                                │
│                                /            \                               │
│                             (YES)           (NO)                            │
│                              /                \                             │
│                             v                  v                            │
│                  ┌─────────────────┐  ┌─────────────────┐                 │
│                  │ Tier 1: CSS      │  │ Tier 2:          │                 │
│                  │ Highlight API    │  │ TreeWalker +     │                 │
│                  │ (No DOM mutation)│  │ <mark> Tags      │                 │
│                  └─────────────────┘  └─────────────────┘                 │
└────────────────────────────────────────────────────────────────────────┘
```

### 2.1. File 1: `pearls/pearlscript.js`

> **Line references below have been replaced with symbol names.** The original numbers were taken from a pre-UI-upgrade file and no longer point at the right code. Locate functions by name; the file will move again as fixes land.

#### Changes to Text Traversal & Discovery

- Replace the custom recursive `walkElements()` with native `document.createTreeWalker`:

```javascript
function createPageTreeWalker(root) {
  const skipre = /^(script|style|textarea|option|noscript|iframe)/i;
  return root.ownerDocument.createTreeWalker(
    root,
    NodeFilter.SHOW_TEXT,
    {
      acceptNode: function(node) {
        if (node.parentNode && skipre.test(node.parentNode.tagName)) {
          return NodeFilter.FILTER_REJECT;
        }
        if (node.parentNode && node.parentNode.classList && 
            node.parentNode.classList.contains('pearl-hilighted-word')) {
          return NodeFilter.FILTER_REJECT;
        }
        return NodeFilter.FILTER_ACCEPT;
      }
    }
  );
}
```

#### Changes to Tier 1 Highlighting (`CSS.highlights`)

- Build DOM `Range` objects for every match found in text nodes:

```javascript
const range = new Range();
range.setStart(node, match.index);
range.setEnd(node, match.index + match[0].length);
```

- Register ranges into `CSS.highlights` categorized by palette color index:

```javascript
// Group ranges by palette index
const highlightGroup = new Highlight(...rangesForColor);
CSS.highlights.set(`pearl-color-${colorIndex}`, highlightGroup);
```

#### Changes to Tier 2 Fallback Highlighting (`<mark>` Tags)

- Replace `ownerDocument.createElement('FONT')` with `ownerDocument.createElement('mark')`.
- Assign CSS class `'pearl-hilighted-word'` and data attribute `data-pearl-color-idx`.
- Support multiple matches in a single text node by iterating through match indices in reverse (from right to left) to preserve character offset validity during `splitText()`.

#### Changes to Unhighlighting (`unhighlite()`)

- **Tier 1**: Call `CSS.highlights.clear()`.
- **Tier 2**: For `<mark>` elements:

```javascript
const parent = markNode.parentNode;
markNode.replaceWith(...markNode.childNodes);
if (parent) parent.normalize(); // Merges fragmented text nodes back into a single text node
```

#### Changes to Navigation & Layout Sorting (`findPosXY()` & `goToNextHilightedNode()`)

- Replace manual `offsetParent` loop with standard `Element.getBoundingClientRect()` or `Range.getBoundingClientRect()`:

```javascript
function getNodeBoundingRect(highlightTarget) {
  if (highlightTarget instanceof Range) {
    return highlightTarget.getBoundingClientRect();
  }
  return highlightTarget.getBoundingClientRect();
}
```

- Batch calculate layout coordinates before sorting to eliminate $`O(N \log N)`$ reflow thrashing:

```javascript
// Pre-calculate positions to avoid layout thrashing during sort
const nodePositions = hilightedNodes.map(item => {
  const rect = getNodeBoundingRect(item);
  return {
    target: item,
    x: rect.left + window.scrollX,
    y: rect.top + window.scrollY
  };
});

nodePositions.sort((a, b) => a.y === b.y ? a.x - b.x : a.y - b.y);
```

- Replace legacy `window.scroll(x, y)` with `window.scrollTo({ top: pos.y - 100, behavior: 'smooth' })`.

---

### 2.2. File 2: `pearls/pearlsstyle.css`

> ⚠️ **Correction to the original plan.** `::highlight()` supports only a small, fixed set of properties: `color`, `background-color`, `text-decoration` (and its longhands), `text-shadow`, `-webkit-text-stroke`, and `text-underline-offset`/`-position`. Everything else — `outline`, `font-weight`, `border`, `padding`, `border-radius`, and any box or layout property — is **ignored**. The original spec styled the current-match indicator with `outline` and `font-weight`, neither of which would have rendered.<br><br>This matters because the current-match indicator is central to Next/Prev navigation: with no DOM element to decorate, there is nowhere to hang an outline. The options are below; **pick one before starting WP2**, because WP3 and WP4 both depend on the answer.

- Palette highlights — supported properties only:

```css
::highlight(pearl-color-0) { background-color: #FF6; color: black; }
::highlight(pearl-color-1) { background-color: #A0FFFF; color: black; }
::highlight(pearl-color-2) { background-color: #9F9; color: black; }
::highlight(pearl-color-3) { background-color: #F99; color: black; }
::highlight(pearl-color-4) { background-color: #F6F; color: black; }
::highlight(pearl-color-5) { background-color: #800; color: white; }
::highlight(pearl-color-6) { background-color: #0A0; color: white; }
::highlight(pearl-color-7) { background-color: #886800; color: white; }
::highlight(pearl-color-8) { background-color: #004699; color: white; }
::highlight(pearl-color-9) { background-color: #909; color: white; }
```

- **Current-match indicator — choose an approach:**
  **(a) Colour inversion only** *(recommended: simplest, purely Tier 1)*

```css
::highlight(pearl-current-highlight) {
  background-color: #00FF00;
  color: black;
  text-shadow: 0 0 1px rgba(0, 0, 0, 0.6);   /* supported; substitutes for bold */
}
```

Registration order matters: overlapping highlights are resolved by the registry's insertion order, so `pearl-current-highlight` must be `set()` **after** the palette entries to paint over them. Re-registering it on each Next/Prev is cheap.

**(b) A single floating overlay element** — keep the page DOM clean by absolutely positioning one `<div>` (in the content script, appended to `<body>`) over `range.getBoundingClientRect()`. This gives real outlines, animation, and the `pearl-scroll-focus` pulse that [UI & UX Upgrade Plan](ui-ux-upgrade-plan.md) Tier 2 asks for, at the cost of repositioning on scroll and resize. One element for the whole page, not one per match.

**(c) Wrap only the current match in a real element** — hybrid: Tier 1 for all matches, a single `<mark>` for the active one. Reintroduces DOM mutation exactly where SPA re-renders are most likely to be noticed. Not recommended.

- Tier 2 fallback styling (only if Tier 2 is built):

```css
mark.pearl-hilighted-word {
  padding: 0;
  margin: 0;
  border-radius: 2px;
  background-color: transparent;   /* the UA default yellow must not win */
  color: inherit;
}
```

> **CSS isolation constraint**: `pearlsstyle.css` is injected into every page the user visits. `::highlight()` rules are safely namespaced, but the `mark` rule is not — scope it with the class as shown, never bare `mark`, or the extension will restyle every page's own `<mark>` elements. `__tests__/css_isolation_and_formatting.test.js` guards this file; extend it with an assertion that no unscoped element selectors are introduced.

---

## 3. Extensive Analysis of Test Suite Weak Points & Risk Matrix

Before executing this architectural change, we conducted an audit of the current test suite (`__tests__/pearlscript.test.js` and `__tests__/e2e.test.js`).

> **Most of this matrix has been addressed** — the `<font>` assertions were replaced with `getActiveHighlightsCount()`, and the multi-match, DOM-integrity, and fallback tests now exist. The matrix is retained as the record of *why* those tests were written. Three risks below remain open, and two new ones were found during the audit:<br><br> *Still open — no SPA/virtual-DOM reactivity tests; no layout or scroll coverage (JSDOM returns `0` for all geometry); the E2E suite cannot currently load the extension at all (BUG-10 — it points `--load-extension` at the repo root, which has no manifest).*  **New** — `__tests__/pearlscript.test.js` never clears `CSS.highlights` between tests. That is harmless today because nothing populates the registry, but the moment Tier 1 lands, ranges will leak across tests and counts will be wrong. Add `CSS.highlights.clear()` to the `beforeEach` as part of WP1's completion.  *New — the "forces Tier 2 fallback" test deletes `window.CSS.highlights` at test time. That only works if the engine checks for support per call*; see the correction to WP3 task 1.

### Vulnerability Matrix of Existing Tests

| Test File | Line # | Existing Test Assertion | Upgrade Failure Impact | Root Cause & Weakness |
| --- | --- | --- | --- | --- |
| `pearlscript.test.js` | L82 | `document.querySelectorAll('font.pearl-hilighted-word')` | 💥 **HIGH BREAKAGE RISK** | Test explicitly asserts `font` tags. In Tier 1, zero HTML tags are injected; in Tier 2, `<mark>` is used. |
| `pearlscript.test.js` | L112 | `document.querySelectorAll('font.pearl-hilighted-word')` | 💥 **HIGH BREAKAGE RISK** | Asserts that unhighlighting removes `font` elements specifically. |
| `e2e.test.js` | L77 | `document.querySelectorAll('font.pearl-hilighted-word')` | 💥 **HIGH BREAKAGE RISK** | E2E browser test explicitly checks DOM for `<font>` tags. |
| `pearlscript.test.js` | N/A | **JSDOM Environment Limitations** | ⚠️ **MEDIUM RISK** | JSDOM (Jest) does NOT implement `window.CSS.highlights` or `Range.getClientRects()`. Running JSDOM without polyfills or mocks will crash or force fallback. |
| Entire Suite | N/A | **Zero SPA / Virtual DOM Reactivity Tests** | ⚠️ **UNTESTED RISK** | Suite has no tests for React/Vue state changes or text node splitting under framework re-renders. |
| Entire Suite | N/A | **Single Match per Node Constraint** | ⚠️ **UNTESTED RISK** | Existing tests only check 1 keyword instance per text node (`"apple in it"`). Multiple matches in one node (`"apple apple"`) are untested. |
| Entire Suite | N/A | **Layout Thrashing & Smooth Scroll** | ⚠️ **UNTESTED RISK** | JSDOM returns `0` for `offsetLeft`/`offsetTop`, so layout calculation logic is completely untested in Jest. |

---

## 4. Test Suite Upgrade Strategy

To validate this drastic architectural shift without introducing regressions, the test suite must be upgraded **prior to or alongside** the implementation.

### Step 1: Mocking `CSS.highlights` in JSDOM (`jest.setup.js`) — ✅ done

Add a clean JSDOM mock for the CSS Custom Highlight API so unit tests in Jest can exercise Tier 1 logic. The version in `jest.setup.js` also assigns `global.CSS` and `global.Highlight`, which the snippet below omits but which the tests require:

```javascript
// jest.setup.js
if (typeof window !== 'undefined' && !window.CSS) {
  window.CSS = {};
}

if (typeof window !== 'undefined' && !window.CSS.highlights) {
  class MockHighlight extends Set {
    constructor(...ranges) {
      super(ranges);
    }
  }
  class MockHighlightRegistry extends Map {}
  window.CSS.highlights = new MockHighlightRegistry();
  window.Highlight = MockHighlight;
}
```

### Step 2: Abstracting Highlight Verification in Tests — ✅ done in `pearlscript.test.js`, ❌ still needed in `e2e.test.js`

Update `__tests__/pearlscript.test.js` and `__tests__/e2e.test.js` to query highlights generically regardless of tier:

```javascript
function getActiveHighlightsCount() {
  if (typeof CSS !== 'undefined' && CSS.highlights && CSS.highlights.size > 0) {
    let totalRanges = 0;
    for (const [key, highlight] of CSS.highlights.entries()) {
      totalRanges += highlight.size;
    }
    return totalRanges;
  }
  // Fallback to DOM elements (mark or font)
  return document.querySelectorAll('.pearl-hilighted-word').length;
}
```

### Step 3: New Comprehensive Test Cases to Add — ✅ cases 1–3 exist; ❌ case 4 does not

#### 1. Multiple Matches per Single Text Node Test

```javascript
test('hiliteElement highlights multiple occurrences in a single text node', () => {
  document.body.innerHTML = '<p id="test">apple and apple and another apple</p>';
  hiliteElement(document.body, ['apple']);
  expect(getHighlightedCount()).toBe(3);
});
```

#### 2. DOM Integrity & Node Normalization Test

```javascript
test('unhighlite restores DOM text nodes back to single uninterrupted text node', () => {
  const p = document.getElementById('p1');
  const originalNodeCount = p.childNodes.length;
  
  hiliteElement(document.body, ['apple']);
  unhighlite();
  
  expect(p.childNodes.length).toBe(originalNodeCount);
  expect(p.childNodes[0].nodeType).toBe(Node.TEXT_NODE);
  expect(p.textContent).toBe('This is a simple test paragraph with the word apple in it.');
});
```

#### 3. Tier 1 vs Tier 2 Fallback Execution Test

```javascript
test('forces Tier 2 fallback when CSS.highlights is undefined', () => {
  const originalHighlights = window.CSS.highlights;
  delete window.CSS.highlights;
  
  hiliteElement(document.body, ['apple']);
  const markTags = document.querySelectorAll('mark.pearl-hilighted-word');
  expect(markTags.length).toBe(2);
  
  window.CSS.highlights = originalHighlights; // restore
});
```

#### 4. React / Virtual DOM Mutation Safety Test

```javascript
test('simulates React re-render after unhighlighting without node reference errors', () => {
  const container = document.createElement('div');
  const textNode = document.createTextNode('Interactive state text with apple.');
  container.appendChild(textNode);
  document.body.appendChild(container);
  
  hiliteElement(container, ['apple']);
  unhighlite();
  
  // React holding reference to container child
  expect(() => {
    container.removeChild(container.firstChild);
  }).not.toThrow();
});
```

---

## 5. Verification Plan & Execution Roadmap

### Automated Tests

Run unit and E2E suites via terminal:

```bash
# 1. Run unit tests
npx jest __tests__/pearlscript.test.js

# 2. Run all storage & popup layout tests
npm test

# 3. Run Puppeteer E2E tests in real Chrome instance
npx jest __tests__/e2e.test.js
```

> The E2E suite currently loads the extension from the repository root, which contains no `manifest.json`, so it does not exercise the extension at all (BUG-10). Fix that before treating a green E2E run as evidence of anything.

### Manual Verification Steps

1. **Load Extension in Chrome Developer Mode**:
   - Open `chrome://extensions`, enable Developer Mode, click "Load unpacked", and select the `pearls/` directory of this repository.
2. **Test Modern Webpages**:
   - Navigate to Wikipedia, GitHub, and a React application (e.g. Twitter/X or Reddit).
   - Enter keywords (e.g. `wiki, article, code`).
   - Inspect DOM elements using Chrome DevTools (`F12`). Verify that **no `<font>` or `<span>` tags** are added to the DOM when Tier 1 (`CSS.highlights`) is active.
   - Verify that text background highlighting appears visually with distinct palette colors.
   - Click Next/Prev navigation buttons in the extension popup and verify smooth scrolling to highlighted keywords.
   - Click a tag chip and verify it still cycles through that keyword's matches, and that chip counts and colours are still populated (WP3.5).
   - Verify the current match is visually distinguishable from the others using whichever §2.2 approach was chosen.
3. **Verify Toggle & State Persistence**:
   - Toggle extension OFF: Verify highlights clear instantly.
   - Toggle extension ON: Verify highlights render cleanly without duplicating text.

---

## 6. Work Packages for Developer Delegation

This section organizes the implementation tasks into self-contained **Work Packages (WPs)**. Each package contains logically grouped tasks, file targets, dependencies, and acceptance criteria so it can be delegated to another engineer or AI assistant.

```javascript
┌────────────────────────────────────────────────────────────────────────┐
│                             DELEGATION ROADMAP                              │
│                                                                             │
│   ┌──────────────────────────────┐    ┌─────────────────────────────┐   │
│   │ Work Package 1: ✅ done         │───>│ Work Package 2:               │   │
│   │ Test Harness & Mocks           │    │ CSS Stylesheet & Palettes     │   │
│   └────────────────────────────────┘    └──────────────────────────────┘   │
│                   │                                     │                   │
│                   ▼                                     ▼                   │
│   ┌────────────────────────────────────────────────────────────────┐   │
│   │ Work Package 3: Core Highlighting Engine Refactoring                │   │
│   │ (pearlscript.js - Tier 1 CSS.highlights & Tier 2 TreeWalker)        │   │
│   └────────────────────────────────────────────────────────────────┘   │
│                                   │                                         │
│                                   ▼                                         │
│   ┌────────────────────────────────────────────────────────────────┐   │
│   │ Work Package 3.5: Preserve the Popup-Facing Contract                │   │
│   │ (scrollToWord, wordCounts, wordsColors)                             │   │
│   └────────────────────────────────────────────────────────────────┘   │
│                                   │                                         │
│                                   ▼                                         │
│   ┌────────────────────────────────────────────────────────────────┐   │
│   │ Work Package 4: Scroll Navigation & Layout Performance Optimization  │   │
│   └────────────────────────────────────────────────────────────────┘   │
│                                   │                                         │
│                                   ▼                                         │
│   ┌────────────────────────────────────────────────────────────────┐   │
│   │ Work Package 5: Integration Testing & Final Verification            │   │
│   └────────────────────────────────────────────────────────────────┘   │
└────────────────────────────────────────────────────────────────────────┘
```

---

### 📦 Work Package 1: Test Suite Preparation & Mock Setup (Prerequisites) — ✅ substantially complete

> **Goal**: Update test infrastructure so existing and new tests pass seamlessly regardless of whether highlights use `<font>`, `<mark>`, or `CSS.highlights`.<br><br>**Remaining**: task 3 (`e2e.test.js` still asserts on DOM tags and cannot load the extension — fix BUG-10 first), plus `CSS.highlights.clear()` in the `beforeEach` of `pearlscript.test.js` and the React re-render test from §4 Step 3 case 4.

- **Assigned Files**:
  - `jest.setup.js`
  - `__tests__/pearlscript.test.js`
  - `__tests__/e2e.test.js`
- **Tasks**:
  1. Add JSDOM polyfill/mock for `window.CSS.highlights` and `window.Highlight` to `jest.setup.js`.
  2. In `__tests__/pearlscript.test.js`, replace hardcoded `document.querySelectorAll('font.pearl-hilighted-word')` with an abstract helper function `getActiveHighlightsCount()` that checks `CSS.highlights` or DOM tags.
  3. In `__tests__/e2e.test.js`, update the evaluation assertion to check highlight state generically.
  4. Add unit test assertions for:
     - Multi-match text node (`"apple and apple"`).
     - Text node integrity & `parentNode.normalize()` after `unhighlite()`.
     - Fallback execution when `window.CSS.highlights` is `undefined`.
- **Acceptance Criteria**:
  - Running `npm test` executes cleanly without throwing undefined errors on `window.CSS.highlights`.

---

### 📦 Work Package 2: CSS Stylesheet & Palette Rules

> **Goal**: Define modern CSS pseudo-element styles for Tier 1 and semantic fallback styles for Tier 2.

- **Assigned Files**:
  - `pearls/pearlsstyle.css`
- **Tasks**:
  1. Define 10 `::highlight(pearl-color-0)` through `::highlight(pearl-color-9)` pseudo-element CSS selectors matching the extension palette in `pearlscript.js`.
  2. Define `::highlight(pearl-current-highlight)` selector for active item border/outline during scroll navigation.
  3. Add standard `<mark.pearl-hilighted-word>` styling (`padding: 0; margin: 0; border-radius: 2px;`) for Tier 2 fallback.
- **Acceptance Criteria**:
  - CSS file compiles cleanly and contains valid CSS Custom Highlight pseudo-elements.

---

### 📦 Work Package 3: Core Engine Refactoring (`pearlscript.js`)

> **Goal**: Replace legacy recursive text traversal and DOM-splitting `<font>` tag creation with Dual-Tier Highlighting.

- **Assigned Files**:
  - `pearls/pearlscript.js`
- **Tasks**:
  1. Add feature detection as a **function, not a module-level constant**:

```javascript
function supportsCSSHighlights() {
  return typeof CSS !== 'undefined' && !!CSS.highlights && typeof Highlight !== 'undefined';
}
```

⚠️ **Correction**: the original plan used `const supportsCSSHighlights = … window.CSS.highlights;`, evaluated once when the content script loads. The existing test "forces Tier 2 fallback when CSS.highlights is undefined" deletes the property *after* load, so a captured constant would never switch tiers and the test would silently assert nothing. A per-call check also survives a page that deletes the API after the script loads.

1. Replace the `walkElements()` recursion with native `document.createTreeWalker(root, NodeFilter.SHOW_TEXT, filter)`.
2. **Implement Tier 1 (`CSS.highlights`)**:
   - Gather character offset matches into DOM `Range` objects.
   - Add ranges to `CSS.highlights.set('pearl-color-X', new Highlight(...ranges))`.
3. **Implement Tier 2 (`<mark>`)**:
   - Replace `createElement('FONT')` with `createElement('mark')`.
   - Process text node matches in reverse order (right to left) to maintain valid indices during node splitting.
4. **Implement Refactored `unhighlite()`**:
   - Tier 1: Call `CSS.highlights.clear()`.
   - Tier 2: Call `markNode.replaceWith(...markNode.childNodes)` and `parentNode.normalize()`.

- **Acceptance Criteria**:
  - `npx jest __tests__/pearlscript.test.js` passes 100%.
  - Both tiers produce identical `{total}` and `wordCounts` values for the same input.

---

### 📦 Work Package 3.5: Preserve the Popup-Facing Contract (added in revision)

> **Goal**: Keep the features the UI upgrade shipped working once highlights stop being DOM elements. **The original plan omitted this entirely** and would have broken the popup.

The popup depends on three things that assume `hilightedNodes` holds DOM elements:

| Feature | Current dependency | Where |
| --- | --- | --- |
| Click-a-chip to jump to a keyword | `node.textContent.toLowerCase() === word` filter | `scrollToWord()` |
| Per-chip match counts | `wordCounts[val]++` at element-creation time | `paintPearlFound()` |
| Per-chip colours | `wordsColorsStr` built from `wordsColors` after the pass | `hilightWords()` |
| Restyling the previous current match | `currentNode.style.color/background` | `goToNext/PrevHilightedNode()` |

- **Assigned Files**: `pearls/pearlscript.js`, and `pearls/popup.js` only if the message contract changes (it should not).
- **Tasks**:
  1. Introduce a single internal match record so both tiers share one shape, and make `hilightedNodes` an array of these instead of raw elements:

```javascript
// { word, colorIndex, range, element }  — element is null in Tier 1
```

1. Rewrite `scrollToWord()` to filter on the stored `word` rather than reading `textContent`. This is more correct than today even in Tier 2: it stops depending on the rendered text and works for case-insensitive and partial matches.
2. Keep `wordCounts` accumulating per matched string as matches are discovered — it is independent of how they are painted, so it needs no tier-specific code.
3. Replace inline-style restyling of the current match with the mechanism chosen in §2.2 (re-registering `pearl-current-highlight` for Tier 1; class swap for Tier 2).
4. Leave the `chrome.runtime.onMessage` response shapes **unchanged** — `{total}`, `{word, pos, total}`, `{word, pos, totalWordMatches, globalPos, total}`, `{wordsColors, wordCounts}`. The popup, its tests, and the badge logic all depend on them.

- **Acceptance Criteria**:
  - `__tests__/navigation_and_tab_counts.test.js` and `__tests__/tag_colors_counts_compact.test.js` pass unchanged.
  - Clicking a tag chip still cycles that keyword's matches; chip counts and colours still populate.

---

### 📦 Work Package 4: Scroll Navigation & Layout Performance Optimization

> **Goal**: Fix layout thrashing during sorting and modernise scroll behavior.

- **Assigned Files**:
  - `pearls/pearlscript.js`
- **Tasks**:
  1. Replace the custom `offsetParent` loop in `findPosXY()` with `Range.getBoundingClientRect()` (Tier 1) or `Element.getBoundingClientRect()` (Tier 2).
  2. Pre-calculate layout positions in a single pass (`map()`) before calling `Array.sort()` in `hilightWords()`, avoiding $`O(N \log N)`$ layout thrashing. Today `findPosXY` is called **twice per comparison**, so a page with many matches walks the offset chain thousands of times.
  3. Unify the two scroll mechanisms. Next/Prev currently use `window.scroll(x, y)` — an instant jump that puts the match at the very top of the viewport, under any sticky header — while `scrollToWord()` uses `scrollIntoView({behavior: 'smooth', block: 'center'})`. Standardise on `scrollIntoView` with `block: 'center'` so all three controls behave identically. For Tier 1, where there is no element, use `range.startContainer.parentElement.scrollIntoView(...)` or scroll to the range's rect.
  4. Guard against `prefers-reduced-motion` — substitute `behavior: 'auto'` when the user has asked for reduced motion.
- **Acceptance Criteria**:
  - Clicking Next/Previous highlight correctly updates the active target and scrolls smoothly.
  - Next, Previous, and tag-chip clicks all position a match the same way.
  - Sorting a page with 500+ matches performs one geometry read per match, not one per comparison.

> **Prerequisite**: apply BUG-01 and BUG-09 from [Bug Fixing Plan](bug-fixing-plan.md) before starting. They correct the `currentPos` cursor and remove unreachable branches in exactly these functions; rewriting first would carry the bug forward into new code.

---

### 📦 Work Package 5: Final Validation & Integration Testing

> **Goal**: Execute full test suite and verify end-to-end functionality in a real browser instance.

- **Assigned Files**:
  - Entire repository
- **Tasks**:
  1. Run `npm test` to verify unit and layout test suites pass.
  2. Run `npx jest __tests__/e2e.test.js` to verify Puppeteer browser execution.
  3. Load unpacked extension in Chrome browser, navigate to Wikipedia and GitHub, and verify:
     - No `<font>` or `<span>` tags inserted into DOM on Chrome 105+ (Tier 1 active).
     - Palette colors display correctly.
     - Extension toggle ON/OFF works instantly.
- **Acceptance Criteria**:
  - All automated tests pass — 14 suites as of this revision, not the 5 originally cited. See [Testing Guide](testing-guide.md) for the current inventory.
  - Manual browser verification confirms zero DOM node insertion in Chrome when Tier 1 is active.
  - `__tests__/e2e.test.js` actually loads the extension (requires BUG-10) and its highlight assertion is tier-agnostic.
