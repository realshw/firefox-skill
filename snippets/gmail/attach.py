"""Attach local files to the Gmail compose that is already open, and wait until Gmail shows each one."""

import os
import time

from selenium.common.exceptions import StaleElementReferenceException

exec(open("snippets/common/wait_js.py").read())

GMAIL_ATTACH_INPUT = "input[type=file]"
GMAIL_ATTACH_CHIPS = "div.dL"
_GMAIL_NAMES_JS = "Array.from(document.querySelectorAll('%s')).map(function(e){return e.innerText.trim()})" % (
    GMAIL_ATTACH_CHIPS)


def gmail_attach(driver, files, timeout=90):
    """Upload `files` into the open compose and return the attachment chips Gmail ends up showing.

    Gmail parks its file inputs off-screen rather than hiding them, so send_keys reaches them; the last
    one is the compose on top, the earlier ones belong to composes that already closed. That input is
    rebuilt after every upload, so it is looked up again file by file - one kept from the first pass goes
    stale on the second. Every name is waited on before the return, because the send key silently does
    nothing while an upload runs and an empty "sent" message is the result. Chips read "name (12K)", so
    the check is a prefix, not equality.
    """
    if not files:
        return []
    for path in files:
        if not os.path.isfile(path):
            raise RuntimeError("gmail_attach: no such file %r" % path)
        name = os.path.basename(path)
        before = _gmail_attach_names(driver)
        for attempt in range(3):
            inputs = driver.find_elements("css selector", GMAIL_ATTACH_INPUT)
            if not inputs:
                raise RuntimeError("gmail_attach: no file input under the compose")
            try:
                inputs[-1].send_keys(path)
                break
            except StaleElementReferenceException:
                if attempt == 2:
                    raise
                time.sleep(0.5)
        if not wait_js(
                driver, "(%s).some(function(n){return n.indexOf(%r)===0})" % (_GMAIL_NAMES_JS, name), timeout=timeout):
            raise RuntimeError("gmail_attach: %r never showed up (chips were %r)" % (name, before))
    return _gmail_attach_names(driver)


def _gmail_attach_names(driver):
    return driver.execute_script("return %s;" % _GMAIL_NAMES_JS)
