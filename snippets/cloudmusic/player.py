"""Drive the cloudmusic web player: open lists, play, toggle, and read the mini bar."""

import json
import time
from selenium.common.exceptions import StaleElementReferenceException

exec(open("snippets/common/navigate.py").read())

CLOUDMUSIC_PLAYER_URL = "https://music.163.com/st/webplayer"


def _cloudmusic_find_player(driver):
    orig = driver.current_window_handle
    handle = tab_with(driver, CLOUDMUSIC_PLAYER_URL)
    if handle:
        if handle != orig:
            print("ADOPTED:", handle[:12])
        return handle
    switch_to(driver, orig)
    return None


def cloudmusic_goto_player(driver):
    """Leave the web player open with its mini bar <footer> rendered.

    That bar is the only playback state there is; there is no <audio> on the page, only a Web Audio
    pipeline. "Already on the player" means the player tab, and playback snippets need that tab rather
    than the page the user is reading. Two player tabs mean two audio pipelines that
    cloudmusic_toggle_play cannot reach; adopt an existing one, do not open another. Readiness is a
    condition: readyState complete, then the bar in the DOM; a bar that never lands raises rather than
    reading an empty page.
    """
    if not driver.current_url.startswith(CLOUDMUSIC_PLAYER_URL):
        if not _cloudmusic_find_player(driver):
            goto(driver, CLOUDMUSIC_PLAYER_URL)
    wait_js(driver, "document.readyState === 'complete'", 25)
    if not wait_js(driver, "!!document.querySelector('footer')", 25):
        raise RuntimeError("the mini bar <footer> never rendered")
    print("TITLE:", driver.title)
    print("URL:", driver.current_url)


_CLOUDMUSIC_SIDEBAR_JS = r"""
// The sidebar is the left column, so a left-side x keeps the match off the content area that may carry the
// same word. Leaves only; innerText of a wrapper repeats the text of the leaf under it.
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

    It is an SPA; the url stays /st/webplayer, so poll for that text instead. The 推荐 item wraps an icon;
    match innerText in JS (text() is direct nodes only). Cold loads paint a logged-out skeleton first, so
    the item is missing for a while; poll, never fail on the first look, and click through JS.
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


_CLOUDMUSIC_DAILY_JS = ('const t = document.querySelector("h1.recommend-title .recommend");'
                        'return !!t && t.innerText.includes("每日推荐");')

# The card is chosen and clicked inside one script. Reading a span's rect from Python and clicking it later
# is two round trips; the rec home re-renders between them, and the handle comes back stale.
_CLOUDMUSIC_DAILY_CARD_JS = """
const norm = s => s.replace(/\\s+/g, ' ').trim();
const cards = [...document.querySelectorAll('span')].filter(e => norm(e.textContent) === '每日推荐'
    && !e.closest('h1') && e.getBoundingClientRect().width > 0
    && e.getBoundingClientRect().x > 240);
if (!cards.length) return false;
// Topmost of the cards right of the sidebar; 每日推荐 is also the label of a lower row.
cards.sort((a, b) => a.getBoundingClientRect().y - b.getBoundingClientRect().y);
cards[0].click();  // a real click never lands: the cover <img> sits over the span and intercepts it
return true;
"""


def cloudmusic_open_daily(driver):
    """Open the 每日推荐 list; it counts as open when h1.recommend-title .recommend says so.

    The date on that h1 is not a count.
    """
    if not driver.execute_script(_CLOUDMUSIC_DAILY_JS):
        cloudmusic_open_rec(driver)
        if not wait_js(driver, as_expr(_CLOUDMUSIC_DAILY_CARD_JS), 15):
            raise RuntimeError("每日推荐 card not found on the rec home")
        if not wait_js(driver, as_expr(_CLOUDMUSIC_DAILY_JS), 15):
            raise RuntimeError("每日推荐 never opened")
    print("OPENED_DAILY")


_CLOUDMUSIC_RADAR_JS = 'return document.body.innerText.includes("反复聆听你最爱的歌");'


def cloudmusic_open_radar(driver):
    """Open 私人漫游; it counts as open when that description line shows.

    The visible title is a plain span; the h1 is a hidden copy and no use as the check.
    """
    if not driver.execute_script(_CLOUDMUSIC_RADAR_JS):
        cloudmusic_open_rec(driver)
        spans = [
            e for e in driver.find_elements("xpath", '//span[normalize-space(text())="私人雷达" and not(ancestor::h1)]')
            if e.is_displayed() and e.location["x"] > 240
        ]
        if not spans:
            raise RuntimeError("私人雷达 card not found on the rec home")
        card = min(spans, key=lambda e: e.location["y"])
        driver.execute_script("arguments[0].click()",
                              card)  # JS click: the cover <img> sits over the span and intercepts a real click
        if not wait_js(driver, as_expr(_CLOUDMUSIC_RADAR_JS), 15):
            raise RuntimeError("私人漫游 never opened")
    print("OPENED_RADAR")


def _cloudmusic_check_toolbar(driver):
    return bool(driver.execute_script("return document.body.innerText.includes('播放全部')"))


def _cloudmusic_check_on_liked(driver):
    # the playlist page's header h2; other pages have their own h2 (visible = non-zero rect)
    return bool(
        driver.execute_script("return [...document.querySelectorAll('h2')].some(h => {"
                              "const r = h.getBoundingClientRect();"
                              "return r.width > 0 && r.height > 0 && (h.innerText || '').includes('我喜欢的音乐');})"))


def cloudmusic_open_liked(driver):
    """Click through to 我喜欢的音乐 until its toolbar is there.

    "我喜欢的音乐" appears in several nodes; take the sidebar one. Clicks right after a cold load are
    swallowed and handles go stale during hydration; every check runs through JS and the click is retried.
    """
    deadline = time.time() + 30
    while not _cloudmusic_check_toolbar(driver):
        if time.time() > deadline:
            raise RuntimeError("liked playlist toolbar did not appear")
        if not _cloudmusic_check_on_liked(driver):
            try:
                els = [
                    e for e in driver.find_elements("xpath", '//*[contains(text(), "我喜欢的音乐")]')
                    if e.is_displayed() and e.location["x"] < 240
                ]
                if els:
                    driver.execute_script("arguments[0].click()", els[0])
            except StaleElementReferenceException:
                pass  # the DOM re-rendered mid-scan; try again next tick
        time.sleep(0.5)
    print("OPENED_LIKED")


# The mini bar's elapsed time is the only proof that sound is running; the pause icon is painted even when
# the track is parked at PAUSED after a cold load.
_CLOUDMUSIC_CLOCK_JS = ("(function(){const f = document.querySelector('footer');"
                        " if (!f) return null;"
                        " const t = [...f.querySelectorAll('[class*=miniBarTimeTextStyle]')]"
                        ".map(e => e.innerText.trim());"
                        " return t.length ? t[0] : null;})()")

# The button is clicked from inside the page; a sticky 操作 bar sits over the list header while it animates
# out, and a WebDriver click is hit-tested against that overlay and refused.
_CLOUDMUSIC_PLAY_ALL_JS = """
const norm = s => s.replace(/\\s+/g, ' ').trim();
const hits = [...document.querySelectorAll('body *')].filter(e => norm(e.textContent) === '播放全部'
    && e.getBoundingClientRect().width > 0);
if (!hits.length) return false;
// The innermost element carrying just that label; every wrapper around it matches the same text.
const leaf = hits.filter(e => !hits.some(o => o !== e && e.contains(o)));
if (!leaf.length) return false;
leaf[0].click();
return true;
"""


def _cloudmusic_read_clock(driver):
    return driver.execute_script("return (%s);" % _CLOUDMUSIC_CLOCK_JS)


def _cloudmusic_check_clock_moves(driver, first):
    return wait_js(driver, "(%s) !== %s" % (_CLOUDMUSIC_CLOCK_JS, json.dumps(first)), 8)


def cloudmusic_play_all(driver):
    """Click 播放全部, wait for the pause icon in the mini bar, then prove the clock moves.

    Right after a cold load the track can park itself at PAUSED; the mini-bar clock is sampled too, and
    playback is resumed once if it has not moved.
    """
    els = [e for e in driver.find_elements("xpath", '//*[contains(text(), "播放全部")]') if e.is_displayed()]
    if not els:
        raise RuntimeError("播放全部 button not found")
    if not wait_js(driver, as_expr(_CLOUDMUSIC_PLAY_ALL_JS), 15):
        raise RuntimeError("播放全部 button not clickable")
    if not wait_js(driver, "!!document.querySelector('footer span[aria-label=pause]')", 15):
        raise RuntimeError("the pause icon never appeared in the mini bar")
    first = _cloudmusic_read_clock(driver)
    if not _cloudmusic_check_clock_moves(driver, first):
        icon = _cloudmusic_find_toggle_icon(driver)
        if icon is not None and icon.get_attribute("aria-label") == "play":
            icon.click()
            _cloudmusic_check_clock_moves(driver, first)
    icon = _cloudmusic_find_toggle_icon(driver)
    print("PLAY_ALL_CLICKED", "clock=" + str(first),
          "icon=" + (icon.get_attribute("aria-label") if icon else "MISSING"))


def _cloudmusic_find_toggle_icon(driver):
    els = [
        e for e in driver.find_elements("css selector", "footer span[aria-label=pause], footer span[aria-label=play]")
        if e.is_displayed()
    ]
    return els[0] if els else None


def cloudmusic_toggle_play(driver):
    """Toggle play/pause and verify by reading the label back; read it before, since the toggle swaps the node out.

    The pause is not a condition; the mini bar slides in, and a click aimed at a moving element lands
    somewhere else.
    """
    before = _cloudmusic_find_toggle_icon(driver)
    if before is None:
        raise RuntimeError("play/pause control not found in mini bar")
    before_label = before.get_attribute("aria-label")
    want = "play" if before_label == "pause" else "pause"
    time.sleep(0.3)
    before.click()
    wait_js(driver,
            "[...document.querySelectorAll('footer span[aria-label]')]"
            ".some(e => e.offsetParent && e.getAttribute('aria-label') === '%s')" % want,
            5,
            tick=0.3)
    after = _cloudmusic_find_toggle_icon(driver)
    print("TOGGLED:", before_label, "->", after.get_attribute("aria-label") if after else "MISSING")


def cloudmusic_read_player_state(driver):
    """Print the mini-bar's state: title, PLAYING/PAUSED/NO_CONTROL and the clock.

    The mini bar is the source of truth. Elsewhere on the page the 歌曲 tab number is the song count and the
    badge on the playlist cover is the play count; neither is playback.
    """
    js = r"""
    const footer = document.querySelector('footer');
    const icon = footer ? footer.querySelector('span[aria-label=pause], span[aria-label=play]') : null;
    const state = icon ? (icon.getAttribute('aria-label') === 'pause' ? 'PLAYING' : 'PAUSED') : 'NO_CONTROL';
    const times = footer ? [...footer.querySelectorAll('[class*=miniBarTimeTextStyle]')].map(e => e.innerText.trim()) : [];
    const mq = footer ? footer.querySelector('[class*=marquee-item]') : null;
    let title = mq ? (mq.innerText || '').replace(/\s+/g, ' ').trim() : '';
    // long titles: marquee duplicates the whole "Title - Artist" text; dedupe an exact two-half repeat
    const mid = Math.floor(title.length / 2);
    if (title.length > 8 && title[mid] === ' ' && title.slice(0, mid) === title.slice(mid + 1)) title = title.slice(0, mid);
    return {state: state, title: title, times: times};
    """
    print(driver.execute_script(js))
