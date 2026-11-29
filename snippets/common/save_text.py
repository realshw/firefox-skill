"""Write a snippet's text output to a file and say where it went."""

import os
import tempfile


def save_text(text, out_path=None, name="output.txt", note=""):
    """Write text to out_path (or <tempdir>/name), print "SAVED: path (N chars[, note])", and return the path.

    One print shape for every snippet that leaves text behind, because that line is how a later block finds
    the file again: the path, and how much is in it. `note` says what else the caller wants on the line (a
    content type, a page count), never the size, which is why sizes stopped drifting between the sites.
    """
    path = out_path or os.path.join(tempfile.gettempdir(), name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("SAVED: %s (%d chars%s)" % (path, len(text), ", " + note if note else ""))
    return path
