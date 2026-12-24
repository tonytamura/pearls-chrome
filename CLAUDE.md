# Pearls Extension

A Chrome extension (Manifest V3) that automatically highlights a user-defined set of
keywords on web pages. Roughly 14k users on the Chrome Web Store.

## Where things live

This project is split across three systems. Check the right one before starting work.

| What | Where |
|---|---|
| **Code** | `https://github.com/tonylopes/pearls-chrome.git` (this repository) |
| **Documentation** | Notion — [Pearls](https://app.notion.com/p/3dfdc052afb181fba993e4faca331597) project |
| **Tasks / backlog** | Solaris, Tony's own system, through `scripts/tasks.py` ([below](#the-task-list)) |

**Notion is the system of record for documentation.** The repository holds code
only. Do not create design documents, plans, or status notes as files in this repo — write
them to the Notion project instead. The `doc/` folder that once held local copies of these
documents has been deleted — do not recreate it.

Likewise, task state lives in the task list, not in TODO files or code comments. The Notion
Tasks database is a frozen copy from 2026-12-24: never read a status from it and never write
to it.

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
  or write it in this repository, which is public. Do not fall back to Notion.

## Documentation index

| Document | Purpose |
|---|---|
| [System Design](https://app.notion.com/p/3e0dc052afb181d094a4f10028ec71db) | The architecture as built: components, message API, storage schema |
| [Bug Fixing Plan](https://app.notion.com/p/3e0dc052afb1817e8c81f4dc72583cea) | Known defects (BUG-01 … BUG-16), root causes, proposed fixes |
| [UI & UX Upgrade Plan](https://app.notion.com/p/3e0dc052afb18117a18bcc8ca5cf0ae4) | Popup redesign, with per-feature implementation status |
| [Word Finding & Highlighting Engine Upgrade](https://app.notion.com/p/3e0dc052afb18194b59fcce95cd67092) | Planned rewrite onto the CSS Custom Highlight API |
| [Testing Guide](https://app.notion.com/p/3e0dc052afb18197b19bcfd945a8e86e) | Suite inventory, how to run it, known coverage gaps |
| [Deployment Guide](https://app.notion.com/p/3e0dc052afb1817f8e81cb210540634f) | Packaging and publishing to the Chrome Web Store |
| [Plan V2](https://app.notion.com/p/3dfdc052afb1815bbe02dd0673cf51df) | Product plan: naming, telemetry, donations, rollout |

Defects are referred to by their `BUG-nn` identifier throughout the code discussions; those
identifiers are defined in the Bug Fixing Plan, not in this repository.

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
- When a change contradicts what the System Design document describes, update that Notion
  page as part of the same piece of work.
