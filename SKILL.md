---
name: firefox-use
description: Automate the session's live Firefox with Selenium. Use for any task that reaches the web, including fact checks, page reads, verification, and any request you would otherwise send with curl or wget, even a one-off GET.
---

## Terminology

- Snippet: a reusable Python file under `snippets/`.
- Block: code sent to the REPL, either a snippet or throwaway code.

## Loop: find -> exec -> grow -> cite

- Find: look before you write; the wheel may exist.
- Exec: one block in; read the print.
- Grow: runs twice; save it once.
- Cite: every fact names its page.

## Find: look before you write, the wheel may exist

- Run `scripts/help.py snippets` to list sites, each with its folder heading.
- Run `scripts/help.py snippets/<site>` for the site's heading, then snippets' paths and docstrings.
- Run `scripts/help.py snippets/common` to list the shared helpers the same way.
- Run `scripts/help.py snippets/<site>/<file>.py` to list each non-private callable, signature then docstring.

## Exec: one block in, read the print

- `scripts/exec.py` reads one block on stdin and types it into tmux window `cowork:selenium`.
- `driver` survives in the REPL between blocks; every snippet and block shares one namespace.
- `COWORK_TARGET` and `COWORK_TIMEOUT` override the tmux window and the block timeout.
- Each block runs at the skill root, so `exec(open("snippets/<site>/<file>.py").read())` finds its file.
- Send a block of your own to the same REPL when no snippet under `snippets/<site>/` fits.
- Read the block's printed summary instead of re-reading the page.
- Run one block at a time; a block sent while another runs is refused, not queued.

### Waiting

- Use one loop, [`wait_value()`]; it polls until truthy, settled, or `accept` passes.
- Wait on a condition, never a duration; use [`wait_js()`].
- Pass `stable_ticks` to [`wait_value()`] when the value must settle.
- A pause between calls may be a duration; page readiness may not.

### Handling the driver

- [`connect()`] attaches to the running Firefox.
- [`reattach()`] reconnects when the session dies or a window is lost.
- Reuse the session's `driver`; do not attach again in each block.
- Never start a browser of your own; the session's Firefox is the only one.

### Respecting the tabs

- Load a page with [`goto()`].
- Snippet API calls need a page loaded on the site.
- Send a `curl`/`wget` request as a `fetch` from that page.

## Grow: runs twice, save it once

- Read <https://www.selenium.dev/llms.txt> before writing a snippet.
- Start with a module docstring: one sentence on what the file can do, no signature.
- Give every non-private function a docstring stating what it returns and the traps it avoids.
- Pull in dependencies with `exec(open("snippets/<site>/<file>.py").read())` lines.
- Put site code and DOM quirks in `snippets/<site>/`; put shared code in `snippets/common/`.
- A new folder's `snippets/<site>/__init__.py` docstring is its heading; the file holds nothing else.
- Element handles are snapshots; re-query after every action, and treat stale as "not yet".
- Name constants `SITE_NOUN` and functions `site_verb_noun(driver, ...)` as the library does.
- Prefix `_` on helpers called only from their own file; these need no docstring.
- Save what will run again as a snippet without being asked.
- Pass `dry_run=True` for anything hard to undo.
- Commit as `<domain>: <verb phrase>`.

## Cite: every fact names its page

- When unsure about a fact, search first with [`bing_search()`].
- Each page's own date shows how old its facts are.
- Read the results instead of composing the answer from recall.
- Name the page and its URL beside the fact it backs.
- Close any tab you opened that your answer does not cite.

## Conventions

- Snippet edits take effect on the next block that loads them; nothing needs reloading.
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
