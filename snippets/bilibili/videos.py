"""Pause, resume and restart the bilibili video open in a tab; prove the media clock moved."""

import json

exec(open("snippets/common/navigate.py").read())

_BILIBILI_VIDEO_URLS = ('/video/', '/bangumi/play/')
_BILIBILI_VIDEO_STATE_JS = r"""
const v = document.querySelector('video');
if (!v) return null;
return {paused: v.paused, t: v.currentTime, d: v.duration, muted: v.muted, vol: v.volume};
"""


def _bilibili_open_video_tab(driver):
    if not tab_with(driver, _BILIBILI_VIDEO_URLS):
        print('NO_VIDEO_TAB')
        return False
    print('TAB:', driver.title[:60])
    return True


def bilibili_pause_video(driver):
    """Leave the video paused; prints PAUSED, ALREADY_PAUSED or PAUSE_FAILED.

    Either /video/ or /bangumi/play/ (covers PGC movies and series) counts. The click has to be a real
    WebDriver one to count as the user gesture (a JS click may not); paused flips asynchronously, so wait
    for it rather than re-reading after a fixed delay.
    """
    orig = driver.current_window_handle
    try:
        if not _bilibili_open_video_tab(driver):
            return
        s0 = driver.execute_script(_BILIBILI_VIDEO_STATE_JS)
        if not s0:
            print('NO_VIDEO_EL')
        elif s0['paused']:
            print('ALREADY_PAUSED', json.dumps(s0))
        else:
            driver.find_element('css selector', '.bpx-player-ctrl-play').click()
            wait_js(driver, "document.querySelector('video').paused", 10, tick=0.3)
            s1 = driver.execute_script(_BILIBILI_VIDEO_STATE_JS)
            print('BEFORE:', json.dumps(s0))
            print('AFTER:', json.dumps(s1))
            print('PAUSED' if s1['paused'] else 'PAUSE_FAILED')
    finally:
        # the video tab is the user's; leave the session where it was, or its next navigation replaces
        # the page the user is watching.
        switch_to(driver, orig)


def bilibili_resume_playback(driver):
    """Resume if paused, then verify; prints RESUME_OK or RESUME_FAILED.

    Verify on the media clock, not on a duration; reading currentTime within the same media-clock tick
    returns the starting value, so the click alone proves nothing.
    """
    orig = driver.current_window_handle
    try:
        if not _bilibili_open_video_tab(driver):
            return
        s0 = driver.execute_script(_BILIBILI_VIDEO_STATE_JS)
        if not s0:
            print('NO_VIDEO_EL')
        else:
            if s0['paused']:
                driver.find_element('css selector', '.bpx-player-ctrl-play').click()
            wait_js(driver,
                    "!document.querySelector('video').paused"
                    " && document.querySelector('video').currentTime > %r" % s0['t'],
                    10,
                    tick=0.5)
            s1 = driver.execute_script(_BILIBILI_VIDEO_STATE_JS)
            print('BEFORE:', json.dumps(s0))
            print('AFTER:', json.dumps(s1))
            print('RESUME_OK' if (not s1['paused'] and s1['t'] > s0['t']) else 'RESUME_FAILED')
    finally:
        # the video tab is the user's; leave the session where it was, or its next navigation replaces
        # the page the user is watching.
        switch_to(driver, orig)


BILIBILI_PLAYING_JS = "!document.querySelector('video').paused"
BILIBILI_MOVING_JS = "!document.querySelector('video').paused && document.querySelector('video').currentTime > 1.0"


def bilibili_restart_video(driver):
    """Seek to 00:00 and wait for the clock to move; prints RESTARTED or FAILED.

    Bilibili resumes from account history, so force it to 00:00. After a seek the stream re-buffers and
    paused is already false while currentTime sits at 0; wait for the playing state, never read it once.
    """
    js = """const v = document.querySelector('video');
    if (!v) return null;
    return {paused: v.paused, t: v.currentTime, d: v.duration};"""

    if not driver.execute_script(js):
        raise RuntimeError('no <video> on this tab')
    driver.execute_script("document.querySelector('video').currentTime = 0;")
    if not wait_js(driver, BILIBILI_PLAYING_JS, 5, tick=0.3):
        driver.find_element('css selector', '.bpx-player-ctrl-play').click()

    ok = wait_js(driver, BILIBILI_MOVING_JS, 30, tick=2.0)
    print('RESTARTED' if ok else 'FAILED', json.dumps(driver.execute_script(js)))
