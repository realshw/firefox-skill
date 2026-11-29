"""Pick Gmail's Send key and throw an open compose away."""

import time

# Drafts the user closed stay in the DOM at zero size, so every lookup here is among the visible ones only.
_GMAIL_SEND_JS = """
return [...document.querySelectorAll('div[role=button]')]
  .find(e => /^Send/.test((e.getAttribute('aria-label') || '').trim())
             && e.getBoundingClientRect().width > 0) || null;
"""

_GMAIL_DISCARD_JS = """
const d = [...document.querySelectorAll('div[role=button]')]
  .filter(e => /Discard draft/.test(e.getAttribute('aria-label') || '')
               && e.getBoundingClientRect().width > 0).pop();
if (d) d.click();
"""

_GMAIL_CONFIRM_DISCARD_JS = """
const ok = [...document.querySelectorAll('div[role=dialog] div[role=button]')]
  .find(e => /^(Discard|OK|Yes)/i.test(e.innerText.trim()));
if (ok) ok.click();
"""


def gmail_send_button(driver):
    """The visible Send key, or None while the compose has not finished mounting.

    Its label is the state: "Send" on a fresh compose, "Send (Ctrl-Enter)" where the shortcut is advertised,
    and "Send and archive" inside an open conversation — the caller prints what it found instead of assuming.
    """
    return driver.execute_script(_GMAIL_SEND_JS)


def gmail_discard(driver):
    """Throw the open compose away, answering Gmail's "Discard draft?" prompt when it appears.

    An empty draft closes without the prompt, so the confirmation is looked for and clicked only when there.
    """
    driver.execute_script(_GMAIL_DISCARD_JS)
    time.sleep(1)
    driver.execute_script(_GMAIL_CONFIRM_DISCARD_JS)
    time.sleep(1)
