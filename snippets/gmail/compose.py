"""Write and send a new Gmail message, or fill it in and throw the draft away."""

import time

from selenium.webdriver.common.keys import Keys

exec(open("snippets/common/site_tab.py").read())
exec(open("snippets/common/wait_js.py").read())
exec(open("snippets/gmail/attach.py").read())
exec(open("snippets/gmail/draft.py").read())

GMAIL_BASE = "https://mail.google.com/mail/u/0/"

_GMAIL_COMPOSE_JS = """
// What the draft holds now: the body as typed, and the subject line the box was given.
const box = document.querySelector('div[aria-label="Message Body"]');
if (!box) return null;
return {body: box.innerText,
        subject: [...document.querySelectorAll('input[name=subjectbox]')].map(e => e.value)};
"""


def gmail_compose(driver, to, subject, body, dry_run=True, files=None, timeout=20):
    """Fill a fresh compose with (to, subject, body); send it, or discard it when dry_run.

    Gmail's compose button and fields are addressed by aria-label, which survives the class-name churn. The
    recipient needs Enter after send_keys or Gmail leaves the text uncommitted and refuses to send. The primary
    button of a fresh compose reads "Send (Ctrl-Enter)"; a reply made from inside an open conversation may
    read "Send and archive" instead, so the label is printed before it is clicked. `files` are local
    paths uploaded before the send key is pressed; gmail_attach() returns only once every chip shows.
    """
    site_tab(driver, GMAIL_BASE)
    if not driver.execute_script("""
    const b = [...document.querySelectorAll('div[role=button]')]
      .find(e => /Compose/.test(e.innerText || '') && e.getBoundingClientRect().width > 0);
    if (b) b.click();
    return !!b;
    """):
        raise RuntimeError("gmail_compose: no Compose button on the page")
    wait_js(driver, "document.querySelector('input[aria-label=\"To recipients\"]') !== null", timeout=timeout)
    time.sleep(1)
    field = driver.find_element("css selector", "input[aria-label='To recipients']")
    field.click()
    field.send_keys(to)
    # Enter commits the chip: a recipient left as typed text is not a recipient, and Send refuses.
    field.send_keys(Keys.ENTER)
    time.sleep(0.5)
    driver.find_element("css selector", "input[name=subjectbox]").send_keys(subject)
    box = driver.find_element("css selector", "div[aria-label='Message Body']")
    box.click()
    box.send_keys(body)
    time.sleep(0.5)
    chips = gmail_attach(driver, files or [])
    if chips:
        print("GMAIL_COMPOSE: attached %r" % (chips, ))
    state = driver.execute_script(_GMAIL_COMPOSE_JS)
    send = gmail_send_button(driver)
    label = send.get_attribute("aria-label") if send else ''
    print("GMAIL_COMPOSE: to=%r subject=%r send=%r" % (to, subject, label))
    if dry_run:
        gmail_discard(driver)
        print("GMAIL_COMPOSE: dry_run - draft discarded, nothing sent")
        return False
    button = gmail_send_button(driver)
    print("GMAIL_COMPOSE: sending via %r" % button.get_attribute("aria-label"))
    button.click()
    time.sleep(3)
    print("GMAIL_COMPOSE: %s" % (driver.execute_script("const a=document.querySelector('div[role=alert],span.bAq');"
                                                       "return a ? a.innerText.trim() : 'compose closed';")))
    return True
