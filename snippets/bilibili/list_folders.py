"""List the account's favourite folders and save the summary as JSON."""

import json
import os
import tempfile

exec(open("snippets/bilibili/api.py").read())
exec(open("snippets/common/save_text.py").read())

BILIBILI_OUT_PATH = os.path.join(tempfile.gettempdir(), 'bili_folders.json')


def bilibili_list_folders(driver):
    """One printed line per folder, the same rows written to <tempdir>/bili_folders.json; returns the rows.

    attr bit 0 is the only reliable privacy flag: 默认收藏夹 has attr=1, the others carry it clear.
    """
    summary = [{
        'id': f['id'],
        'title': f['title'],
        'count': f['media_count'],
        'attr': f['attr']
    } for f in bilibili_read_fav_folders(driver)]
    save_text(json.dumps({
        'uid': bilibili_get_uid(driver),
        'folders': summary
    }, ensure_ascii=False, indent=1),
              BILIBILI_OUT_PATH,
              note='%d folders' % len(summary))
    for f in summary:
        print(f['id'], f['title'], f['count'], 'attr=%d' % f['attr'])
    return summary
