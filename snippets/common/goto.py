"""Load a url on a tab of its own host, absorbing the load timeout, and wait until the page is ready."""

from selenium.common.exceptions import TimeoutException

exec(open("snippets/common/site_tab.py").read())
exec(open("snippets/common/wait.py").read())


def goto(driver, url, timeout=25, tick=0.5, ready=None):
    """Move the session to the url's host, navigate absorbing the load timeout, then wait until ready.

    site_tab() comes first, so the page the user is reading keeps its url and only a tab on this host is
    navigated. driver.get() then raises TimeoutException whenever one subresource never settles, but by then
    the document is usually rendered — news sites leave an ad or analytics request hanging forever, and the
    article is readable, so the timeout is absorbed instead of re-navigating. By default the wait is on
    innerText, which needs layout; pass `ready` (a JS expression) when a DOM node, not paint, is the signal.
    """
    site_tab(driver, url)
    try:
        driver.get(url)
    except TimeoutException:
        print("GOTO: load timed out after the page-load ceiling - reading what rendered")
    ok = wait_js(driver, ready or "!!(document.body && document.body.innerText.trim())", timeout, tick)
    if not ok:
        print("GOTO: not ready after %.0fs (%s)" % (timeout, driver.current_url))
    return ok
