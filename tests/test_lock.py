import pytest
from editkit import lock


def test_require_raises_with_gate_hint():
    t = {"lock": {"picture": False, "captions": False}}
    with pytest.raises(lock.LockError, match="review gate 2"):
        lock.require(t, "picture", skill="video-captions")


def test_cannot_lock_captions_before_picture():
    t = {"lock": {"picture": False, "captions": False}}
    with pytest.raises(lock.LockError):
        lock.set_lock(t, "captions", True)


def test_unlocking_picture_unlocks_captions():
    t = {}
    lock.set_lock(t, "picture", True)
    lock.set_lock(t, "captions", True)
    assert lock.is_locked(t, "captions")
    lock.set_lock(t, "picture", False)
    assert not lock.is_locked(t, "picture") and not lock.is_locked(t, "captions")
    assert t["lock"]["picture_locked_at"] is None
