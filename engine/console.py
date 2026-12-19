"""Console output of the engine's commands.

On Windows the console often encodes as cp1252, so printing an emoji or a character outside it from a title or a
description stops the command with UnicodeEncodeError (found on the first /procesar run, 2026-12-19). Every command
switches its output to UTF-8 before printing, so the run goes on (ENG-06).
"""

from __future__ import annotations

import sys


def utf8_console() -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8")
