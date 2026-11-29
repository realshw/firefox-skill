"""Read the status id of the tweet at an index of an x.com page."""

import time


def _wait_articles(driver, index, timeout=15):
    """True once article `index` has mounted; the status page renders its articles a beat after the load."""
    end = time.time() + timeout
    while time.time() < end:
        n = driver.execute_script("return document.querySelectorAll('article[data-testid=\"tweet\"]').length")
        if n and n > index:
            return True
        time.sleep(0.5)
    return False


def x_read_tweet_id(driver, index=0):
    """The status id of article `index`, or None while it has not mounted.

    Waits for the article first: a page read too early reports NO_TWEET while the DOM is still empty, which
    looks exactly like "this post has no media". The id only names the saved file, so a page mid-render
    returns None instead of failing a save that would otherwise succeed.
    """
    _wait_articles(driver, index)
    try:
        return driver.execute_script(
            "const a = document.querySelectorAll('article[data-testid=\"tweet\"]')[arguments[0]];"
            "if (!a) return null;"
            "const l = a.querySelector('a[href*=\"/status/\"]');"
            "const m = l && (l.getAttribute('href') || '').match(/status\\/(\\d+)/);"
            "return m ? m[1] : null;", index)
    except Exception:  # the id only names the saved file: a page mid-render must not fail the save
        return None
