"""Compile every JavaScript blob in the snippets tree, so a broken one is caught before a site visit."""

import ast
import os

# A blob worth compiling is a page script: it queries the DOM, calls back to the driver, or reads window.
_JS_MARKS = ("querySelector", "arguments", "document.", "fetch(", "=>", "window.")
# Python's %-formatting makes a template out of otherwise-valid JS (_X_LABEL_JS holds %d/%s): not JS yet.
_JS_PLACEHOLDERS = ("%s", "%d", "%r", "%f")


def common_check_js(driver, root="snippets"):
    """Return [(path, constant, error)] for every JS constant that will not compile; [] means all of it does.

    The blobs are the one part of a snippet nothing else checks: they are strings, so a broken selector or a
    stray brace costs a page load against the real site to find. new Function() only parses, it never runs,
    and the page the session already holds is enough of a JS engine for that. Constants holding %s/%d are
    Python templates and are skipped; an unparsable snippet file is reported too, rather than raised.
    """
    bad, seen = [], 0
    for site in sorted(os.listdir(root)):
        d = os.path.join(root, site)
        if not os.path.isdir(d) or site == "__pycache__":
            continue
        for name in sorted(os.listdir(d)):
            if not name.endswith(".py"):
                continue
            path = os.path.join(d, name)
            try:
                tree = ast.parse(open(path).read())
            except SyntaxError as e:
                bad.append((path, "(module)", "SyntaxError: %s" % e.msg))
                continue
            for node in tree.body:
                if not isinstance(node, ast.Assign) or not isinstance(node.value, ast.Constant):
                    continue
                blob = node.value.value
                if not isinstance(blob, str) or len(blob) < 40:
                    continue
                if not any(m in blob for m in _JS_MARKS) or any(p in blob for p in _JS_PLACEHOLDERS):
                    continue
                seen += 1
                # new Function only parses the blob, and the tab the session already holds is a JS engine:
                # no page load, and no visit to the site the blob belongs to.
                err = driver.execute_script(
                    "try { new Function(arguments[0]); return ''; }"
                    "catch (e) { return e.message; }", blob)
                if err:
                    bad.append((path, getattr(node.targets[0], "id", "?"), err))
    print("JS_CHECK: %d blobs compiled, %d broken" % (seen, len(bad)))
    return bad
