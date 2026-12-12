---
name: firefox
description: >-
  Browser automation with Selenium against the session's live Firefox. Use it whenever a task reaches the web — checking a fact, reading or verifying a page, and any request you would otherwise send with curl or wget, even a one-off GET.
---

## Terminology

- Snippet: a reusable Python file under `snippets/`.
- Block: code sent to the REPL — a snippet, or throwaway code.

## Loop: find, exec, grow, cite

- Find: `scripts/help.py` lists the sites, snippets, and callables.
- Exec: `scripts/exec.py` sends one block to the REPL holding `driver`.
- Grow: what a block proved becomes a file in `snippets/`.
- Cite: every fact names the page behind it.

## Find: what exists already

- `scripts/help.py snippets` — the sites, each with its folder heading.
- `scripts/help.py snippets/<site>` — the heading, then each snippet's path and docstring.
- `scripts/help.py snippets/common` — the same, for the shared helpers.
- `scripts/help.py snippets/<site>/<file>.py` — each non-private callable: signature, then docstring.
- Read the file, not just its line.

## Exec: one block at a time

- `scripts/exec.py` reads one block on stdin and types it into tmux window `cowork:firefox`.
- `driver` survives in the REPL from block to block.
- `COWORK_TARGET` and `COWORK_TIMEOUT` override the tmux window and the block timeout.
- Each block runs at the skill root, so `exec(open("snippets/<site>/<file>.py").read())` finds its file.
- Every snippet and block shares one namespace.
- Nothing in `snippets/<site>/` fits? Send a block of your own to the same REPL.
- Read the block's printed summary instead of re-reading the page.
- One block at a time: a block sent while one runs is refused, not queued.
- tmux refuses an oversized block; split it.

### Waiting

- One loop, [`wait_value()`](snippets/common/wait.py): poll a read until truthy, settled, or `accept` passes.
- Wait on a condition, never a duration: [`wait_js()`](snippets/common/wait.py).
- Must settle: [`wait_js_stable()` / `wait_text_stable()`](snippets/common/wait.py).
- Between calls a pause may be a duration; a page's readiness may not.

### Handling the driver

- [`connect()`](snippets/common/connect.py) attaches to the running Firefox.
- [`reattach()`](snippets/common/reattach.py) reconnects after a dead session or a lost window.
- Reuse the session's `driver`; don't attach again in each block.
- Never start a browser of your own; the session's Firefox is the only one.

### Respecting the tabs

- Load a page with [`goto()`](snippets/common/goto.py).
- Snippet API calls need a loaded page on the site.
- Send a `curl`/`wget` request as a `fetch` from that page.

## Grow: what proved itself stays

- Read https://www.selenium.dev/llms.txt before writing a snippet.
- Module docstring first: one sentence on what it can do, no signature.
- Every non-private function: a docstring saying what it returns and the traps it avoids.
- Pull in what it needs with `exec(open("snippets/<site>/<file>.py").read())` lines.
- Site code and DOM quirks go in `snippets/<site>/`; shared code in `snippets/common/`.
- New folder? Its `__init__.py` docstring is the folder's heading, and holds nothing else.
- Element handles are snapshots: re-query after every action; stale means "not yet".
- Name as the library does: `SITE_NOUN` constant, `site_verb_noun(driver, ...)` function.
- Prefix `_` on anything only its own file calls; those helpers need no docstring.
- Save what will run again as a snippet, without being asked.
- Exec it before saving; anything hard to undo takes `dry_run=True`.
- Commit as `<domain>: <verb phrase>`.

## Cite: every fact names its page

- Unsure about a fact? Search first: [`bing_search()`](snippets/bing/search.py).
- Check the date before searching: "latest", "this year" and "now" mean nothing without it.
- Each page's own date tells how old its facts are.
- Read the results; do not compose the answer from recall.
- Name the page, url and all, beside the fact it backs.

## Conventions

- Snippet edits take effect on the next block that loads it; nothing needs reloading.
- Format Python with `yapf -i` (`.style.yapf`).
- Format Markdown with `prettier --write .` (`.prettierrc`).

## Examples

Check what Bing already offers, one path at a time:

```bash
scripts/help.py snippets/bing
scripts/help.py snippets/bing/search.py
```

Run a Bing search, then read the print it leaves:

```bash
scripts/exec.py <<'PY'
exec(open("snippets/bing/search.py").read())
bing_print_results(bing_search(driver, "selenium python"), n=3)
PY
```
