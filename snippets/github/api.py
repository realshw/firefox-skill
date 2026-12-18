"""Query the GitHub JSON API from a tab already open on github.com."""

from urllib.parse import urlencode

exec(open("snippets/common/fetch.py").read())

GITHUB_API_BASE = "https://api.github.com"


def github_api_url(path, **params):
    """Build an api.github.com url from a path ('/repos/...' or 'repos/...'), full url, and query params."""
    if path.startswith('http'):
        url = path
    else:
        url = GITHUB_API_BASE + (path if path.startswith('/') else '/' + path)
    if params:
        query = {k: ('true' if v is True else 'false' if v is False else v) for k, v in params.items() if v is not None}
        url += ('&' if '?' in url else '?') + urlencode(query)
    return url


def github_api_get(driver, path, timeout=60, **params):
    """Return the parsed JSON for a GitHub API path, with params appended as query values.

    api.github.com allows CORS from github.com, so the tab should already be on github.com; another host
    can turn the fetch into a NetworkError. Raises RuntimeError on HTTP/fetch failure.
    """
    return fetch_json(driver, github_api_url(path, **params), timeout=timeout)
