"""Read a GGUF file's metadata block off the hub with one ranged request, without downloading the weights."""

import base64
import struct

exec(open("snippets/huggingface/gguf.py").read())

_GGUF_SCALAR = {
    0: ("<?", 1),
    1: ("<b", 1),
    2: ("<h", 2),
    3: ("<H", 2),
    4: ("<i", 4),
    5: ("<I", 4),
    6: ("<f", 4),
    7: ("<?", 1),
    10: ("<q", 8),
    11: ("<Q", 8),
    12: ("<d", 8),
    13: ("<?", 1),
    14: ("<i", 4),
    15: ("<q", 8),
}


def hf_range_bytes(driver, path, start=0, length=600000, hub="huggingface", timeout=180):
    """The first `length` bytes of a hub file at byte offset `start`, as bytes.

    Hub blobs answer Range requests with 206, so a few hundred KB of a 4-bit GGUF's metadata is all that moves
    — the alternative is a multi-GB download just to see `general.architecture`. The tab must already be on the
    hub's origin (goto(hf_hub_url()) first); the bytes are base64'd inside the page because execute_script
    cannot hand back an ArrayBuffer, and String.fromCharCode is applied in chunks so a large range cannot blow
    the argument limit. driver.set_script_timeout keeps the async script alive past the 30s default on a slow
    mirror.
    """
    driver.set_script_timeout(timeout)
    b64 = driver.execute_async_script(
        """
        const url = arguments[0], start = arguments[1], length = arguments[2],
              done = arguments[arguments.length - 1];
        fetch(url, {headers: {Range: 'bytes=' + start + '-' + (start + length - 1)}})
          .then(res => res.arrayBuffer().then(ab => {
            const u = new Uint8Array(ab), chunk = 8192;
            let s = '';
            for (let i = 0; i < u.length; i += chunk) {
              s += String.fromCharCode.apply(null, u.subarray(i, i + chunk));
            }
            done(btoa(s));
          }))
          .catch(e => done('ERR ' + e));
        """,
        "/" + path.lstrip("/"),
        start,
        length,
    )
    if not isinstance(b64, str) or b64.startswith("ERR "):
        raise RuntimeError("range fetch of %s failed: %s" % (path, b64))
    return base64.b64decode(b64)


def _str_at(data, off):
    n, = struct.unpack_from("<Q", data, off)
    off += 8
    return data[off:off + n].decode("utf-8", "replace"), off + n


def _value_at(data, off, kind):
    """(value, next_offset) for one GGUF metadata value; tokenizer id arrays collapse to a count."""
    if kind == 8:
        return _str_at(data, off)
    if kind == 9:
        elem, = struct.unpack_from("<I", data, off)
        count, = struct.unpack_from("<Q", data, off + 4)
        off += 12
        if elem == 8:
            for _ in range(count):
                _, off = _str_at(data, off)
            return "<%d strings>" % count, off
        return "<%d x type %d>" % (count, elem), off + _GGUF_SCALAR[elem][1] * count
    fmt, size = _GGUF_SCALAR[kind]
    value, = struct.unpack_from(fmt, data, off)
    return value, off + size


def gguf_header(driver, repo, path=None, limit=600000, hub="huggingface", kind="models"):
    """A GGUF's metadata as {'version', 'tensor_count', 'kv'}, read from the head of the file.

    path=None takes the file hf_pick_gguf() would load, the same one llama.cpp's -hf fetches. Parsing stops
    cleanly on a cut-off buffer (a big tokenizer array can run past `limit`) and returns the keys read so far,
    because general.architecture and the llama.* hyperparameters all sit before the tokenizer. Raises when the
    magic is not GGUF, so a browsed blob of some other format is not read as metadata.
    """
    if path is None:
        path = hf_pick_gguf(hf_repo_files(driver, repo, hub=hub, kind=kind))
        if not path:
            raise RuntimeError("no GGUF in %s" % repo)
    data = hf_range_bytes(driver, "%s/resolve/main/%s" % (repo, path), 0, limit, hub=hub)
    if data[:4] != b"GGUF":
        raise RuntimeError("%s is not a GGUF (magic %r)" % (path, data[:4]))
    version, = struct.unpack_from("<I", data, 4)
    tensor_count, kv_count = struct.unpack_from("<QQ", data, 8)
    off = 24
    kv = {}
    for _ in range(kv_count):
        try:
            key, off = _str_at(data, off)
            kt, = struct.unpack_from("<I", data, off)
            off += 4
            kv[key], off = _value_at(data, off, kt)
        except struct.error:
            break
    return {
        "path": path,
        "version": version,
        "tensor_count": tensor_count,
        "kv_count": kv_count,
        "kv": kv,
    }


def gguf_arch(driver, repo, path=None, limit=600000, hub="huggingface", kind="models"):
    """The architecture string llama.cpp reports for a repo's GGUF — `general.architecture`, plus its hyperparameters.

    Returns {'path', 'architecture', 'hyper': {suffix: value}} where hyper is every '<arch>.*' key with the
    prefix stripped. This is the field every viewer (llama.cpp, Ollama, LM Studio, the hub's own GGUF widget)
    labels a model by, so a model whose config.json says "llama" shows up as llama here too.
    """
    head = gguf_header(driver, repo, path, limit, hub=hub, kind=kind)
    arch = head["kv"].get("general.architecture", "")
    prefix = arch + "."
    hyper = {k[len(prefix):]: v for k, v in head["kv"].items() if k.startswith(prefix)}
    return {"path": head["path"], "architecture": arch, "hyper": hyper}
