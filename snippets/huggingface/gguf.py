"""List a Hugging Face repo's files through its own API, and pick a GGUF the way llama.cpp's -hf does."""

import json
import re

# 同一个 API 布局：镜像站只是 huggingface.co 的反向代理，/api/models/... 也一起镜像了
HUGGINGFACE_HUBS = {
    'huggingface': 'https://huggingface.co',
    'mirror': 'https://hf-mirror.com',
}

HUGGINGFACE_FETCH_JS = """
// Same-origin fetch, so the tab has to be on the hub being asked already or CORS turns the reply into 'ERR:'.
// The status rides along with the body: a 401 must not pass for an empty file list.
var url = arguments[0], cb = arguments[arguments.length - 1];
fetch(url, {credentials: 'include', headers: {'Accept': 'application/json'}})
  .then(r => r.text().then(t => cb(JSON.stringify({status: r.status, body: t}))))
  .catch(e => cb('ERR:' + e));
"""

# common/download.cpp: the sidecar kinds its -hf plan fills in, and the substring each is spotted by
HUGGINGFACE_SIDECAR_KEYWORDS = ('mmproj', 'mtp-', 'dflash-', 'eagle3-', 'dspark-')

_GGUF_SPLIT_RE = re.compile(r'^(.+)-([0-9]{5})-of-([0-9]{5})$', re.I)
_GGUF_TAG_RE = re.compile(r'[-.]([A-Z0-9_]+)$', re.I)


def hf_hub_url(hub='huggingface'):
    """The base url of a hub — 'huggingface', 'mirror', or any url passed through untouched.

    No trailing slash, because every path this file builds starts with '/'.
    """
    return HUGGINGFACE_HUBS.get(hub, hub).rstrip('/')


def hf_api_get(driver, path, hub='huggingface', timeout=60):
    """GET <hub><path> as JSON from a tab already loaded on that hub; returns the parsed body.

    Raises RuntimeError on a non-200 or on a fetch that never ran, so a blocked request cannot be mistaken
    for an empty result. The tab must be on the same origin: goto(hub) first, or the fetch reports NetworkError.
    """
    url = hf_hub_url(hub) + path
    driver.set_script_timeout(timeout)
    res = driver.execute_async_script(HUGGINGFACE_FETCH_JS, url)
    if not isinstance(res, str) or not res.startswith('{'):
        raise RuntimeError('%s: %s' % (path, res))
    reply = json.loads(res)
    if reply['status'] != 200:
        raise RuntimeError('%s: HTTP %s: %s' % (path, reply['status'], reply['body'][:300]))
    return json.loads(reply['body'])


def hf_repo_files(driver, repo, revision='main', hub='huggingface', kind='models'):
    """Every file path in a repo at a revision — the call llama.cpp's -hf makes (hf-cache.cpp get_repo_files).

    /api/models/<repo>/tree/<rev>?recursive=true returns both directories and files, and only 'file' entries
    carry a path worth downloading. huggingface.co caps a page at a fixed entry count and llama.cpp does not
    follow the Link header either, so a repo bigger than that comes back truncated here too.
    """
    tree = hf_api_get(driver, '/api/%s/%s/tree/%s?recursive=true' % (kind, repo, revision), hub=hub)
    return [item['path'] for item in tree if item.get('type') == 'file']


def gguf_split_info(path):
    """{'prefix', 'tag', 'index', 'count'} for a .gguf path, or None — port of get_gguf_split_info.

    '-00001-of-00002' collapses into prefix (tag included), index and count; the tag is the last [-._0-9A-Z]
    run before '.gguf' upper-cased, so 'model-Q4_K_M.gguf' -> Q4_K_M and a bare 'model.gguf' -> ''. Every
    decision llama.cpp makes about a file starts from this: which shards belong together, how many bits a
    quant has, whether ':F16' matches.
    """
    if not path.lower().endswith('.gguf'):
        return None
    prefix = path[:-5]
    index, count = 1, 1
    m = _GGUF_SPLIT_RE.match(prefix)
    if m:
        prefix, index, count = m.group(1), int(m.group(2)), int(m.group(3))
    tag = ''
    m = _GGUF_TAG_RE.search(prefix)
    if m:
        tag = m.group(1).upper()
    return {'prefix': prefix, 'tag': tag, 'index': index, 'count': count}


def _gguf_quant_bits(tag):
    """Q4_0 -> 4, F16 -> 16, NVFP4 -> 4, Q8_K_M -> 8: the first number in a tag, as stringify-heavy as stoi."""
    m = re.search(r'[0-9]', tag or '')
    if not m:
        return 0
    return int(re.match(r'[0-9]+', tag[m.start():]).group(0))


def gguf_is_model(path):
    """True when a .gguf is a model rather than an imatrix calibration dump or an mmproj/mtp-style sidecar."""
    if not path.lower().endswith('.gguf'):
        return False
    name = path.rsplit('/', 1)[-1]
    return 'imatrix' not in name and not any(k in name for k in HUGGINGFACE_SIDECAR_KEYWORDS)


def hf_pick_gguf(files, tag=''):
    """The one GGUF llama.cpp's -hf would load from a repo's file list — port of find_best_model.

    tag matches as a whole filename token, case-insensitively, so ':F16' never matches a *BF16* file — that
    regex (^|[-./])TAG[.-] is the whole reason a doomed ':q4' does not silently load a different quant. With
    no tag the order is Q4_K_M, then Q8_0, and only then the first model file — the --help text stops short of
    that middle step. Of a -00001-of-00002 set only the first shard is ever returned. Returns '' if no model.
    """
    for t in ([tag] if tag else ['Q4_K_M', 'Q8_0']):
        pattern = re.compile(r'(^|[-./])' + re.escape(t) + r'[.-]', re.I)
        for path in files:
            if gguf_is_model(path) and pattern.search(path):
                info = gguf_split_info(path)
                if info['count'] > 1 and info['index'] != 1:
                    continue
                return path
    if tag:
        return ''
    for path in files:
        if gguf_is_model(path):
            info = gguf_split_info(path)
            if info['count'] > 1 and info['index'] != 1:
                continue
            return path
    return ''


def hf_pick_sidecar(files, model, keyword, tag=''):
    """The mmproj/mtp/dflash/eagle3/dspark file that belongs to model — port of find_best_sibling.

    Candidates must sit in the model's own directory, so a repo that keeps mmproj files for several models
    never hands the wrong projector to this one. Ties go to an exact '-TAG.' match, then to the quantisation
    closest in bit count to tag (or, without a tag, to the model's own). Returns '' when nothing matches.
    """
    best, best_depth, best_diff, best_exact = '', -1, 0, False
    tag_upper = (tag or '').upper()
    model_bits = _gguf_quant_bits(tag_upper or (gguf_split_info(model) or {}).get('tag', ''))
    model_dirs = model.split('/')[:-1]

    for path in files:
        if not path.lower().endswith('.gguf') or keyword not in path:
            continue
        if path.split('/')[:-1] != model_dirs:
            continue
        bits = _gguf_quant_bits((gguf_split_info(path) or {}).get('tag', ''))
        exact = bool(tag_upper) and ('-' + tag_upper + '.') in path.upper()
        depth = len(model_dirs)
        if (best_depth < 0 or depth > best_depth or (depth == best_depth and exact and not best_exact)
                or (depth == best_depth and exact == best_exact and abs(bits - model_bits) < best_diff)):
            best, best_depth, best_diff, best_exact = path, depth, abs(bits - model_bits), exact
    return best


def hf_gguf_plan(files, tag='', primary=''):
    """What -hf repo[:tag] resolves to: {'primary', 'shards', 'mmproj', 'mtp', 'dflash', 'eagle3', 'dspark', 'preset'}.

    When a 'preset.ini' sits at the repo root it wins over everything and means router mode — llama-server then fetches
    only that file and reads the model list out of it, so primary stays ''. primary= names the file outright,
    which is what -hff does: the tag is then ignored for the model but still rounds up draft-model sidecars.
    Shards keep the repo's order, which is what the split naming already guarantees; sidecars the repo does
    not ship stay ''.
    """
    plan = {k: '' for k in ('primary', 'mmproj', 'mtp', 'dflash', 'eagle3', 'dspark', 'preset')}
    plan['shards'] = []
    if 'preset.ini' in files:
        plan['preset'] = 'preset.ini'
        return plan

    primary = primary or hf_pick_gguf(files, tag)
    if not primary:
        return plan
    plan['primary'] = primary

    info = gguf_split_info(primary)
    if info['count'] <= 1:
        plan['shards'] = [primary]
    else:
        plan['shards'] = [
            p for p in files if (gguf_split_info(p) or {}).get('count') == info['count'] and (
                gguf_split_info(p) or {}).get('prefix') == info['prefix']
        ]

    plan['mmproj'] = hf_pick_sidecar(files, primary, 'mmproj')
    for name, keyword in (('mtp', 'mtp-'), ('dflash', 'dflash-'), ('eagle3', 'eagle3-'), ('dspark', 'dspark-')):
        plan[name] = hf_pick_sidecar(files, primary, keyword, tag)
    return plan
