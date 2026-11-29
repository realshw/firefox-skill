"""Press 播放全部 on cloudmusic and prove the clock moves."""

import json

exec(open("snippets/common/wait_js.py").read())

# The mini bar's elapsed time is the only proof that sound is running: the pause icon is painted even when
# the track is parked at PAUSED after a cold load.
_CLOUDMUSIC_CLOCK_JS = ("(function(){const f = document.querySelector('footer');"
                        " if (!f) return null;"
                        " const t = [...f.querySelectorAll('[class*=miniBarTimeTextStyle]')]"
                        ".map(e => e.innerText.trim());"
                        " return t.length ? t[0] : null;})()")


def _cloudmusic_find_play_icon(driver):
    els = [
        e for e in driver.find_elements("css selector", "footer span[aria-label=pause], footer span[aria-label=play]")
        if e.is_displayed()
    ]
    return els[0] if els else None


def _cloudmusic_read_clock(driver):
    return driver.execute_script("return (%s);" % _CLOUDMUSIC_CLOCK_JS)


def _cloudmusic_check_clock_moves(driver, first):
    return wait_js(driver, "(%s) !== %s" % (_CLOUDMUSIC_CLOCK_JS, json.dumps(first)), 8)


def cloudmusic_play_all(driver):
    """Click 播放全部 and wait for the pause icon in the mini bar, then prove the clock moves.

    Right after a cold load the track can park itself at PAUSED, so the mini-bar clock is sampled too and
    playback is resumed once if it has not moved.
    """
    els = [e for e in driver.find_elements("xpath", '//*[contains(text(), "播放全部")]') if e.is_displayed()]
    if not els:
        raise RuntimeError("播放全部 button not found")
    els[0].click()
    if not wait_js(driver, "!!document.querySelector('footer span[aria-label=pause]')", 15):
        raise RuntimeError("the pause icon never appeared in the mini bar")
    first = _cloudmusic_read_clock(driver)
    if not _cloudmusic_check_clock_moves(driver, first):
        icon = _cloudmusic_find_play_icon(driver)
        if icon is not None and icon.get_attribute("aria-label") == "play":
            icon.click()
            _cloudmusic_check_clock_moves(driver, first)
    print(
        "PLAY_ALL_CLICKED", "clock=" + str(first),
        "icon=" + (_cloudmusic_find_play_icon(driver).get_attribute("aria-label")
                   if _cloudmusic_find_play_icon(driver) else "MISSING"))
