"""Leave cloudmusic's 每日推荐 list open."""

exec(open("snippets/cloudmusic/open_rec.py").read())
exec(open("snippets/common/wait.py").read())

_CLOUDMUSIC_DAILY_JS = ('const t = document.querySelector("h1.recommend-title .recommend");'
                        'return !!t && t.innerText.includes("每日推荐");')

# The card is chosen and clicked inside one script: reading a span's rect from Python and clicking it later is
# two round trips, and the rec home re-renders between them, so the handle comes back stale.
_CLOUDMUSIC_DAILY_CARD_JS = """
const norm = s => s.replace(/\\s+/g, ' ').trim();
const cards = [...document.querySelectorAll('span')].filter(e => norm(e.textContent) === '每日推荐'
    && !e.closest('h1') && e.getBoundingClientRect().width > 0
    && e.getBoundingClientRect().x > 240);
if (!cards.length) return false;
// Topmost of the cards right of the sidebar: 每日推荐 is also the label of a lower row.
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
