"""Read and send Google Voice SMS threads, one numbered account tab at a time."""

import re
import time

from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait

GOOGLEVOICE_BASE = "https://voice.google.com"
GOOGLEVOICE_MESSAGES_URL = GOOGLEVOICE_BASE + "/u/%d/messages"
GOOGLEVOICE_THREAD_ITEM = "gv-thread-list-item"
GOOGLEVOICE_MESSAGE_ITEM = "gv-message-item"
GOOGLEVOICE_RECIPIENT_INPUT = "input[placeholder='Type a name or phone number']"
GOOGLEVOICE_MESSAGE_INPUT = "textarea.message-input"
GOOGLEVOICE_COMPOSE_BUTTON = '[role="button"][aria-label="Send new message"]'
GOOGLEVOICE_SEND_BUTTON = 'button[aria-label="Send message"]'
GOOGLEVOICE_SEND_TO_OPTION = ".cdk-overlay-pane button.send-to-button"


def googlevoice_account_tab(driver, account):
    """Switches to the Voice tab for /u/<account> and returns its handle.

    Each signed-in Voice account lives in its own tab; the account index is the
    only thing that tells two Messages tabs apart, so never match on title.
    """
    for handle in driver.window_handles:
        driver.switch_to.window(handle)
        if "/u/%d/" % account in driver.current_url:
            return handle
    raise RuntimeError("no Google Voice tab for account /u/%d" % account)


def googlevoice_read_thread(driver, account, name=None):
    """Returns [(direction, text)] for the open thread, oldest first.

    Opens the thread named `name` from the message list when given; direction is
    'incoming' or 'outgoing' as set by Voice's own bubble classes, which live on
    the inner .full-container, not on gv-message-item itself.
    """
    googlevoice_account_tab(driver, account)
    if name is not None:
        _googlevoice_open_thread(driver, name)
    WebDriverWait(driver, 20).until(lambda d: d.find_elements(By.CSS_SELECTOR, GOOGLEVOICE_MESSAGE_ITEM))
    out = []
    for item in driver.find_elements(By.CSS_SELECTOR, GOOGLEVOICE_MESSAGE_ITEM):
        inner = item.find_element(By.CSS_SELECTOR, ".full-container")
        direction = "outgoing" if "outgoing" in (inner.get_attribute("class") or "") else "incoming"
        text = driver.execute_script("return (arguments[0].querySelector('.content') || arguments[0]).innerText;", item)
        out.append((direction, text.strip()))
    return out


def googlevoice_send_message(driver, account, text, name=None, number=None, dry_run=False):
    """Sends `text` and returns the thread URL once the bubble shows it.

    Types into the open thread when `name` or `number` are omitted; otherwise
    opens that conversation first. Refuses to guess a recipient: starting a new
    thread needs `number`, because clicking a suggestion row by accident dials a
    call instead of adding the recipient. The text is read back out of the box
    before the send key is pressed, so a keyboard that can't produce the text
    fails here instead of sending an empty message.
    """
    googlevoice_account_tab(driver, account)
    if name is not None:
        _googlevoice_open_thread(driver, name)
    elif number is not None:
        _googlevoice_compose_to(driver, number)
    WebDriverWait(driver, 20).until(lambda d: d.find_element(By.CSS_SELECTOR, GOOGLEVOICE_MESSAGE_INPUT))
    if dry_run:
        return "dry-run: would send %r" % text
    box = driver.find_element(By.CSS_SELECTOR, GOOGLEVOICE_MESSAGE_INPUT)
    _googlevoice_fill_message_box(driver, box, text)
    driver.find_element(By.CSS_SELECTOR, GOOGLEVOICE_SEND_BUTTON).click()
    WebDriverWait(driver, 30).until(lambda d: text in d.execute_script("var e=document.querySelectorAll('%s');"
                                                                       "return e.length ? e[e.length-1].innerText : '';"
                                                                       % GOOGLEVOICE_MESSAGE_ITEM))
    time.sleep(1.5)
    return driver.current_url


def _googlevoice_fill_message_box(driver, box, text):
    # element.send_keys types into the session's focus, and a click on the box lands
    # on the recipient chip above it, so the text goes nowhere without a word of
    # complaint: focus through JS and let the action chain type into that focus.
    # Writing .value straight through JS is no fallback - Angular puts it back.
    value = ""
    for attempt in range(2):
        driver.execute_script("arguments[0].focus();", box)
        if attempt:
            ActionChains(driver).key_down(Keys.CONTROL).send_keys("a").key_up(Keys.CONTROL).send_keys(
                Keys.DELETE).perform()
        ActionChains(driver).send_keys(text).perform()
        time.sleep(0.3)
        value = driver.find_element(By.CSS_SELECTOR, GOOGLEVOICE_MESSAGE_INPUT).get_attribute("value") or ""
        if text in value:
            return
    raise RuntimeError("message box holds %r instead of %r" % (value, text))


def _googlevoice_open_thread(driver, name):
    item = WebDriverWait(driver, 20).until(lambda d: next(
        (e for e in d.find_elements(By.CSS_SELECTOR, GOOGLEVOICE_THREAD_ITEM) if name.split()[0] in e.text), None))
    item.click()
    WebDriverWait(driver, 20).until(lambda d: "itemId=t." in d.current_url)


def _googlevoice_compose_to(driver, number):
    # The compose key toggles, and a draft the panel was closed on keeps itemId=draft
    # in the url: only the recipient box says whether a compose is really open, and a
    # stale one still carries its chips, so start over from the message list.
    if "itemId=" in driver.current_url:
        account = int(re.search(r"/u/(\d+)/", driver.current_url).group(1))
        driver.get(GOOGLEVOICE_MESSAGES_URL % account)
    if not driver.find_elements(By.CSS_SELECTOR, GOOGLEVOICE_RECIPIENT_INPUT):
        # The compose key is a mat-ripple DIV with role=button and an aria-label;
        # there is no <button> carrying the text any more.
        WebDriverWait(driver,
                      20).until(lambda d: d.find_elements(By.CSS_SELECTOR, GOOGLEVOICE_COMPOSE_BUTTON))[0].click()
    box = WebDriverWait(driver, 20).until(lambda d: d.find_element(By.CSS_SELECTOR, GOOGLEVOICE_RECIPIENT_INPUT))
    box.click()
    # One key at a time: Angular builds the suggestion overlay from keydown
    # events, so send_keys(number) in one go fills the box and renders nothing.
    for ch in number:
        box.send_keys(ch)
    # The overlay is the only contact list the compose panel owns; the keypad's
    # gv-contact-item rows sit on the far right and dial when clicked.
    option = WebDriverWait(
        driver, 20).until(lambda d: next(iter(d.find_elements(By.CSS_SELECTOR, GOOGLEVOICE_SEND_TO_OPTION)), None))
    option.click()
    WebDriverWait(
        driver,
        20).until(lambda d: d.execute_script("return /[1-9]\\d* recipients? added/.test(document.body.innerText);"))
