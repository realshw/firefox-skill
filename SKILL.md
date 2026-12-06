---
name: firefox
description: >-
  Browser automation with Selenium against the session's live Firefox. Use it whenever a task reaches the web — checking a fact, reading or verifying a page, and any request you would otherwise send with curl or wget, even a one-off GET.
---

## Terminology

- Snippet: a reusable Python file under `snippets/`.
- Block: code sent to the Python REPL — a snippet, or throwaway code.

## Loop: find, exec, grow, cite

- Find: `scripts/help.py` names the sites, the snippets, and each snippet's callables.
- Exec: `scripts/exec.py` sends one block at a time to the REPL that holds `driver`.
- Grow: what a block proved goes back into `snippets/` as a file.
- Cite: the reply names the page behind every fact it states.

## Find: what exists already

- `scripts/help.py snippets` lists the sites this skill covers, each with the heading its folder carries.
- `scripts/help.py snippets/<site>` gives the folder's heading, then each snippet's path and the docstring it opens with.
- `scripts/help.py snippets/common` does the same for the shared helpers.
- `scripts/help.py snippets/<site>/<file>.py` lists one file's non-private callables: signature, then docstring.
- Read the file, not just its line.

## Exec: one block at a time

- `scripts/exec.py` reads one block on stdin, and types it into the live REPL in tmux window `cowork:firefox`.
- The REPL keeps `driver` alive from block to block.
- `COWORK_TARGET` names the window; `COWORK_TIMEOUT` is how long a block may take, in seconds (600 by default).
- The block runs at the skill root, so `exec(open("snippets/<site>/<file>.py").read())` finds its file.
- One namespace for every snippet and block.
- Nothing in `snippets/<site>/` fits? Send a block of your own to that same REPL.
- Read the summary the block prints rather than re-reading the page.
- The pane runs one block at a time: a block sent while one is still running is refused, not queued.
- tmux refuses a block over ~16 KiB; split it.

### Waiting

- One loop, [`wait_value()`](snippets/common/wait.py): poll a read until the value is truthy, has settled, or passes `accept`.
- Wait on a condition, never on a duration: [`wait_js()`](snippets/common/wait.py).
- Value that must settle: [`wait_js_stable()` / `wait_text_stable()`](snippets/common/wait.py).
- Between calls a pause may be a duration; a page's readiness may not.

### Handling the driver

- [`connect()`](snippets/common/connect.py) attaches to the running Firefox.
- [`reattach()`](snippets/common/reattach.py) reconnects when a session dies or loses its window.
- Reuse the `driver` the session already holds; do not attach again in each block.

### Respecting the tabs

- Load a page with [`goto()`](snippets/common/goto.py).
- Snippet API calls need a loaded page on the site.
- Send a `curl`/`wget` request as a `fetch` from that page.

## Grow: what proved itself stays

- Read https://www.selenium.dev/llms.txt before writing a snippet.
- Open with the module docstring: one sentence on what the snippet can do, no signature.
- Give every non-private function a docstring: what it hands back, and the traps it was written to avoid.
- Pull in what it needs with `exec(open("snippets/<site>/<file>.py").read())` lines.
- Site code and its DOM quirks go in `snippets/<site>/`; shared code goes in `snippets/common/`.
- Each site folder's heading is the docstring of its `__init__.py`, which holds nothing else; write it when the folder is new.
- Element handles are snapshots: re-query after every action, and treat a stale one as "not yet".
- Name as the library does: `SITE_NOUN` constant, `site_verb_noun(driver, ...)` function.
- Prefix `_` on anything only its own file calls; those helpers need no docstring.
- Save what will run again as a snippet, without being asked.
- Exec it before saving; anything hard to undo takes `dry_run=True`.
- Commit as `<domain>: <verb phrase>`.

## Cite: every fact names its page

- Unsure about a fact? Search first: [`bing_search()`](snippets/bing/search.py).
- Check the current date and time before searching: "latest", "this year" and "now" mean nothing without it, and a page's own date says how old its facts are.
- Read the results; do not compose the answer from recall.
- Name the page, url and all, beside the fact it backs.

## Conventions

- Edits on a snippet take effect on the next block that loads it; nothing needs reloading.
- Format Python with `yapf -i`, pinned to 120 columns (`.style.yapf`).
- Format Markdown with `prettier --write .` (`.prettierrc`).

## Examples

Check what is already there, one path at a time:

```bash
scripts/help.py snippets
scripts/help.py snippets/bilibili
scripts/help.py snippets/bilibili/api.py
```

Exec a block, then read the print it leaves:

```bash
scripts/exec.py <<'PY'
print(driver.current_url)
PY
```
