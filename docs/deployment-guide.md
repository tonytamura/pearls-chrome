# Deployment Guide

How to package, verify, and publish the Pearls Chrome Extension.

> ⚠️ **The last release archive was built from a stale file list and is missing `popup.css`**, which produces a completely unstyled popup. Do not reuse `pearls-release-v1.0.9.4.zip`. See BUG-11 in [Bug Fixing Plan](bug-fixing-plan.md), and prefer the scripted packaging in §2 over the manual command that caused it.

---

## 1. Pre-Deployment Checklist

- **Version numbers**: increment `"version"` in `pearls/manifest.json`. Note that `package.json` carries a *separate* version (currently `1.0.0` while the manifest is `1.0.9.4`) — either keep them in sync or derive one from the other, or the packaging script below will produce a misnamed archive.
- **Tests pass**: `npm test`, with no failures. Remember that the E2E suite is currently ineffective (BUG-10), so a green run does not prove the extension loads.
- **Manual smoke test**: load unpacked from `pearls/` and confirm the popup opens and styles correctly, keywords highlight on a real page, Next/Previous navigate, and the badge count updates.
- **Debug flags off**: confirm `debug = false` in `logs.js`, `pearlload.js`, and `pearlstorage.js`. All three assign the same global, so the last one loaded wins — check every file, not just one.
- **No console noise**: `logError` always logs with a stack trace regardless of `debug`. Confirm nothing is calling it during normal operation.
- **Manifest sanity**: match patterns are valid, and permissions are still all needed — `activeTab` is currently requested but unused, and `offscreen` can be dropped once the MV2 migration is retired.

---

## 2. Packaging

The Chrome Web Store requires a `.zip` with **`manifest.json` at the archive root**. Only the contents of `pearls/` ship; the test harness, docs, and tooling must not.

### Scripted (recommended)

Add to `package.json` so the file list cannot drift again:

```json
"scripts": {
  "test": "jest",
  "package": "cd pearls && zip -r ../pearls-release-v$npm_package_version.zip . -x '*.DS_Store'"
}
```

```bash
npm run package
```

This requires `package.json`'s `version` to match `manifest.json`. A small Node build script that reads the version out of `manifest.json` removes the duplication entirely and is the better long-term answer.

### Manual

```bash
cd pearls
zip -r ../pearls-release-v1.0.9.4.zip . -x "*.DS_Store"    # update the version!
cd ..
```

> **Run this from inside `pearls/`.** Running `zip -r out.zip pearls/` from the parent nests everything under a `pearls/` folder and the Web Store will reject the upload — this is exactly what happened to `pearls-test-build.zip` (BUG-12).

### What must be inside the ZIP

| File | Role |
| --- | --- |
| `manifest.json` | **must be at the archive root** |
| `popup.html`, `popup.js`, `popup.css` | Popup UI — `popup.css` is easy to miss and was omitted from the last release |
| `pearlload.js` | Service worker |
| `pearlupdate.js`, `pearlstorage.js`, `logs.js` | Shared modules, loaded by both the worker and the popup |
| `pearlscript.js`, `pearlsstyle.css` | Content script and its injected stylesheet |
| `offscreen.html`, `offscreen.js` | One-time MV2 → MV3 migration |
| `pearl16.png`, `pearl48.png`, `pearl128.png`, `pearl.png` | Icons declared in the manifest |
| `pearl-19x19.png`, `pearl-19x19-2.png`, `big-pearl.png` | Legacy assets, unreferenced — safe to delete |

Only `logs.js` and `pearlscript.js` are declared as content scripts in the manifest; `pearlstorage.js` and `pearlupdate.js` ship because the popup and service worker load them.

### What must NOT be inside the ZIP

`node_modules/`, `__tests__/`, `jest.config.js`, `jest.setup.js`, `package.json`, `package-lock.json`, `doc/`, `.git/`, `.vscode/`, `data/`, other `.zip` files, and `pearl-chrome.PNG` (a store screenshot, not an extension asset).

Packaging from inside `pearls/` excludes all of these by construction — which is the main reason to do it that way.

### Verify before uploading

```bash
unzip -l pearls-release-vX.X.X.zip
```

Confirm `manifest.json` is at the root with no directory prefix, and that all three of `popup.html`, `popup.js`, and `popup.css` are present.

---

## 3. Testing the Packaged Build

1. Open `chrome://extensions/` and enable **Developer Mode**.
2. Extract the ZIP to a temporary folder and click **Load unpacked** (drag-and-drop of a ZIP is not reliable across Chrome versions).
3. Verify:
   - No manifest errors or warnings appear on the extension card.
   - The toolbar icon appears and the popup opens **fully styled**, in both light and dark system themes.
   - Keywords save and highlight on a freshly loaded page.
   - The badge shows the match count.
   - Next / Previous / clicking a tag chip all scroll to matches.
   - Backup produces a JSON file, and Restore reads it back.
4. Check the service worker console (**Inspect views: service worker**) for errors.
5. Because the content script is only injected on page load, test on a page opened *after* installing — that is what real users will experience.

---

## 4. Publishing to the Chrome Web Store

1. Sign in to the [Chrome Developer Dashboard](https://chrome.google.com/webstore/devconsole).
2. Select **Pearls Extension** (or **New Item**).
3. **Package → Upload new package**, and select the ZIP.
4. Review the store listing:
   - Update "What's new".
   - Confirm screenshots still match the current UI — the tag-chip redesign makes every pre-upgrade screenshot obsolete.
   - If file-URL highlighting is advertised, state that users must enable *"Allow access to file URLs"* on the extension's details page; the extension cannot request it.
5. **Submit for Review**.

Automated review for an MV3 extension using `chrome.storage.local` and a service worker usually completes within hours; manual review can take several days.

---

## 5. Post-Release

- Tag the release in git and commit the version bump.
- Consider adding `*.zip` to `.gitignore` — build artifacts are reproducible from source, and committing them is how a stale archive came to be mistaken for a current one.
- Watch the dashboard for a spike in errors from the first users to receive the update; the migration path (`migrated_v3`) only runs once per profile and is hard to re-test locally.
