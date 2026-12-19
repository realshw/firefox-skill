---
name: firefox-use
description: Automate the session's live Firefox with Selenium. Use for any task that reaches the web, including fact checks, page reads, verification, and any request you would otherwise send with curl or wget, even a one-off GET.
---

## Terminology

- Snippet: reusable Python file under `snippets/`.
- Block: code sent to the REPL, snippet or throwaway.

## Loop: find -> exec -> grow -> cite

- Find: look before you write; the wheel may exist.
- Exec: one block in; read the print.
- Grow: runs twice; save it once.
- Cite: every fact names its page.

## Find: look before you write, the wheel may exist

- Run `scripts/help.py snippets` for site names and headings.
- Run `scripts/help.py snippets/<site>` for heading, snippet paths, docstrings.
- Run `scripts/help.py snippets/common` for shared helpers the same way.
- Run `scripts/help.py snippets/<site>/<file>.py` for public callables: signature, docstring.

## Exec: one block in, read the print

- `scripts/exec.py` reads one block on stdin, types it into tmux `cowork:selenium`.
- `driver` persists between blocks; all snippets and blocks share one namespace.
- `COWORK_TARGET`, `COWORK_TIMEOUT` override tmux window and block timeout.
- Blocks run at the skill root, so `exec(open("snippets/<site>/<file>.py").read())` finds its file.
- Send your own block to the same REPL when no `snippets/<site>/` snippet fits.
- Run one block at a time; concurrent blocks are refused, not queued.

### Waiting

- Use one loop, [`wait_value()`]: polls until truthy, settled, or `accept` passes.
- Wait on a condition, never a duration; use [`wait_js()`].
- Pass `stable_ticks` to [`wait_value()`] when a value must settle.

### Handling the driver

- [`connect()`] attaches to the running Firefox.
- [`reattach()`] reconnects after session death or lost window.
- Reuse the session's `driver`; do not reattach each block.
- Never start your own browser; use the session's Firefox.

### Respecting the tabs

- Load a page with [`goto()`].
- Snippet API calls need a page loaded on the site.
- Send `curl`/`wget` requests as a `fetch` from that page.

## Grow: runs twice, save it once

- Read <https://www.selenium.dev/llms.txt> before writing a snippet.
- Module docstring first: one sentence on what the file does, no signature.
- Give every public function a docstring: what it returns, traps avoided.
- Pull in dependencies with `exec(open("snippets/<site>/<file>.py").read())` lines.
- Site code and DOM quirks go in `snippets/<site>/`; shared code in `snippets/common/`.
- A new folder's `snippets/<site>/__init__.py` docstring is its heading; nothing else.
- Element handles are snapshots; re-query after each action; stale means "not yet".
- Name constants `SITE_NOUN`, functions `site_verb_noun(driver, ...)`, as the library does.
- Prefix file-local helpers with `_`; no docstring needed.
- Save reusable work as a snippet without being asked.
- Pass `dry_run=True` for anything hard to undo.
- Commit as `<domain>: <verb phrase>`.

## Cite: every fact names its page

- When unsure, search first with [`bing_search()`].
- Name the page and URL beside the fact it backs.
- Close opened tabs your answer does not cite.

## Conventions

- Snippet edits take effect on next load; nothing to reload.
- Format Python with `yapf -i` (`.style.yapf`).
- Format Markdown with `prettier --write .` (`.prettierrc`).

## Example

Run a Bing search, then read the print it leaves:

```bash
scripts/exec.py <<'PY'
exec(open("snippets/bing/search.py").read())
bing_print_results(bing_search(driver, "hello world"), n=3)
PY
```

[`wait_value()`]: snippets/common/wait.py
[`wait_js()`]: snippets/common/wait.py
[`connect()`]: snippets/common/session.py
[`reattach()`]: snippets/common/session.py
[`goto()`]: snippets/common/navigate.py
[`bing_search()`]: snippets/bing/search.py
