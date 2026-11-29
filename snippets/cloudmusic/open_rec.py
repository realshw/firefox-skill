"""Leave cloudmusic's daily recommendation page open."""

import time

exec(open("snippets/common/wait_js.py").read())

_CLOUDMUSIC_SIDEBAR_JS = r"""
// The sidebar is the left column, so left < 240 keeps the match off the content area that may carry the same
// word. Leaves only: innerText of a wrapper repeats the text of the leaf under it.
const t = arguments[0];
return [...document.querySelectorAll('body *')].find(e => {
  const r = e.getBoundingClientRect();
  return r.width > 0 && r.left < 240 && e.children.length === 0 && (e.innerText || '').trim() === t;
}) || null;
"""


def _cloudmusic_click_sidebar(driver, label):
    el = driver.execute_script(_CLOUDMUSIC_SIDEBAR_JS, label)
    if el is None:
        return False
    driver.execute_script("arguments[0].click()", el)
    return True


def cloudmusic_open_rec(driver):
    """Click the 推荐 sidebar item and wait for "推荐歌单" to show.

    It is an SPA — the url stays /st/webplayer — so poll for that text instead. The 推荐 item wraps an icon, so
    match innerText in JS (text() is direct nodes only). Cold loads paint a logged-out skeleton first, so the
    item is missing for a while: poll, never fail on the first look, and click through JS.
    """
    if "推荐歌单" not in driver.find_element("tag name", "body").text:
        deadline = time.time() + 30
        while not _cloudmusic_click_sidebar(driver, "推荐"):
            if time.time() > deadline:
                raise RuntimeError("sidebar item 推荐 not found")
            time.sleep(0.5)
        if not wait_js(driver, "document.body.innerText.includes('推荐歌单')", 15):
            raise RuntimeError("推荐 never opened")
    print("OPENED_REC")
