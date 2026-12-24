# Pearls Extension

A Chrome extension (Manifest V3) that automatically highlights a user-defined set of
keywords on web pages. Roughly 14k users on the Chrome Web Store.

## Where things live

| What | Where |
|---|---|
| **Code** | `https://github.com/tonylopes/pearls-chrome.git` (this repository) |
| **Documentation** | [`docs/`](docs/), in this repository ([index](#documentation-index)) |
| **Product plan (V2)** | Solaris, through `python3 scripts/tasks.py project` |
| **Tasks / backlog** | Solaris, Tony's own system, through `scripts/tasks.py` ([below](#the-task-list)) |

**`docs/` is the only home for the documentation** (it moved here from Notion on 2026-12-24):
read the page there before changing what it describes, and write any design document there.
This repository is public, and so is `docs/`: how the extension works goes there; naming,
telemetry, donations, rollout and numbers of users stay in Solaris.

Task state lives in the task list, not in TODO files or code comments.

## The task list

Pearls is one of the projects Tony follows in Solaris. The script reaches the tasks of this
project and nothing else:

```bash
python3 scripts/tasks.py project      # what the project is, the decisions already made, the milestones
python3 scripts/tasks.py list         # the open tasks; --all for the done ones too
python3 scripts/tasks.py show 767     # one task, with its full text
python3 scripts/tasks.py new "Title" --milestone Backlog --detail "Why, and how to know it is done"
python3 scripts/tasks.py update 767 --status doing
```

- **Before starting**, find the task in the list, or create one, and set it to `doing`.
- **When you finish**, set it to `done` in the same piece of work as the commit.
- `--detail` replaces the whole text. To add to it, read it with `show` first.
- An idea Tony refuses is `dropped`, not deleted. Do not propose it again.
- Give a task a `--due` date only when Tony asks for one: a dated task becomes an alert in
  Tony's inbox.
- **If the script says there is no access, tell Tony and go on without it.** The key is set up
  by Tony, on the laptop or in the cloud environment. Never ask for it in the chat, print it,
  or write it in this repository, which is public.

## Documentation index

| Document | Purpose |
|---|---|
| [System Design](docs/system-design.md) | The architecture as built: components, message API, storage schema |
| [Bug Fixing Plan](docs/bug-fixing-plan.md) | Known defects (BUG-01 … BUG-16), root causes, proposed fixes |
| [UI & UX Upgrade Plan](docs/ui-ux-upgrade-plan.md) | Popup redesign, with per-feature implementation status |
| [Word Finding & Highlighting Engine Upgrade](docs/highlighting-engine-upgrade.md) | Planned rewrite onto the CSS Custom Highlight API |
| [Testing Guide](docs/testing-guide.md) | Suite inventory, how to run it, known coverage gaps |
| [Deployment Guide](docs/deployment-guide.md) | Packaging and publishing to the Chrome Web Store |

Defects are referred to by their `BUG-nn` identifier throughout the code discussions; those
identifiers are defined in the [Bug Fixing Plan](docs/bug-fixing-plan.md).

## Repository layout

```
pearls/           the extension itself — everything that ships
__tests__/        Jest suites (9 jsdom + 1 Puppeteer E2E)
scripts/tasks.py  reads and changes this project's task list; it does not ship
```

`pearls/manifest.json` is one level down from the repository root. Anything that needs the
extension directory — loading unpacked, `--load-extension`, packaging — must point at
`pearls/`, not at the root.

## Commands

```bash
npm install
npm test                                    # everything, including Puppeteer
npx jest --testPathIgnorePatterns e2e       # fast inner loop
npx jest __tests__/pearlscript.test.js      # one suite
```

## Committing

**Commit straight to `master`. Do not open pull requests and do not create feature
branches** — this is a single-maintainer repository and the review round trip buys nothing.
Commit directly onto the checked-out default branch.

Run `npx jest --testPathIgnorePatterns e2e` before committing; it is fast and catches the
regressions jsdom is able to see.

### Pushing — use the SSH remote

`origin` must be the **SSH** URL. Check with `git remote -v` before pushing:

```
git@github.com:tonylopes/pearls-chrome.git      # correct
https://github.com/tonylopes/pearls-chrome.git  # will fail to authenticate
```

With the HTTPS URL the push fails — either `could not read Username for
'https://github.com'` where nothing can prompt, or a password rejection that looks like
wrong credentials but is not. **GitHub removed password authentication for Git operations
on 13 August 2021**, so an HTTPS remote needs a Personal Access Token in the password
field; the account password is refused however correct it is.

There is already an ed25519 key on this machine registered with the `tonylopes` account, so
the fix is to switch protocol rather than to go hunting for a token:

```bash
git remote set-url origin git@github.com:tonylopes/pearls-chrome.git
```

`ssh -T git@github.com` confirms the key; it answers `Hi tonylopes!` when it is working.
This is per-clone configuration, so a fresh clone over HTTPS needs the switch again.

## Working notes

- **The Jest suite cannot see layout.** jsdom returns `0` for all geometry, so match
  ordering, `findPosXY`, and every scroll path are untested. Anything touching layout,
  scrolling, badges, or real message passing needs manual verification in Chrome.
- **`pearlsstyle.css` is injected into every page the user visits.** It must stay scoped to
  the `.pearl-hilighted-word` classes — no `html`/`body` selectors, no universal selectors,
  no fixed widths. Popup styling belongs in `popup.css`. A test guards this
  (`__tests__/css_isolation_and_formatting.test.js`); treat a failure there as a real leak.
- **Version numbers are duplicated** between `pearls/manifest.json` and `package.json` and
  are currently out of sync. Check both when releasing.
- When a change contradicts what the System Design document describes, update that
  page as part of the same piece of work.
