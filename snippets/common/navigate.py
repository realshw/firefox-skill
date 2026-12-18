"""Keep the session on the right tab, load a url, and wait until the page is ready."""

from urllib.parse import urlsplit

from selenium.common.exceptions import NoSuchWindowException, TimeoutException, WebDriverException

exec(open("snippets/common/wait.py").read())


def _bare(host):
    return host[4:] if host.startswith("www.") else host


def site_tab(driver, url):
    """Leave the session on a tab already on url's host; open a tab when the current one is elsewhere.

    Every snippet that loads a page hands its url here first; this keeps the page the user is reading on its
    url. The tab already on that host is reused (a second call in the same snippet costs nothing); anything
    else gets a tab of its own. Hosts are compared whole; a subdomain never folds into its parent, and only
    a leading "www." folds. A url with no host raises rather than navigating whichever tab is at hand.
    """
    host = _bare(urlsplit(url).hostname or "")
    if not host:
        raise ValueError("site_tab: no host in %r" % (url, ))
    try:
        here = _bare(urlsplit(driver.current_url or "").hostname or "")
    except WebDriverException:
        here = ""  # a privileged tab (about:newtab) refuses the query; it is not ours to navigate
    if host == here:
        return
    try:
        driver.switch_to.new_window("tab")
    except NoSuchWindowException:
        for handle in driver.window_handles:
            try:
                driver.switch_to.window(handle)
                driver.current_url
                driver.switch_to.new_window("tab")
                return
            except WebDriverException:
                continue
        print("TAB: session lost its window; run driver = reattach()")
        raise


def tab_with(driver, markers):
    """Switch to the first tab whose url holds one of `markers`; None when no tab does.

    `markers` is a substring or a tuple of them, matched in window order with the current tab included; an
    already-open player, video or account tab is adopted this way instead of a second one being opened.
    Privileged tabs (about:newtab) refuse the url query and are skipped, not fatal; otherwise the scan would
    stop before the tab behind them. Focus stays on the tab where the scan stopped; a caller that only
    wanted the handle puts it back with switch_to().
    """
    if isinstance(markers, str):
        markers = (markers, )
    for handle in driver.window_handles:
        try:
            driver.switch_to.window(handle)
            url = driver.current_url or ""
        except WebDriverException:
            continue  # privileged, or discarded since the scan started
        if any(marker in url for marker in markers):
            return handle
    return None


def switch_to(driver, handle):
    """Switch back to `handle`; False when that tab is gone.

    Firefox discards an unloaded background tab, handle and all; a remembered handle may no longer be in
    window_handles. The caller stays on whatever is left rather than failing after work that already succeeded.
    """
    try:
        if handle in driver.window_handles:
            driver.switch_to.window(handle)
            return True
    except WebDriverException:
        pass
    return False


def goto(driver, url, timeout=25, tick=0.5, ready=None):
    """Move the session to the url's host, navigate while absorbing the load timeout, then wait until ready.

    site_tab() comes first; this keeps the page the user is reading on its url and navigates only a tab on
    this host. driver.get() raises TimeoutException whenever one subresource never settles, but by then the
    document is usually rendered: news sites leave an ad or analytics request hanging forever while the
    article is readable. The timeout is absorbed instead of re-navigating. The default wait is on innerText,
    which needs layout; pass `ready` (a JS expression) when a DOM node, not paint, is the signal.
    """
    site_tab(driver, url)
    try:
        driver.get(url)
    except TimeoutException:
        print("GOTO: load timed out at the page-load ceiling; reading what rendered")
    ok = wait_js(driver, ready or "!!(document.body && document.body.innerText.trim())", timeout, tick)
    if not ok:
        print("GOTO: not ready after %.0fs (%s)" % (timeout, driver.current_url))
    return ok
