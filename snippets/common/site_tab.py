"""Keep the session on the right tab: pick one to load a url in, or switch to one already open."""

from urllib.parse import urlsplit

from selenium.common.exceptions import NoSuchWindowException, WebDriverException


def _bare(host):
    """The host without its leading "www.", the only name two urls fold on."""
    return host[4:] if host.startswith("www.") else host


def site_tab(driver, url):
    """Leave the session on a tab already on url's host, and open a tab when the current one is elsewhere.

    Every snippet that loads a page hands its url here first, so the page the user is reading keeps its url:
    the tab already on that host is reused (a second call in the same snippet costs nothing), anything else
    gets a tab of its own. Hosts are compared whole, so wiki.archlinux.org is not archlinux.org and
    netflix.com is not x.com; only a leading "www." folds, and a url with no host raises rather
    than navigate whichever tab is at hand.
    """
    host = _bare(urlsplit(url).hostname or "")
    if not host:
        raise ValueError("site_tab: no host in %r" % (url, ))
    try:
        here = _bare(urlsplit(driver.current_url or "").hostname or "")
    except WebDriverException:
        here = ""  # a privileged tab (about:newtab) refuses the question, and is not ours to navigate
    if host == here:
        return
    try:
        driver.switch_to.new_window("tab")
    except NoSuchWindowException:
        print("TAB: the session lost its window - ask the user to open a Firefox "
              "window, then driver = reattach()")
        raise


def tab_with(driver, markers):
    """Switch to the first tab whose url holds one of `markers`; None when no tab does.

    `markers` is a substring or a tuple of them, matched in window order with the current tab included —
    that is how an already-open player, video or account tab is adopted instead of a second one opened.
    Privileged tabs (about:newtab) refuse the url question and are skipped, not fatal, or the scan would
    stop before the tab behind them. Focus is left on the tab the scan stopped at either way, so a caller
    that only wanted the handle puts it back with switch_to().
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

    Firefox discards an unloaded background tab, handle and all, so a remembered handle may no longer be in
    window_handles; the caller stays on whatever is left rather than failing after work that already succeeded.
    """
    try:
        if handle in driver.window_handles:
            driver.switch_to.window(handle)
            return True
    except WebDriverException:
        pass
    return False
