"""Check a bilibili reorg the cheap way: compare folder ids."""

import json
from collections import Counter

exec(open("snippets/bilibili/api.py").read())
exec(open("snippets/common/pad.py").read())


def bilibili_verify_ids(driver, baseline):
    """{'ok','lost','new','dup','folders','where'} after printing the per-folder table — a move batch's verdict.

    baseline is a bilibili_dump_all dict or its JSON path; folders are matched by id, so a rename is not read as
    one folder emptied and another filled. bilibili_verify_reorg's cheap sibling: the same comparison by folder
    id, but from bilibili_read_folder_ids instead of a page-by-page dump, so it costs one request per folder and
    keeps answering when resource/list is 412 (risk control blocks that one endpoint alone; list-all, view and
    ids still answer 200). Trade-off: ids carry no titles, so a lost entry is reported by avid alone — `where`
    names the folder each lost or new avid sits in, and bilibili_verify_reorg is the one that names the video.

    `new` is no failure and can fire on a clean reorg: the ids endpoint shows an entry resource/list hides (a
    favourite whose video was deleted still counts in media_count yet is on no page of the list), so a dump
    baseline cannot hold it. dup is forgiven when the baseline already held that avid twice, the rule
    bilibili_verify_reorg applies — a duplicate predating this reorg does not fail it.
    """
    if isinstance(baseline, str):
        baseline = json.load(open(baseline))
    # The ids endpoint never lists PGC type 24, so the baseline side is filtered to type 2 as well — or a
    # folder holding one reads short on every run.
    before = {v['id']: (k, [m['id'] for m in v['medias'] if m.get('type') == 2]) for k, v in baseline.items()}
    now = {}
    for f in bilibili_read_fav_folders(driver):
        now[f['id']] = (f['title'], [m['id'] for m in bilibili_read_folder_ids(driver, f['id'])])
    before_flat = [a for _, ids in before.values() for a in ids]
    before_ids = set(before_flat)
    now_flat = [a for _, ids in now.values() for a in ids]
    now_ids = set(now_flat)
    lost = sorted(before_ids - now_ids)
    new = sorted(now_ids - before_ids)
    dup = [a for a, n in Counter(now_flat).items() if n > 1]
    before_dup = {a for a, n in Counter(before_flat).items() if n > 1}
    # The folder each lost or new avid sits in, answered here: the point of pulling ids is to act on the
    # verdict, and a caller left to find the folder itself pays the same 27 requests over again.
    where = {
        'lost': {
            a: [t for t, ids in before.values() if a in ids]
            for a in lost
        },
        'new': {
            a: [t for t, ids in now.values() if a in ids]
            for a in new
        },
    }
    print('%-14s %6s %6s %5s %5s' % ('folder', 'before', 'after', '+in', '-out'))
    folders = {}
    # Biggest folder first: that is where a wrong move shows up, and the table is read from the top.
    for mid in sorted(set(before) | set(now), key=lambda m: -len((now.get(m) or before.get(m))[1])):
        title = (now.get(mid) or before.get(mid))[0]
        b = set((before.get(mid) or (None, []))[1])
        a = set((now.get(mid) or (None, []))[1])
        mark = '' if mid in before and mid in now else ('  NEW' if mid not in before else '  GONE')
        print(pad(title, 14), '%6d %6d %5d %5d%s' % (len(b), len(a), len(a - b), len(b - a), mark))
        folders[title] = {'before': len(b), 'after': len(a), 'in': len(a - b), 'out': len(b - a)}
    for a in lost:
        print('LOST', a, '|', ', '.join(where['lost'][a]) or '?')
    if new:
        print('NEW ITEMS', len(new), '- favourited since the baseline, or an entry resource/list hides')
        for a in new:
            print('    ', a, '|', ', '.join(where['new'][a]) or '?')
    if dup:
        print('DUP', dup)
    ok = not lost and all(a in before_dup for a in dup)
    print('TOTAL', len(now_flat), '| unique', len(now_ids), '| lost', len(lost), '| new', len(new), '| dup', len(dup))
    print('VERIFY:', 'ALL GOOD' if ok else 'CHECK NEEDED')
    return {'ok': ok, 'lost': lost, 'new': new, 'dup': dup, 'folders': folders, 'where': where}
