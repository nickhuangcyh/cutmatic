"""editkit — shared helpers for the vlog editing skills.

This package is the single source of truth in `shared/py/editkit/` and is copied
into every skill's `scripts/_shared/editkit/` by `tools/sync_shared.py`.
Do not edit the copies inside skills; edit here and re-run the sync.

Skills never call each other. They exchange JSON files inside the footage
folder's `.edit/` workspace; editkit only knows how to find, read, validate and
write those files, plus a few pure helpers (time mapping, locks, ffmpeg lookup).
"""

__version__ = "0.1.0"
