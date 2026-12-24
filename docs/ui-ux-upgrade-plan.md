# UI & UX Upgrade Plan

> **Status: reverted — none of this is in the product.** The work was built in the working tree but never committed, and on 19 September 2026 it was rolled back: `popup.html`, `popup.js` and `pearlupdate.js` were restored to their `1.0.9.4` state and `popup.css` was deleted. The popup users see today is the pre-upgrade one. A few engine-side additions were deliberately kept and are now unreachable — §1.1 lists them. Section 1.1 below is the authoritative status list — the tier descriptions that follow are the *original* specification and have been annotated, not rewritten. **Every ✅/⚠️/❌ annotation below describes the reverted build, not the current tree.**<br><br>Defects introduced or left behind by this work are tracked in [Bug Fixing Plan](bug-fixing-plan.md). The delivered architecture is described in [System Design](system-design.md).

## 1. Executive Summary & Overview

This document presents the technical architecture, UI/UX design specification, and step-by-step implementation plan for modernizing the **Pearls Chrome Extension** interface.

The current user interface in `popup.html` relies on plain HTML textareas for three keyword scopes (**Page**, **Domain**, **Global**), basic `<input type="button">` controls with inline styles, and unformatted comma-separated text lists.

### Objectives & Core Principles

1. **Interactive Tag Chips**: Replace error-prone, comma-separated `<textarea>` input fields with dynamic tag chips that support single-click deletion, drag/move actions between scopes, and individual status toggles.
2. **Context-Aware Tabbed Interface**: Introduce tabbed navigation for **Page**, **Domain**, and **Global** scopes, clearly surfacing current context (e.g. active page domain `github.com` and full URL).
3. **Live Match Inspection & Jump Navigation**: Provide instant visual match counts per keyword tag on the active page and enable single-click scrolling directly to matches from the popup.
4. **Modern Design System & Dark Mode**: Implement a sleek, responsive design using CSS custom properties, system typography (`Inter` / `system-ui`), styled toggle switches, and light/dark theme support.
5. **Presets & Advanced Data Management**: Enable saved keyword list profiles ("Code Review", "Security Audit"), seamless drag-and-drop JSON backup/restore, and per-tag match flags (Exact/Partial, Case Sensitivity, Regex).
6. **Compact Navigation Mode (Preserved & Enhanced Auto-Collapse)**: Preserve the existing functionality where navigating matches (`Next`/`Previous`) collapses the popup into a minimal, non-intrusive strip (\~36px height) so it does not block the user's view of the webpage being navigated.

---

## 1.1 Implementation Status

Originally audited against the working tree at `manifest.json` version `1.0.9.4`; re-audited on 19 September 2026 after the revert.

### Built, then reverted

The table below records what the reverted build contained. None of it ships today, and none of it remains in the working tree except the engine-side items listed under *What survived the revert* below.

| Feature | Where |
| --- | --- |
| Design tokens, light/dark themes | `popup.css` (`:root`  • `prefers-color-scheme`) |
| CSS isolation — popup styles split out of the injected content stylesheet | `popup.css` vs `pearlsstyle.css`, guarded by `__tests__/css_isolation_and_formatting.test.js` |
| Scope tab bar (Global / Domain / Page) with per-scope match badges | `popup.html` `#tabBar`, `popup.js` `updateTabCounters` |
| Tag chip editor — add via `Enter`/`,`, remove via `✕` | `popup.js` `renderTags` / `addTag` / `removeTag` |
| Backward-compatible array storage helpers | `pearlstorage.js` `loadPearlsArray` / `savePearlsArray` |
| Per-keyword live match counts on chips and tabs | `pearlscript.js` `wordCounts`, `popup.js` `updateTagChipsUI` |
| Chips tinted with the colour the page actually used | `popup.js` `parseWordsColors` |
| Click-a-chip to scroll to that keyword's matches | `pearlscript.js` `scrollToWord`, `popup.js` chip click handler |
| Context-aware input placeholder naming the active domain | `popup.js` `updateInputPlaceholder` |
| Compact navigation mode with "Back to Pearls" | `popup.js` `setCompactMode` / `toggleCompactMode` |
| Settings drawer toggled by the gear icon | `popup.html` `#settingsDrawer`, `popup.js` drawer handler |

#### What survived the revert

The revert was scoped to the popup, so additions living in the engine files were left in place. All of them are currently unreachable — nothing calls them:

- `pearlstorage.js` — `loadPearlsArray` / `savePearlsArray`, still covered by `__tests__/pearlstorage_array.test.js`
- `pearlstorage.js` — `saveTagColors` / `loadTagColors`, still with no producer or consumer (BUG-13)
- `pearlscript.js` — the `wordCounts` frequency map and the `scrollToWord` RPC handler

One engine change had to be rolled back with the popup. `goToNextHilightedNode` and `goToPrevHilightedNode` had been changed to return `{word, pos, total}`, which the restored `pearlupdate.js` cannot read because it tests `response > -1` — an object fails that comparison, so the match counter would have stayed blank with no error. Both functions now return the original numeric `absolutePos()` again. The other two message contracts were unaffected: `hilight` still returns `{total}`, and `wordsColors` still returns its string, with the unused `wordCounts` key riding along harmlessly.

`pearlsstyle.css` still contains only the two highlight classes, so the CSS isolation invariant holds and `__tests__/css_isolation_and_formatting.test.js` still guards it. Popup styling has returned to the inline `<style>` block in `popup.html`, fixed 600px width and all.

The four Jest suites covering the popup UI — `popup_tags`, `tag_colors_counts_compact`, `navigation_and_tab_counts` and `highlight_regression` — were deleted with it. The remaining nine suites pass, 41 tests.

### Shipped but non-functional — resolved by the revert

Both defects below were introduced by this upgrade, and both vanished with it: the restored `popup.html` has no drop zone, and the restored `popup.js` does define `hideUnhide` and wires `helpBtn` to `toggleWarningDisplay`. BUG-03 and BUG-04 should be closed as moot in the [Bug Fixing Plan](bug-fixing-plan.md).

| Feature | Problem | Tracked as |
| --- | --- | --- |
| Drag-and-drop backup zone | `#dropZone` renders instructional text; no drop handlers exist | BUG-04 |
| `?` header button | Calls an undefined `hideUnhide` and throws | BUG-03 |

### Not implemented

| Feature | Tier | Notes |
| --- | --- | --- |
| Per-tag colour customisation | 2 | `saveTagColors`/`loadTagColors` exist and are tested, but no picker UI and `pearlscript.js` ignores stored colours (BUG-13) |
| `pearl-scroll-focus` pulse animation on jump | 2 | No such class in any stylesheet |
| Moving tags between scopes (`moveTag`) | 1 | No UI, no storage helper |
| Modern toggle switches for On/Off and Exact/Partial | 1 | Still `<input type="button">` with text values `On`/`Off` and `E`/`P` |
| Preset profiles (save/switch keyword sets) | 3 | `saveProfiles`/`loadProfiles` do not exist; `profiles`/`active_profile` keys unused |
| Per-tag match flags (exact, case, regex overrides) | 3 | Matching remains a single global mode |
| `aria-selected` / `aria-label` accessibility attributes | — | Specified in §4.1, not present in `popup.html` |

### Deviations from the specification (in the reverted build)

- **Tab order** is Global, Domain, Page — the reverse of the spec's diagram — and the default active scope on open is **Global**, not Page.
- **Tabs are inline in the header** (`.tab-bar-inline` inside `.app-header`) rather than a separate bar below it.
- **Legacy textareas were retained**, hidden, and kept in sync (`syncLegacyTextarea`) rather than removed. `savePearlsAndUpdateMatches()` still reads them but is no longer wired to any control — it is dead once the textareas go.
- **Popup width is \~600px**, not the 400px in the spec's mockups.

---

## 2. Architecture & Design Specification

### 2.1 Component Diagram & UI Modes

#### Full Management Mode (400px x 420px)

```javascript
┌────────────────────────────────────────────────────────────────────────┐
│                          Pearls Popup Window (Full)                         │
├────────────────────────────────────────────────────────────────────────┤
│  [Header Bar]                                                               │
│    • Extension Switch (On/Off)     • Exact/Partial Match Pill              │
│    • Active Domain Info            • Settings Drawer Toggle (⚙️)            │
├────────────────────────────────────────────────────────────────────────┤
│  [Scope Tab Navigation Bar]                                                 │
│    [ 📄 Page (3) ]        [ 🌐 Domain (5) ]       [ 🌍 Global (2) ]          │
├────────────────────────────────────────────────────────────────────────┤
│  [Tag Input & Keyword Manager Container]                                    │
│    • Inline Keyword Input (+ Add Button / Enter key trigger)                │
│    • Interactive Tag List (Chips with [✕] remove, match count, color dot)   │
├────────────────────────────────────────────────────────────────────────┤
│  [Active Match Toolbar & Quick Nav]                                         │
│    • Total Found Match Count Badge                                          │
│    • Match Navigator: [ < Previous ]  [ Match N of M ]  [ Next > ]          │
├────────────────────────────────────────────────────────────────────────┤
│  [Sliding Settings & Presets Drawer] (Hidden by default)                    │
│    • Preset Profiles Dropdown & Manager                                     │
│    • Backup & Restore JSON (Drag & Drop zone)                               │
└────────────────────────────────────────────────────────────────────────┘
```

#### Compact Navigation Mode (400px x 36px - Auto-Collapsed when Iterating)

```javascript
┌────────────────────────────────────────────────────────────────────────┐
│  [💎 Pearls]   [ < Prev ]   Match 3 of 12   [ Next > ]    [ 🔍 Expand ▾ ]    │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Detailed 3-Tier Upgrade Specification

### Tier 1: UX & Visual Redesign (Foundation & Core Input) — ✅ delivered, except tag moving and toggle switches

**Goal**: Overhaul the visual aesthetics, replace textareas with tag chips, add scope tab navigation, and streamline core controls.

#### Features & Changes

- **Modern CSS Design System**:
  - Create a unified palette in `pearlsstyle.css` using CSS variables (`--bg-primary`, `--card-bg`, `--accent-color`, `--text-primary`, `--border-color`, `--tag-bg`, `--tag-text`).
  - Implement standard border radii, smooth hover transitions, clean focus rings, and dark mode automatic detection via `@media (prefers-color-scheme: dark)`.
- **Tabbed Scope Navigation**:
  - Replace 3 stacked `<textarea>` blocks with a segmented tab bar:
    - **Page Pearls** (`current_url` key)
    - **Domain Pearls** (`domain_url` key)
    - **Global Pearls** (`global` key)
  - Display current context in header subtext (e.g. `Domain: github.com`).
- **Interactive Tag Chip Editor**:
  - Text input box (`Add keyword...`) with `Enter` and `,` event triggers.
  - Render keywords as interactive tag pills (`<span class="pearl-tag">word <button class="tag-remove">✕</button></span>`).
  - Instant deletion on clicking `✕`.
  - Support moving tags between scopes (e.g. right-click menu or quick scope selector badge).
- **Modern Control Switches**:
  - Replace standard browser buttons (`toggleBtn`, `exactBtn`) with modern toggle switches and styled badge controls.
- **Compact Navigation Mode (Auto-Collapse Engine)**:
  - Preserve and enhance `myMovePage()` collapse mechanism: when the user clicks **Next** / **Previous** (or uses keyboard navigation), the main keyword container (`.tag-container`) and tab bar collapse into a sleek, 36px-tall mini-strip containing `[Pearls 💎]` `[ < Prev ]` `Match N of M` `[ Next > ]` `[ 🔍 Expand ]`.
  - Clicking the `Pearls` brand pill or `Expand` button instantly smoothly expands the popup back to Full Management Mode.

---

### Tier 2: Interactive Match Inspection & Custom Color Rules — ⚠️ counts and jump-to-match delivered; custom colours not started

**Goal**: Connect popup tags to content script DOM matches for live match counting, direct jump-to-match scrolling, and customizable tag highlight colors.

#### Features & Changes

- **Per-Keyword Live Match Counting**:
  - Update `setFoundPearls()` in `popup.js` to parse per-word match frequencies returned from `pearlscript.js`.
  - Render count badges directly inside tag chips: `[ error  | 4 ]`, `[ bug  | 0 ]`.
- **Click-to-Scroll Match Navigation**:
  - Add click handler on tag chips: clicking a tag sends a `{ type: 'scrollToWord', word: 'error' }` message to the active tab content script.
  - Content script scrolls the viewport directly to the first/next occurrence of that specific keyword on the webpage with a temporary focus highlight animation.
- **Per-Tag Highlight Color Customization**:
  - Introduce a color palette popover/picker for individual tags or tag groups.
  - Store custom color choices in `chrome.storage.local` under tag color mappings (`tag_colors`).
  - `pearlscript.js` applies custom colors to `<mark>` tags or `CSS.highlights` rules.

---

### Tier 3: Preset Profiles, Settings Drawer & Advanced Rules — ❌ only the drawer shell landed

**Goal**: Implement advanced keyword list presets, an accessible settings drawer, drag-and-drop backup/restore, and granular match flags.

> The drawer opens and holds the existing Backup/Restore buttons. The drop zone is markup only (BUG-04). Presets and per-tag flags are unstarted. Before building presets, settle BUG-08 (page-key derivation) — profiles that store per-URL keyword sets will bake in whatever key scheme is current.

#### Features & Changes

- **Sliding Settings Drawer**:
  - Add a gear icon (`⚙️`) in the header that smoothly toggles a slide-down settings drawer.
  - Houses data backup, restore, profile selection, and global options without cluttering the main popup view.
- **Keyword Preset Profiles**:
  - Allow users to save current keyword collections into named presets (e.g., *"Code Review"*, *"Security Audit"*, *"Research Words"*).
  - Profile switcher dropdown allowing one-click swapping or merging of keyword sets.
- **Drag-and-Drop JSON Backup & Restore**:
  - Replace simple file input with a styled drop zone in the settings drawer.
  - Dragging a `pearls-backup.json` file over the drop zone immediately validates, previews, and imports settings with status toast alerts.
- **Advanced Per-Tag Flags**:
  - Option menu per tag allowing users to set match flags:
    - **Exact vs Partial Match** per word (overriding global setting).
    - **Case Sensitivity** toggle per word.
    - **Regex Pattern** matching flag per word.

---

## 4. File-by-File Technical Implementation Plan

### 4.1 `pearls/popup.html`

- **Structure Update**:
  - Replace existing inline `<style>` and stacked `<span>`/`<textarea>` structure with semantic HTML elements.
  - Add Top App Bar (`.app-header`), Scope Tab Bar (`.tab-bar`), Main Keyword Container (`.tag-container`), Input Control (`.tag-input-row`), Match Toolbar (`.match-toolbar`), and Settings Drawer (`.settings-drawer`).
- **Attributes & Accessibility**:
  - Add `aria-selected` attributes for tabs and `aria-label`s for interactive tags and buttons.

### 4.2 `pearls/pearlsstyle.css`

- **Design Tokens & Theme Variables**:

```css
:root {
  --bg-primary: #ffffff;
  --bg-secondary: #f4f5f7;
  --card-bg: #ffffff;
  --text-primary: #172b4d;
  --text-secondary: #5e6c84;
  --accent: #0052cc;
  --accent-hover: #0065ff;
  --border-color: #dfe1e6;
  --tag-bg: #ebecf0;
  --tag-text: #172b4d;
  --tag-border: #c1c7d0;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg-primary: #1d2125;
    --bg-secondary: #22272b;
    --card-bg: #2c333a;
    --text-primary: #b6c2cf;
    --text-secondary: #9fadbc;
    --accent: #579dff;
    --accent-hover: #85b8ff;
    --border-color: #353b43;
    --tag-bg: #333c43;
    --tag-text: #b6c2cf;
    --tag-border: #454f59;
  }
}
```

- **Component Styling**:
  - Flexbox layout for `.tab-bar` and `.tag-container`.
  - Pill chip styling for `.pearl-tag` with badge counters `.tag-count`.
  - Sliding drawer transitions for `.settings-drawer`.

### 4.3 `pearls/popup.js`

- **Tag Manager Engine**:
  - Replace direct string handling for textareas with `TagManager` module:
    - `renderTags(scope)`: Reads keywords from storage array and constructs tag DOM nodes.
    - `addTag(scope, value)`: Validates, trims, appends to storage, and updates tab.
    - `removeTag(scope, value)`: Removes tag and updates storage.
    - `moveTag(fromScope, toScope, value)`: Transfers keyword across storage keys.
- **Tab Switcher Logic**:
  - Event listener on tab buttons to switch visible tag scope (`localpearls`, `domainpearls`, `globalpearls`) and highlight active tab pill.
- **Jump to Match Handler**:
  - Tag click handler dispatching `scrollToWord` message to active Chrome tab.
- **Settings & Preset Handlers**:
  - Toggle drawer visibility, process file drop events, manage preset profile JSON objects.

### 4.4 `pearls/pearlstorage.js`

- **Data Utility Expansion**:
  - ✅ `loadPearlsArray(scope)`: Helper resolving comma-separated strings or JSON arrays into clean arrays of strings.
  - ✅ `savePearlsArray(scope, tagsArray)`: Helper saving arrays back to storage.
  - ⚠️ `saveTagColors(colorMap)` & `loadTagColors()`: Implemented and unit-tested, but no producer or consumer exists (BUG-13).
  - ❌ `saveProfiles(profilesData)` & `loadProfiles()`: Not implemented.

> When these helpers gain a second parameter for the page URL (BUG-07), the array helpers must be updated in the same pass to stay consistent with `loadPearls`/`savePearls`.

### 4.5 `pearls/pearlscript.js`

- **RPC Extensions**:
  - Add message listener for `scrollToWord` action:
    - Finds target highlighted element or Range matching the specified word string.
    - Invokes `element.scrollIntoView({ behavior: 'smooth', block: 'center' })`.
    - Applies a pulse animation class (`pearl-scroll-focus`) to visually pinpoint the match.
  - Enhance `wordsColors` response to return structured counts per word:

```javascript
{
  wordsColors: "word1,#ff0000,#ffff00,word2...",
  wordCounts: { "word1": 4, "word2": 1 }
}
```

---

## 5. Storage Schema & Backward Compatibility

> **Achieved, then reverted.** In the reverted build, legacy comma-separated values loaded transparently into the tag UI and the hidden textareas were kept in sync. With the popup rolled back, the storage layer is once again read only by the original textarea popup, though `loadPearlsArray` / `savePearlsArray` remain in `pearlstorage.js`, unused. Page-scope keys still remain full URLs including query strings — see BUG-08, which must be settled before profiles are built.

To maintain 100% backward compatibility with existing user data:

- Existing storage keys (`http?://*/*`, domain keys, URL keys) continue to hold comma-separated keyword strings or structured arrays.
- Conversion from legacy strings to tag arrays occurs transparently upon loading into `TagManager`.
- New optional metadata keys are isolated:
  - `tag_colors`: JSON object `{ "keyword": "#hexcolor" }`.
  - `profiles`: JSON object `{ "profileName": { "global": [], "domains": {} } }`.
  - `active_profile`: String name of current active profile.

---

## 6. Grouped Execution Plan (Task Bundles)

Below are the tasks grouped into parallelizable, logical bundles that can be executed together without merge conflicts.

```javascript
┌────────────────────────────────────────────────────────────────────────┐
│                          Group 1: Foundation & CSS                          │
│     • Design tokens in pearlsstyle.css                                      │
│     • HTML popup markup structure overhaul                                  │
│     • Tag storage helper functions in pearlstorage.js                      │
└──────────────────────┬────────────────────────────────────────────────────┘
                       │
                       v
┌────────────────────────────────────────────────────────────────────────┐
│                          Group 2: Core Tag Editor & Tabs                    │
│     • TagManager component in popup.js (Add, Delete, Render Tags)          │
│     • Tab navigation switching & domain context header                      │
│     • Modern toggle switches for On/Off and Exact Match                     │
└──────────────────────┬────────────────────────────────────────────────────┘
                       │
                       v
┌────────────────────────────────────────────────────────────────────────┐
│                          Group 3: Interactive Matching                      │
│     • Per-word match count calculation in pearlscript.js                    │
│     • Live count badges on tag chips                                        │
│     • Click-tag-to-scroll navigation handler & highlight pulse animation     │
└──────────────────────┬────────────────────────────────────────────────────┘
                       │
                       v
┌────────────────────────────────────────────────────────────────────────┐
│                          Group 4: Colors, Presets & Settings                │
│     • Tag highlight color picker popover                                    │
│     • Settings drawer UI with Drag & Drop JSON backup/restore               │
│     • Preset profiles manager and switcher dropdown                         │
└────────────────────────────────────────────────────────────────────────┘
```

### **Task Group 1: UI Foundation, Layout Markup & Storage Layer** — ✅ complete

- **Files**: `pearls/pearlsstyle.css`, `pearls/popup.html`, `pearls/pearlstorage.js`
- **Tasks**:
  1. Define CSS variables, dark mode media queries, tag pill styles, tab bar styles, and switch styles in `pearlsstyle.css`.
  2. Restructure `popup.html` into semantic containers: `.app-header`, `.tab-bar`, `.tag-container`, `.tag-input-row`, `.match-toolbar`, and `.settings-drawer`.
  3. Add `loadPearlsArray()` and `savePearlsArray()` helpers in `pearlstorage.js` to handle backward-compatible tag array storage.

### **Task Group 2: Interactive Tag Manager & Tabbed Scope Navigation** — ✅ complete except task 3 (toggle switches remain plain buttons)

- **Files**: `pearls/popup.js`
- **Tasks**:
  1. Implement `TagManager` module in `popup.js` (rendering tag pills, handling `Enter`/`,` tag insertion, `✕` tag deletion).
  2. Implement tab bar switcher logic to toggle between **Page**, **Domain**, and **Global** scopes smoothly.
  3. Wire up modern toggle switch handlers for **Extension Enabled** and **Exact Match** modes.
  4. Display active domain and URL breadcrumbs in the popup header.

### **Task Group 3: Live Match Counting & Jump-to-Match Navigation** — ✅ tasks 1–3 complete; ❌ task 4 (pulse animation) not started

- **Files**: `pearls/pearlscript.js`, `pearls/popup.js`
- **Tasks**:
  1. Update `pearlscript.js` to calculate and return per-word match frequency maps (`wordCounts`).
  2. Update `setFoundPearls()` in `popup.js` to populate count badges on tag chips (`[ word | N ]`).
  3. Add `scrollToWord` RPC handler in `pearlscript.js` to scroll the browser viewport smoothly to target keyword matches on tag click.
  4. Implement `pearl-scroll-focus` CSS pulse animation when jumping to a match.

### **Task Group 4: Color Customization, Settings Drawer & Presets** — ⚠️ task 1 shell only; task 2 markup without handlers (BUG-04); tasks 3–4 not started

- **Files**: `pearls/popup.html`, `pearls/popup.js`, `pearls/pearlstorage.js`
- **Tasks**:
  1. Build slide-down Settings Drawer UI toggled by gear icon `⚙️`.
  2. Implement drag-and-drop JSON backup/restore zone in Settings Drawer with toast feedback.
  3. Add tag color picker popover and wire color persistence in `pearlstorage.js`.
  4. Build Preset Profile manager and dropdown selection system.
