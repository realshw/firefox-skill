"""Every wait in this skill: poll a read until its value is truthy, has settled, or passes a predicate."""

import time


def wait_value(read, accept=None, timeout=25, tick=0.5, stable_ticks=1, label=None):
    """(value, settled): the last value read, and whether the loop ended on its condition.

    The one loop under every wait here. `read` is a plain callable — a JS call, an element read — and its value
    counts once it is non-empty and, given `accept`, passes it. stable_ticks=1 ends on the first acceptable
    value; stable_ticks=n>1 needs n later reads equal to the one before it, so a reply still arriving never
    looks settled. When a read or accept throws, that is "not yet", never a failure — the deadline decides — and
    `label` only decides whether those throws are printed.
    """
    t0 = time.time()
    last = None
    hits = 0
    while True:
        if time.time() - t0 >= timeout:
            return last, False
        try:
            value = read()
        except Exception as e:  # a read naming a node throws while it is unmounted: that is "not yet"
            if label:
                print("WAIT_ERR:", type(e).__name__, str(e)[:120])
            value = None
        ok = bool(value)
        if ok and accept is not None:
            try:
                ok = bool(accept(value))
            except Exception as e:  # same for the completion check: an unmounted node means "not done"
                if label:
                    print("WAIT_ERR(accept):", type(e).__name__, str(e)[:120])
                ok = False
        if ok and stable_ticks <= 1:
            return value, True
        if ok and value == last:
            hits += 1
            if hits >= stable_ticks:
                return value, True
        else:
            hits = 0
        last = value
        time.sleep(tick)


def _run(driver, js, block):
    """Expression wrapped so its value is returned, or a statement block that returns its own value."""
    return driver.execute_script(js) if block else driver.execute_script("return (%s);" % js)


def wait_js(driver, expr, timeout=25, tick=0.5):
    """True as soon as the JS expression evaluates truthy, False once timeout seconds pass.

    The expression form of wait_value. Blocks that end in `return` go through as_expr() first. Pass a
    timeout when the site is slower than the default.
    """
    _, settled = wait_value(lambda: _run(driver, expr, False), timeout=timeout, tick=tick)
    return settled


def as_expr(js):
    """Wrap a JS block that ends in `return` so wait_js can take it as the expression it wants."""
    return "(function(){%s})()" % js


def wait_js_stable(driver, js, timeout=30, tick=1.0, stable_ticks=2, js_done=None, block=False):
    """The JS value once it has settled, else the last value seen.

    `js` is an expression, or a statement block with block=True; js_done is written the same way, and only
    ticks it passes can settle. For a streamed reply or a results grid the SPA keeps appending to: the value
    is trusted only after stable_ticks reads agree, so a pause mid-stream is not "stable".
    """
    accept = None if js_done is None else (lambda value: _run(driver, js_done, block))
    value, _ = wait_value(lambda: _run(driver, js, block), accept, timeout, tick, stable_ticks)
    return value


def wait_text_stable(driver, js_text, timeout=90, tick=1.5, stable_ticks=2, label="text", js_done=None):
    """wait_js_stable for a statement that returns the text; prints the settle line or the timeout."""
    accept = None if js_done is None else (lambda value: driver.execute_script(js_done))
    t0 = time.time()
    text, settled = wait_value(lambda: driver.execute_script(js_text), accept, timeout, tick, stable_ticks, label)
    if settled:
        print("%s STABLE after %.1fs" % (label, time.time() - t0))
        return text
    print("%s TIMEOUT after %.1fs - returning last seen" % (label, timeout))
    return text or ""
