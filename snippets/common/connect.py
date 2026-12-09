"""Attach to the running Firefox and hand back a driver."""

import __main__
import shutil

from selenium.webdriver import Firefox
from selenium.webdriver.firefox.service import Service
from selenium.webdriver.remote.webdriver import WebDriver


def _alive(driver):
    try:
        driver.window_handles
    except Exception:
        return False
    return True


def connect(reuse=True, port=2828):
    """Attach to the running Firefox and return the driver, or the one the session already holds.

    The one and only connection incantation — reattach.py calls it too, so args and timeout ceilings drift in
    one place only. Precondition: Firefox up with -marionette and no stray geckodriver (reattach.py). Calling
    it again hands back the driver the session already holds, so two attaches never fight over one Marionette;
    reattach() asks for a fresh one instead, which is how a dead session gets replaced.

    The driver held after quit() — or after its geckodriver died under it — is still a WebDriver instance, so
    being an instance proves nothing: the held driver is probed and a session that no longer answers is replaced
    here rather than handed back to raise InvalidSessionId/ConnectionError on the caller's next command.
    Killing an attach can leave Firefox still holding that Marionette session, and NewSession then times out;
    reattach() kills stray geckodrivers before asking for a fresh attach, so it is the way back from that.
    """
    driver = getattr(__main__, "driver", None) if reuse else None
    if isinstance(driver, WebDriver) and _alive(driver):
        print("SELENIUM: reusing the driver already attached")
    else:
        if isinstance(driver, WebDriver):
            print("SELENIUM: the held driver's session is dead, attaching anew")
        service_args = ["--connect-existing", "--marionette-port", str(port)]
        service = Service(executable_path=shutil.which("geckodriver"), service_args=service_args)
        driver = Firefox(service=service)
        print("SELENIUM: driver attaches to Marionette")
    # The session keeps whichever tab it landed on - a fresh attach may be on the page the user is reading,
    # and a reused driver was left wherever the last block put it. Neither opens a blank tab for nobody: a
    # snippet that loads a page asks common/site_tab.py for a tab of its own. The line below names the tab.
    # A page-load ceiling, so a single resource that never loads cannot leave driver.get() and every command
    # after it stuck. Reused drivers may carry a timeout a snippet raised, so both are set either way.
    driver.set_page_load_timeout(30)
    driver.set_script_timeout(30)
    # about:* tabs yield no title/url, so the state line must not be able to kill the attach.
    try:
        print("TAB: %r  %s" % (driver.title, driver.current_url))
    except Exception as e:
        print("TAB: (privileged) %s" % type(e).__name__)
    return driver
