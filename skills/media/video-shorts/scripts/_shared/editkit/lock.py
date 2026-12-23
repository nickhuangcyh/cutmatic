"""Picture / caption locks on timeline.json — the data contract that enforces gate order.

  picture lock  : set by the director after review gate 2 (rough cut approved).
                  Required by: video-captions.
  captions lock : set by the director after review gate 3 (caption text approved).
                  Required by: audio-master (music + ducking), video-motion-graphics.

Unlocking the picture also unlocks captions, because caption timing depends on it.
"""

from __future__ import annotations

from datetime import UTC, datetime

KINDS = ("picture", "captions")
_REQUIRES = {"captions": "picture"}


class LockError(RuntimeError):
    pass


def _lock(timeline: dict) -> dict:
    return timeline.setdefault("lock", {"picture": False, "captions": False})


def is_locked(timeline: dict, kind: str) -> bool:
    return bool(timeline.get("lock", {}).get(kind))


def require(timeline: dict, kind: str, *, skill: str = "this skill") -> None:
    if kind not in KINDS:
        raise ValueError(kind)
    if not is_locked(timeline, kind):
        gate = {"picture": "review gate 2 (rough cut)", "captions": "review gate 3 (caption text)"}[kind]
        raise LockError(
            f"{skill} needs timeline.lock.{kind} = true, which is set only after {gate} is approved. "
            f"Finish that review first (vlog-director handles it), then run {skill} again."
        )


def set_lock(timeline: dict, kind: str, value: bool) -> dict:
    if kind not in KINDS:
        raise ValueError(kind)
    lk = _lock(timeline)
    if value:
        dep = _REQUIRES.get(kind)
        if dep and not lk.get(dep):
            raise LockError(f"cannot lock {kind} before {dep}")
        lk[kind] = True
        lk[f"{kind}_locked_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    else:
        lk[kind] = False
        lk[f"{kind}_locked_at"] = None
        for k, dep in _REQUIRES.items():
            if dep == kind:
                lk[k] = False
                lk[f"{k}_locked_at"] = None
    return timeline
