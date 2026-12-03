# -*- coding: utf-8 -*-
"""Artifact-root resolution for every example/template -- stdlib only, no Aspen.

Runtime artifacts (exported `.bkp`, `.json`, reports, stream dumps) must NEVER be
written inside the installed skill directory.  The skill folder is a payload, not
a workspace: a template that dumps its output next to itself leaves tens of
megabytes of Aspen scratch (`_xxxxxx.*`, `*.his`, `*.inm`, `*.sum`, `*.bk$`) there,
which then travels with every copy of the skill, bloats archives and makes the
"nothing generated is committed" rule impossible to enforce.

`outputs_root()` therefore resolves the artifact root OUTSIDE the skill:

    1. ``$ASPEN_AUTOMATION_OUTDIR``                     -- explicit override, any path
    2. Windows : ``%LOCALAPPDATA%\\aspen-plus-automation\\outputs``
       POSIX   : ``$XDG_CACHE_HOME/aspen-plus-automation/outputs`` (else ``~/.cache``)
    3. ``<system tempdir>/aspen-plus-automation/outputs`` -- last resort

Every template derives its own sub-directory from it and creates it on demand::

    import os
    from _paths import outputs_root
    OUT_DIR = os.path.join(outputs_root(), "case8_dtwu_radfrac")
    os.makedirs(OUT_DIR, exist_ok=True)

`outputs_root()` is pure: it only computes a path (no directory is created as an
import side effect) so that simply importing a template never touches the disk.
Nothing written under the root is ever committed, and deleting the whole tree is
always safe -- every template rebuilds whatever it needs on its next run.

Every template imports this module *first* among the local ones, so it is also the
right place for one housekeeping rule: **no `__pycache__/*.pyc` inside the skill.**
A `.pyc` is a build artifact (and an unsupported file type for skill packaging /
upload), so importing `_paths` switches bytecode writing off for the rest of the
process. Templates that do *not* import `_paths` (e.g. `test_material_balance.py`)
set the same flag themselves, before their first local import.
"""
import os
import sys
import tempfile

# Housekeeping: never leave `examples/__pycache__/*.pyc` behind. Set here (the
# first local module every template imports) so it also covers `common_aspen`,
# `solids_constants`, `material_balance` and every sibling imported afterwards.
sys.dont_write_bytecode = True

__all__ = ["outputs_root", "OUTPUT_DIR", "APP_DIR"]

APP_DIR = "aspen-plus-automation"
_ENV_VAR = "ASPEN_AUTOMATION_OUTDIR"


def outputs_root():
    """Absolute path of the artifact root shared by all examples/templates.

    Never inside the skill directory; honours ``$ASPEN_AUTOMATION_OUTDIR`` first.
    The directory itself is not created here -- callers ``os.makedirs(...)`` it.
    """
    env = os.environ.get(_ENV_VAR)
    if env and env.strip():
        return os.path.abspath(os.path.expanduser(env.strip()))
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(
            os.path.expanduser("~"), "AppData", "Local")
    else:
        base = os.environ.get("XDG_CACHE_HOME") or os.path.join(
            os.path.expanduser("~"), ".cache")
    if not base:
        base = tempfile.gettempdir()
    return os.path.join(base, APP_DIR, "outputs")


#: Back-compat alias -- the shared artifact root (was ``common_aspen.OUTPUT_DIR``,
#: which used to be ``examples/outputs`` inside the skill).
OUTPUT_DIR = outputs_root()


if __name__ == "__main__":                       # tiny self-check, no Aspen needed
    root = outputs_root()
    here = os.path.dirname(os.path.abspath(__file__))
    inside = os.path.abspath(root).lower().startswith(os.path.abspath(here).lower())
    print("outputs_root() =", root)
    print("override env   :", _ENV_VAR)
    print("inside skill?  :", "YES -- WRONG" if inside else "no (correct)")
    raise SystemExit(1 if inside else 0)
