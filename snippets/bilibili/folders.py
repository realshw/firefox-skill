"""Create, rename, delete and fill bilibili favourite folders."""

import json
import time

exec(open("snippets/bilibili/api.py").read())


def bilibili_read_folder_list(driver):
    """The account's own folders as list-all reports them; the settled attr, not the add response."""
    return bilibili_read_fav_folders(driver)


def bilibili_delete_folders(driver, media_ids):
    """POST /x/v3/fav/folder/del; accepts a single int, a comma-separated string, or an iterable of ints.

    默认收藏夹 cannot be deleted, and neither can any folder that still holds entries.
    """
    if isinstance(media_ids, int):
        media_ids = str(media_ids)
    elif not isinstance(media_ids, str):
        media_ids = ','.join(str(m) for m in media_ids)
    return bilibili_post_api(driver, '/x/v3/fav/folder/del', {'media_ids': media_ids})


def bilibili_create_folder(driver, title, intro='', privacy=1):
    """The settled or created folder, None when the add fails; prints CREATED with the settled attr.

    privacy sets bit 0 of attr. Never compare the whole number; add returns it unsettled, so the value is
    read back from list-all.
    """
    j = bilibili_post_api(driver, '/x/v3/fav/folder/add', {
        'title': title,
        'intro': intro,
        'privacy': str(privacy),
        'cover': ''
    })
    if j.get('code') != 0:
        print('CREATE_FAILED:', j.get('code'), j.get('message'))
        return None
    time.sleep(1.5)
    created = (j.get('data') or {})
    settled = next((f for f in bilibili_read_folder_list(driver) if f['id'] == created.get('id')), None)
    print('CREATED: %s id=%s attr=%s (privacy=%d)' % (title, created.get('id'), (settled or {}).get('attr'), privacy))
    return settled or created


def bilibili_read_folder_info(driver, media_id):
    """data.info for one folder."""
    return (bilibili_get_api(driver, '/x/v3/fav/resource/list', media_id=media_id, pn=1, ps=1,
                             platform='web').get('data') or {}).get('info') or {}


def bilibili_read_first_cover(driver, media_id):
    """Cover URL of the folder's first video; the obvious thing to put on the folder itself."""
    medias = (bilibili_get_api(
        driver, '/x/v3/fav/resource/list', media_id=media_id, pn=1, ps=1, platform='web', order='mtime', type=0,
        tid=0).get('data') or {}).get('medias') or []
    return (medias[0].get('cover') or '') if medias else ''


def bilibili_rename_folder(driver, media_id, title=None, intro=None, privacy=None, cover=None):
    """Edit a folder, keeping title / intro / privacy / cover unless told otherwise.

    edit overwrites every field it is given and cover='' wipes it; an unset arg comes from
    bilibili_read_folder_info (list-all lacks intro). 默认收藏夹 cannot be renamed or deleted.
    """
    info = bilibili_read_folder_info(driver, media_id)
    if not info:
        print('RENAME_FAILED: no such folder', media_id)
        return False
    if title is None:
        title = info.get('title')
    if intro is None:
        intro = info.get('intro') or ''
    if privacy is None:
        # bit 0 is the privacy flag itself; this keeps a private folder private instead of publishing it.
        privacy = 1 if int(info.get('attr') or 0) & 1 else 0
    if cover is None:
        cover = info.get('cover') or ''
    j = bilibili_post_api(driver, '/x/v3/fav/folder/edit', {
        'media_id': str(media_id),
        'title': title,
        'intro': intro,
        'privacy': str(privacy),
        'cover': cover
    })
    ok = j.get('code') == 0
    if ok:
        print('EDITED: %s | intro=%r | cover=%s' % (title, intro, 'set' if cover else 'empty'))
    else:
        print('RENAME_FAILED: %s (%s)' % (info.get('title'), j.get('message')))
    return ok


def _bilibili_read_entry(item):
    if isinstance(item, (tuple, list)):
        return '%d:%d' % (int(item[0]), int(item[1]))
    if isinstance(item, str):
        return item
    return '%d:2' % int(item)


def _bilibili_read_avid(item):
    if isinstance(item, (tuple, list)):
        return int(item[0])
    return int(str(item).split(':')[0])


def _bilibili_present(driver, media_id, use_list):
    # resource/ids never lists PGC type-24, and survives resource/list 412s.
    if use_list:
        return {m['id'] for m in bilibili_read_folder_medias(driver, media_id)}
    try:
        return {e['id'] for e in bilibili_read_folder_ids(driver, media_id)}
    except RuntimeError:
        return {m['id'] for m in bilibili_read_folder_medias(driver, media_id)}


def _bilibili_wait_in_folder(driver, media_id, avids, tries=6, sleep=1.5):
    # After a move, list briefly serves the old folder; poll until every avid is listed.
    want = [_bilibili_read_avid(a) for a in avids]
    use_list = any(_bilibili_read_entry(a).endswith(':24') for a in avids)
    for attempt in range(1, tries + 1):
        present = _bilibili_present(driver, media_id, use_list)
        missing = [a for a in want if a not in present]
        if not missing:
            return [], attempt
        if attempt < tries:
            time.sleep(sleep)
    return missing, tries


def bilibili_move_videos(driver, plan, out_path=None, verify=True):
    """[{'target','mid','count','ok','code','missing','resp'}], one row per batch, printed as it goes.

    plan is a dict or a path to it: {"src_media_id": 0, "targets": [{"mid": 0, "name": "folder",
    "avids": [123, "456:24", (789, 24)]}]}. API: POST /x/v3/fav/resource/move (src_media_id, tar_media_id,
    mid, resources="<avid>:<type>,...", csrf). The type must be the list entry's own (PGC film / 番剧 are
    24); a wrong one is accepted with exactly the {"code": 0, "data": 0} a real move returns, so the reply
    proves nothing either way. `data` is not a count either (a batch that moved every item still answers
    0, and so does one that moved none). Hence verify: ok comes from re-pulling the target folder.
    """
    if isinstance(plan, str):
        plan = json.load(open(plan))
    account, src = bilibili_get_uid(driver), plan['src_media_id']
    results = []
    for t in plan['targets']:
        resources = ','.join(_bilibili_read_entry(a) for a in t['avids'])
        j = bilibili_post_api(driver, '/x/v3/fav/resource/move', {
            'src_media_id': src,
            'tar_media_id': t['mid'],
            'mid': account,
            'resources': resources,
            'platform': 'web'
        })
        code_ok = j.get('code') == 0
        missing, tries = [], 0
        if code_ok and verify:
            missing, tries = _bilibili_wait_in_folder(driver, t['mid'], t['avids'])
        ok = code_ok and not missing
        results.append({
            'target': t['name'],
            'mid': t['mid'],
            'count': len(t['avids']),
            'ok': ok,
            'code': j.get('code'),
            'missing': missing,
            'resp': j
        })
        if ok:
            print('OK  ', t['name'], len(t['avids']), 'items landed',
                  '(settled after %d pull%s)' % (tries, '' if tries == 1 else 's'))
        else:
            print('FAIL', t['name'], len(t['avids']), 'items |', 'code:', j.get('code'), j.get('message'),
                  '| not in target:', missing or '(code rejected)')
        time.sleep(2)
    ok_n = sum(1 for r in results if r['ok'])
    print('DONE %d/%d batches ok' % (ok_n, len(results)))
    if out_path:
        json.dump(results, open(out_path, 'w'), ensure_ascii=False, indent=1)
    return results


def bilibili_remove_from_folder(driver, avids, media_id, sleep_s=1.5):
    """[{'avid','ok','resp'}] with OK/FAIL printed per entry; avids are ints (type 2) or "<id>:<type>".

    PGC entries are 24. API: POST /x/v3/fav/resource/deal (rid, type, del_media_ids, csrf). success_num
    counts additions only; a delete that worked answers data {"success_num": 0}. ok comes from code alone,
    and the real proof is a re-pull of the list; a dead entry lingers there for a moment after the call.
    """
    out = []
    for item in avids:
        if isinstance(item, (tuple, list)):
            avid, rtype = int(item[0]), str(item[1])
        elif isinstance(item, str):
            avid, rtype = item.split(':')[:2]
            avid = int(avid)
        else:
            avid, rtype = int(item), '2'
        j = bilibili_post_api(driver, '/x/v3/fav/resource/deal', {
            'rid': avid,
            'type': rtype,
            'add_media_ids': '',
            'del_media_ids': media_id,
            'platform': 'web'
        })
        ok = j.get('code') == 0
        out.append({'avid': avid, 'ok': ok, 'resp': j})
        print(('OK  ' if ok else 'FAIL'), 'del', avid, 'type', rtype, 'from', media_id, '|',
              j.get('message', j.get('raw')))
        time.sleep(sleep_s)
    return out
