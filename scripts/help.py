#!/usr/bin/env python3
"""Say what a directory or a snippet offers, without opening it.

usage: scripts/help.py <path>...

  snippets/                  the sites, what each covers, and how many snippets it holds
  snippets/<site>/           the site's heading, then each .py file with its opening docstring
  snippets/<site>/<file>.py  each non-private function, with its signature and docstring

Several paths are listed in the order given, with a blank line between them; several paths cost one argument
each instead of one run each. It exits with the worst status of them; one unreadable path does not hide the
listing of the next.

The source is parsed, never imported or run; this works on a snippet that would need a browser. The
docstring a file opens with answers "is there already a snippet for this?", and the same parse returns
every non-private function's signature and docstring. Every folder's heading is the docstring of its
`snippets/<site>/__init__.py`.

Prints paths relative to the skill root; a line copies straight into
exec(open("<path>").read()) from a block, whatever directory you ran it in.
"""

import ast
import pathlib
import sys

PROG = pathlib.Path(__file__).name
ROOT = pathlib.Path(__file__).resolve().parent.parent
INIT = "__init__.py"


def fail(message):
    print(f"{PROG}: {message}", file=sys.stderr)
    return 1


def lines(node):
    """The node's docstring as lines; [] when it has none."""
    text = ast.get_docstring(node)
    return text.split("\n") if text else []


def summary(node):
    """The docstring's first paragraph on one line; this is what a listing row can carry."""
    out = []
    for line in lines(node):
        if out and not line.strip():
            break
        out.append(line.strip())
    return " ".join(out)


def parse(path):
    """The file's AST, or None after reporting what went wrong."""
    try:
        return ast.parse(path.read_text(encoding="utf-8"), str(path))
    except (OSError, SyntaxError, UnicodeDecodeError) as e:
        sys.stdout.flush()  # keep the message next to the row it belongs to
        print(f"{PROG}: {path}: {type(e).__name__}: {e}", file=sys.stderr)
        return None


def shown(path):
    """The path relative to the skill root; it pastes into a block's exec(open(...)) line."""
    path = pathlib.Path(path).resolve()
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)  # outside the skill; the absolute path is the pasteable one


def row(path, text):
    """One listing row: path, then what it does."""
    return f"{shown(path)} — {text}"


def snippets_in(directory):
    """The .py files directly under directory by name; `snippets/<site>/__init__.py` is the heading, not a snippet."""
    return sorted(p for p in directory.glob("*.py") if p.is_file() and p.name != INIT)


def heading(directory):
    """The folder's heading from its `snippets/<site>/__init__.py` docstring; "" when it has none."""
    path = directory / INIT
    if not path.is_file():
        return ""
    tree = parse(path)
    return summary(tree) if tree else ""


def callables(node):
    """(name, node) for every non-private top-level def in node, in source order."""
    for child in node.body:
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and not child.name.startswith("_"):
            yield child.name, child


def signature(name, node):
    """The def's signature rebuilt from the AST: name(args) -> return."""
    ret = f" -> {ast.unparse(node.returns)}" if node.returns else ""
    return f"{name}({ast.unparse(node.args)}){ret}"


def list_sites(directory):
    """One row per subdirectory: its name, snippet count, and heading.

    Both leading columns are padded to their widest row; every heading starts in the same column.
    """
    sites = sorted(d for d in directory.iterdir() if d.is_dir() and not d.name.startswith("."))
    rows = [(site, len(snippets_in(site))) for site in sites]
    width = max((len(site.name) for site, _ in rows), default=0)
    digits = max((len(str(n)) for _, n in rows), default=1)
    for site, n in rows:
        print(f"{site.name:<{width}}  {n:>{digits}}  {heading(site)}".rstrip())
    print(f"SITES {len(rows)}, SNIPPETS {sum(n for _, n in rows)}")
    return 0


def list_snippets(directory):
    """The folder's heading, then one row per .py file: its path and opening docstring."""
    text = heading(directory)
    if text:
        print(f"{shown(directory)} — {text}")
    files = snippets_in(directory)
    for path in files:
        tree = parse(path)
        print(row(path, summary(tree) if tree else "(unreadable)"))
    print(f"SNIPPETS {len(files)}")
    return 0


def list_callables(path):
    """The file's summary, then every non-private def: signature, then its docstring indented."""
    tree = parse(path)
    if tree is None:
        return 1
    print(row(path, summary(tree) or "(no docstring)"))
    found = 0
    for name, node in callables(tree):
        print()
        print(signature(name, node))
        for line in lines(node):
            print(f"    {line}".rstrip())
        found += 1
    print()
    print(f"CALLABLES {found}")
    return 0


def list_path(arg):
    """One path's listing, whichever of the three kinds it is; 0 on success, 1 when it cannot be listed."""
    target = pathlib.Path(arg)
    if not target.exists():
        target = ROOT / target  # a skill-root path typed from another directory
    target = target.resolve()
    if not target.exists():
        return fail(f"no such path: {arg}")
    if target.is_file():
        if target.suffix != ".py":
            return fail(f"not a .py file: {arg}")
        return list_callables(target)
    if snippets_in(target) or heading(target):
        return list_snippets(target)
    if any(d.is_dir() for d in target.iterdir()):
        return list_sites(target)
    return fail(f"nothing to list under {arg}: no .py files and no subdirectories")


def main():
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    if len(sys.argv) < 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    status = 0
    for i, arg in enumerate(sys.argv[1:]):
        if i:
            print()  # a blank line keeps one listing's last row from reading as the next file's first
        status = max(status, list_path(arg))
    return status


if __name__ == "__main__":
    sys.exit(main())
