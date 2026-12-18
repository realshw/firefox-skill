"""Read and edit a GitHub repo: its home page, README, tree, files, search results and About."""

import json
import os
import re
import tempfile
import time
from urllib.parse import quote
from selenium.webdriver.common.by import By

exec(open("snippets/common/navigate.py").read())
exec(open("snippets/common/output.py").read())


def github_open_repo(driver, slug, timeout=45):
    """Load a repo home page; return {name, desc, stars, forks}."""
    goto(driver, "https://github.com/" + slug.strip("/"))
    wait_js(driver, "!!document.querySelector('[data-testid=\"repo-name-link\"]')", timeout)
    info = github_read_repo_info(driver)
    print("REPO:", info["name"], "|", info["stars"], "stars |", info["forks"], "forks |", info["desc"][:80])
    return info


def github_read_repo_info(driver):
    """Current repo page as a dict.

    data-testid is stable; class names are CSS modules with a per-build hash. Match the module prefix with
    [class*=...] rather than the whole name.
    """
    js = """
    const t = s => { const e = document.querySelector(s); return e ? e.innerText.trim() : ''; };
    const num = s => { const m = t(s).match(/\\(([^)]+)\\)/); return m ? m[1] : t(s).replace(/^\\w+/, '').trim(); };
    const link = document.querySelector('[data-testid="repo-name-link"]');
    const d = document.querySelector('p[class*="SidebarAbout-module"]');
    return {name: link ? link.innerText.trim() : '',
            desc: d ? d.innerText.trim() : '',
            stars: num('[data-testid="star-button"]'),
            forks: num('[data-testid="fork-button"]')};
    """
    return driver.execute_script(js)


def github_read_readme(driver, out_path=None, limit=6000):
    """Save the rendered README (article.markdown-body) to out_path (default: the system temp dir)
    and print its head."""
    if not driver.execute_script("return !!document.querySelector('article.markdown-body')"):
        print("NO README on this page")
        return ''
    text = driver.execute_script("return document.querySelector('article.markdown-body').innerText")
    out_path = out_path or os.path.join(tempfile.gettempdir(), 'github_readme.md')
    with open(out_path, "w") as f:
        f.write(text + "\n")
    print("README saved:", out_path, "(" + str(len(text)) + " chars)")
    print(text[:limit])
    return text


def github_list_tree(driver, limit=80):
    """Print the entry names in the root listing (dirs and files, deduped, order kept).

    The tree is plain /tree/ and /blob/ links; d marks a dir and f a file.
    """
    seen = driver.execute_script("""
    const out = [], seen = new Set();
    document.querySelectorAll('a[href*="/tree/"], a[href*="/blob/"]').forEach(a => {
      const href = a.getAttribute('href');
      const name = href.split('/').slice(5).join('/');
      if (!name || seen.has(name)) return;
      seen.add(name);
      out.push((href.includes('/tree/') ? 'd ' : 'f ') + name);
    });
    return out;
    """)
    for s in seen[:limit]:
        print(s)
    return seen


def github_read_in_tab(driver, url, settle=1.2, timeout=30):
    """Load url in a tab of its own, return (body_text, content_type), then switch back.

    File contents cannot be fetch()ed (the raw url redirects cross-origin, and an API call loses the login);
    this *navigates* a tab and reads document.body, and Firefox renders text/plain in a <pre>. If switch_to()
    cannot return, stay on the fetched page rather than raising after a read that already succeeded.
    """
    orig = driver.current_window_handle
    driver.switch_to.new_window('tab')
    try:
        driver.get(url)
        wait_js(driver, "document.readyState === 'complete'", timeout, tick=0.4)
        # The <pre> body mounts a beat after readyState; an empty file never gets there and pays `settle`.
        wait_js(driver, "!!document.body && document.body.innerText.length > 0", settle, tick=0.2)
        text = driver.find_element("tag name", "body").text
        ctype = driver.execute_script("return document.contentType || ''")
        return text, ctype
    finally:
        try:
            if not switch_to(driver, orig):
                print("READ_TAB: the tab we came from is gone; staying on the fetched page")
        except Exception:
            pass  # the session itself is gone; nothing left to switch to


def github_raw_url(slug, path, ref='HEAD'):
    """https://github.com/<slug>/raw/<ref>/<path>; the redirecting form is the one that works."""
    return "https://github.com/" + slug.strip("/") + "/raw/" + ref + "/" + path.lstrip("/")


def _github_fetch(driver, slug, path, ref):
    text, ctype = github_read_in_tab(driver, github_raw_url(slug, path, ref))
    if ctype and not ctype.startswith('text/plain'):
        print("NO_FILE:", slug.strip('/') + "/" + path + " @" + ref, "->", ctype, "not text/plain (wrong path or ref?)")
        return '', ctype
    return text, ctype


def github_save_file(driver, slug, path, ref='HEAD', out_path=None):
    """Download one file's text to out_path (default: the system temp dir); return the text."""
    text, ctype = _github_fetch(driver, slug, path, ref)
    if not text:
        print("SAVE_FAILED: nothing to write")
        return ''
    out_path = save_text(text, out_path, os.path.basename(path.rstrip('/')) or 'github_file', note=ctype or '?')
    return text


def github_read_file(driver, slug, path, ref='HEAD', preview=0):
    """Return a file's text and print its exact length; preview > 0 prints that many chars."""
    text, ctype = _github_fetch(driver, slug, path, ref)
    print("FILE:", slug.strip('/') + "/" + path + " @" + ref, "->", len(text), "chars", "(" + (ctype or '?') + ")")
    if preview:
        print(text[:preview])
    return text


_GITHUB_KINDS = ('repositories', 'code', 'issues', 'pullrequests', 'users', 'discussions')

# A zero-result search renders no results-list at all; its embedded route data carries result_count 0,
# and the page says "Your search did not match any ...". Waiting only on results-list burns the timeout.
_GITHUB_SEARCH_STATE_JS = """
(() => {
  if (document.querySelector('[data-testid="results-list"]')) return 'results';
  const el = document.querySelector('script[data-target="react-app.embeddedData"]');
  if (el) {
    try {
      const route = JSON.parse(el.textContent).payload.blackbirdSearchRoute;
      if (route && route.result_count === 0 && !(route.errors || []).length) return 'noresults';
    } catch (e) {}
  }
  if (/Your search did not match any/.test(document.body.innerText || '')) return 'noresults';
  return null;
})()
"""

_GITHUB_ROWS_JS = """
// The result list's children include an "InfoBar" banner above the rows, and it carries a link or two of
// its own. Filter it out by class name (a string here, an SVGAnimatedString on some icons), or the first
// row of every search reads as the result count instead of a hit.
const list = document.querySelector('[data-testid="results-list"]');
if (!list) return [];
const rows = [...list.children].filter(el => !/InfoBar/i.test(typeof el.className === 'string' ? el.className : ''));
return rows.map(r => {
  const a = r.querySelector('a[data-testid="link-to-search-result"]');
  return {text: r.innerText.trim(),
          href: a ? a.getAttribute('href') : '',
          hrefs: [...r.querySelectorAll('a[href]')].map(x => x.getAttribute('href')),
          anchors: [...r.querySelectorAll('a[href]')].map(x => ({href: x.getAttribute('href'), text: x.innerText.trim()}))};
});
"""


def github_goto_search(driver, query, kind='repositories', timeout=45):
    """Load a search results page and wait for results or GitHub's explicit no-results state; return the url."""
    if kind not in _GITHUB_KINDS:
        raise ValueError("kind must be one of " + ", ".join(_GITHUB_KINDS))
    url = "https://github.com/search?q=" + quote(query) + "&type=" + kind
    goto(driver, url)
    state, _ = wait_value(lambda: driver.execute_script("return (%s)" % _GITHUB_SEARCH_STATE_JS),
                          timeout=timeout,
                          tick=0.5)
    print("SEARCH:", kind, "|", state or "unsettled", "|", (driver.title or '')[:70])
    return url


def _github_abs_url(href):
    if not href:
        return ''
    return href if href.startswith('http') else "https://github.com" + href


def github_search(driver, query, kind='repositories', limit=10, timeout=45):
    """Print and return [{title, url, extra}] for a GitHub search; kind see _GITHUB_KINDS.

    Every result kind is rows under [data-testid="results-list"], whose first child can be a banner; filter
    rows by name. Code hits carry [data-testid="link-to-search-result"]; other rows hold ordinary links. Code
    search needs the signed-in account; q rides in one percent-encoded string, free text and qualifiers
    together: "webdriver.Firefox language:Python".
    """
    github_goto_search(driver, query, kind, timeout=timeout)
    rows = driver.execute_script(_GITHUB_ROWS_JS)
    out, seen = [], set()
    for r in rows or []:
        text, href = r['text'], r['href']
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        if not lines:
            continue
        if kind == 'code':
            m = re.match(r"([\w.-]+/[\w.-]+)\s*·\s*(.+)$", lines[0])
            repo, path = (m.group(1), m.group(2)) if m else ('', lines[0])
            url = _github_abs_url(href)
            title, extra = repo + "/" + path, " ".join(lines[1:])[:300]
        elif kind in ('issues', 'pullrequests'):
            hit = next((a for a in r['anchors'] if re.search(r"/(issues|pull)/\d+", a['href'] or '')), None)
            url = _github_abs_url(hit['href']) if hit else ''
            # an issue row's first line is the repo name; the title is the anchor's own text
            title = (hit['text'] if hit and hit['text'] else (lines[1] if len(lines) > 1 else lines[0]))
            extra = " ".join(lines[1:])[:200]
            if extra.startswith(title):
                extra = extra[len(title):].strip()
        else:
            name = lines[0]
            if not re.match(r"^[\w.-]+/[\w.-]+$", name):
                name = next((h.strip('/') for h in r['hrefs'] if re.match(r"^/[\w.-]+/[\w.-]+$", h or '')), lines[0])
            url = _github_abs_url("/" + name.strip('/'))
            title, extra = name, " ".join(lines[1:])[:200]
        if not url or url in seen:
            continue
        seen.add(url)
        out.append({'title': title, 'url': url, 'extra': extra})
    for r in out[:limit]:
        print("-", r['title'], "|", r['extra'][:120] if r['extra'] else '', "|", r['url'])
    print("RESULTS", len(out))
    return out


_GITHUB_BACKDROP = "[class*=Dialog-Backdrop]"
_GITHUB_DESC = 'input[placeholder="Short description of this repository"], input[maxlength="350"]'

_GITHUB_STATE_JS = """
// Sections are named by their visible label, never by checkbox id; the ids are React-generated. The
// description reads off the sidebar, not the dialog, so a caller can report what was there before.
const out = {desc: null, sections: {}};
const d = document.querySelector('p[class*=SidebarAbout-module]');
out.desc = d ? d.innerText.trim() : null;
for (const c of document.querySelectorAll('[class*=Dialog] input[type=checkbox]')) {
  const l = c.closest('label') || document.querySelector('label[for="' + c.id + '"]');
  const name = l ? l.innerText.trim() : c.id;
  out.sections[name] = c.checked;
}
return out;
"""


def _github_open_dialog(driver, timeout=15):
    # The gear toggles; clicking it on an open dialog closes the dialog, so check the backdrop first.
    if driver.execute_script("return !!document.querySelector(%r)" % _GITHUB_BACKDROP):
        return
    gear = [
        b for b in driver.find_elements(By.CSS_SELECTOR, "button")
        if (b.get_attribute("aria-label") or "") == "Edit repository metadata" and b.is_displayed()
    ]
    if not gear:
        raise RuntimeError("no About gear; logged out?")
    driver.execute_script("arguments[0].scrollIntoView({block:'center'})", gear[0])
    time.sleep(0.5)
    gear[0].click()
    if not wait_js(driver, "!!document.querySelector(%r)" % _GITHUB_BACKDROP, timeout):
        raise RuntimeError("about dialog did not open")


def _github_set_desc(driver, text):
    # React accepts the value silently and posts the old one otherwise.
    got = driver.execute_script(
        """
    const box = document.querySelector(arguments[1]);
    if (!box) return null;
    // React keeps its own copy of the value; assigning box.value leaves that copy stale and Save posts
    // the old text. The prototype setter plus input/change events is what React listens to.
    const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
    box.focus();
    set.call(box, arguments[0]);
    for (const t of ["input", "change"]) box.dispatchEvent(new Event(t, {bubbles: true}));
    return box.value;
    """, text, _GITHUB_DESC)
    if got != text:
        raise RuntimeError("description field did not take the text: %r" % (got))


def _github_set_sections(driver, wanted):
    for name, want in wanted.items():
        state = driver.execute_script(
            """
        const l = [...document.querySelectorAll('[class*=Dialog] label')]
                    .find(e => e.innerText.trim() === arguments[0]);
        if (!l) return null;
        const c = l.querySelector('input[type=checkbox]') || document.getElementById(l.htmlFor);
        if (c.checked === arguments[1]) return c.checked;
        l.click();
        return c.checked;
        """, name, bool(want))
        if state is None:
            raise RuntimeError("no checkbox labelled %r" % (name))
        if state != bool(want):
            raise RuntimeError("checkbox %r did not flip, still %r" % (name, state))


def github_edit_about(driver, new_desc=None, sections=None, timeout=20):
    """Rewrite the About description and/or home-page sections; return (before, after).

    The gear toggles; check for the dialog before clicking the gear. The description is an input with a
    random React id; identify it by its placeholder and set it through the native value setter plus an
    input event. Checkboxes flip through their label. Save closes the dialog only on a server ack; the
    backdrop vanishing is the confirmation.
    """
    _github_open_dialog(driver)
    before = driver.execute_script(_GITHUB_STATE_JS)
    if new_desc is not None:
        _github_set_desc(driver, new_desc)
    if sections:
        _github_set_sections(driver, sections)
    time.sleep(0.5)
    save = [
        b for b in driver.find_elements(By.CSS_SELECTOR, "button")
        if b.is_displayed() and b.text.strip() == "Save changes"
    ]
    if not save:
        raise RuntimeError("Save changes button not found")
    save[-1].click()
    if not wait_js(driver, "!document.querySelector(%r)" % _GITHUB_BACKDROP, timeout):
        raise RuntimeError("dialog stayed open after Save; check the console for a failed request")
    if new_desc is not None:
        # The backdrop goes on the server ack; the sidebar About repaints a beat later. Wait for the saved
        # text instead of a second and hope.
        wait_js(driver,
                "((document.querySelector('p[class*=SidebarAbout-module]') || {}).innerText || '')"
                ".trim() === %s" % json.dumps(new_desc.strip()),
                timeout=10)
    after = driver.execute_script(_GITHUB_STATE_JS)
    print("ABOUT:", repr(before), "->", repr(after))
    return before, after
