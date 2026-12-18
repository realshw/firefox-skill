"""Talk to bilibili's favourite APIs as the logged-in account."""

import json
import time

BILIBILI_GET_JS = """
// credentials:'include' is the whole authentication; the cookies of the logged-in tab ride along. The reply
// comes back as JSON text, and a failure as an "ERR:" string; a fetch that never ran cannot pass for data.
var url = arguments[0], cb = arguments[arguments.length - 1];
fetch(url, {credentials: 'include'})
  .then(r => r.json()).then(j => cb(JSON.stringify(j))).catch(e => cb('ERR:' + e));
"""

BILIBILI_POST_JS = """
// Form-encoded, not JSON; every api.bilibili.com write takes application/x-www-form-urlencoded with csrf
// in the body.
var url = arguments[0], params = arguments[1], cb = arguments[arguments.length - 1];
var fd = new URLSearchParams(params);
fetch(url, {method: 'POST', credentials: 'include',
  headers: {'Content-Type': 'application/x-www-form-urlencoded'}, body: fd.toString()})
  .then(r => r.json()).then(j => cb(JSON.stringify(j))).catch(e => cb('ERR:' + e));
"""

BILIBILI_BASE = 'https://api.bilibili.com'
BILIBILI_PAGE_SLEEP = 0.6


def _bilibili_parse_reply(res, what):
    if isinstance(res, str) and res.startswith('{'):
        return json.loads(res)
    raise RuntimeError('%s: %s' % (what, res))


def bilibili_get_uid(driver):
    """The logged-in uid, straight out of the DedeUserID cookie.

    Only a loaded bilibili page carries it; off such a tab the cookie is absent, and this raises
    "'NoneType' object is not subscriptable". A fetch from there reports NetworkError for the same reason.
    """
    return driver.get_cookie('DedeUserID')['value']


def bilibili_get_csrf(driver):
    """The bili_jct cookie; a write has to send it as csrf."""
    return driver.get_cookie('bili_jct')['value']


def bilibili_get_api(driver, path, **params):
    """GET an api.bilibili.com path as the logged-in user; params go into the query string.

    Auth is fetch(..., {credentials: 'include'}) from a bilibili.com tab; that tab must hold a loaded
    bilibili page, since a fresh about:blank one carries neither the cookies nor the origin. goto() picks
    the tab and loads a url; a call made on its own still needs that page loaded first.
    """
    url = BILIBILI_BASE + path
    if params:
        url += '?' + '&'.join('%s=%s' % (k, v) for k, v in params.items())
    return _bilibili_parse_reply(driver.execute_async_script(BILIBILI_GET_JS, url), path)


def bilibili_post_api(driver, path, params):
    """POST a form body to api.bilibili.com, with csrf filled in from the cookie.

    The csrf is bili_jct, read off the same tab the fetch rides.
    """
    params = dict(params)
    params['csrf'] = bilibili_get_csrf(driver)
    return _bilibili_parse_reply(driver.execute_async_script(BILIBILI_POST_JS, BILIBILI_BASE + path, params), path)


def bilibili_read_fav_folders(driver):
    """The account's own folders in list-all's shape (id, title, media_count, attr).

    GET /x/v3/fav/folder/created/list-all?up_mid=<uid>. attr bit 0 is the privacy flag, not a marker for
    默认收藏夹; private accounts have it set on every folder, the default one included. The default folder
    is the first row, and its title is the check that survives a rename.
    """
    data = bilibili_get_api(driver, '/x/v3/fav/folder/created/list-all',
                            up_mid=bilibili_get_uid(driver)).get('data') or {}
    return data.get('list') or []


def bilibili_read_folder_ids(driver, media_id):
    """One folder's entries as [{id, type}] from /x/v3/fav/resource/ids.

    No paging; cheap enough to re-pull the whole account for a verify. Two traps: a PGC type-24 entry is
    never in this list, and the endpoint shows an entry resource/list hides (a favourite whose video is
    gone still counts in media_count yet appears on no page of the list). The counts can differ with
    nothing lost. Its real use is a verify that still answers when resource/list is blocked; this route is
    separate and need not wait on it.
    """
    return bilibili_get_api(driver, '/x/v3/fav/resource/ids', media_id=media_id).get('data') or []


def bilibili_read_folder_medias(driver, media_id, sleep=BILIBILI_PAGE_SLEEP, order='mtime'):
    """Every media entry of one folder, page by page; has_more is the stop condition and ps the page size.

    GET /x/v3/fav/resource/list?media_id=&pn=&ps=<page size>: page until has_more, never until a short
    page. Media type 2 is video and 24 is PGC 番剧/film; a move or delete needs the real type.
    """
    out, pn = [], 1
    while True:
        data = bilibili_get_api(driver,
                                '/x/v3/fav/resource/list',
                                media_id=media_id,
                                pn=pn,
                                ps=20,
                                platform='web',
                                order=order,
                                type=0,
                                tid=0).get('data') or {}
        out.extend(data.get('medias') or [])
        if not data.get('has_more'):
            return out
        pn += 1
        time.sleep(sleep)
