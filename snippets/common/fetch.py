"""Fetch same-origin or CORS-allowed text and JSON from a loaded page without navigating."""

import json

_FETCH_JS = r"""
const url = arguments[0], opts = arguments[1] || {}, cb = arguments[arguments.length - 1];
fetch(url, Object.assign({credentials: 'same-origin'}, opts))
  .then(r => r.text().then(t => cb({status: r.status, body: t})))
  .catch(e => cb({error: String(e)}));
"""


def _fetch_reply(driver, url, timeout=60, opts=None):
    driver.set_script_timeout(timeout)
    reply = driver.execute_async_script(_FETCH_JS, url, opts or {})
    if not isinstance(reply, dict) or reply.get('error'):
        raise RuntimeError("%s: %s" % (url, reply.get('error') if isinstance(reply, dict) else reply))
    return reply


def fetch_text(driver, url, timeout=60, opts=None):
    """GET url as text from a tab allowed by the host's same-origin or CORS policy; return the body.

    A wrong host turns fetch into a NetworkError; a non-2xx status raises instead of passing for an empty
    body. opts merges into fetch's options, such as method or headers.
    """
    reply = _fetch_reply(driver, url, timeout=timeout, opts=opts)
    try:
        status = int(reply.get('status', 0))
    except (TypeError, ValueError):
        status = 0
    if not 200 <= status < 300:
        raise RuntimeError("%s: HTTP %s: %s" % (url, status, (reply.get('body') or '')[:300]))
    return reply.get('body', '')


def fetch_json(driver, url, timeout=60, opts=None):
    """GET url as parsed JSON from a tab allowed by the host's same-origin or CORS policy; return the value.

    Raises RuntimeError on HTTP or fetch failure; malformed JSON raises ValueError from the parser.
    """
    return json.loads(fetch_text(driver, url, timeout=timeout, opts=opts))
