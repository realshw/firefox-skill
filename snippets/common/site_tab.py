"""Keep the session on a tab on the url's host before a snippet loads that url."""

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
