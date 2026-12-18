"""Write text output to a file, and pad printed table cells to a display width counting CJK as two."""

import os
import tempfile
import unicodedata


def width(text):
    """Display columns taken by text, not characters; a terminal counts columns, and CJK is two."""
    return sum(2 if unicodedata.east_asian_width(c) in 'WF' else 1 for c in str(text))


def pad(text, columns, align='<'):
    """text widened to `columns` display columns with trailing or leading spaces, never truncation.

    Without it every Chinese folder title in a printed table drifts one column right per character.
    """
    fill = ' ' * max(0, columns - width(text))
    return (str(text) + fill) if align == '<' else (fill + str(text))


def save_text(text, out_path=None, name="output.txt", note=""):
    """Write text to out_path (or <tempdir>/name), print "SAVED: path (N chars[, note])", and return the path.

    One print shape for every snippet that leaves text behind; a later block finds the file again from that
    line. `note` adds what else belongs on the line (a content type, a page count); the size is always the
    file's own.
    """
    path = out_path or os.path.join(tempfile.gettempdir(), name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("SAVED: %s (%d chars%s)" % (path, len(text), ", " + note if note else ""))
    return path
