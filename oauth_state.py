import secrets
import threading
import time

_STATE_TTL_SECONDS = 600
_pending_states: dict[str, float] = {}
_lock = threading.Lock()


def create_oauth_state() -> str:
    now = time.time()
    with _lock:
        expired_states = [
            state
            for state, created_at in _pending_states.items()
            if now - created_at > _STATE_TTL_SECONDS
        ]
        for state in expired_states:
            del _pending_states[state]
        state = secrets.token_urlsafe(24)
        _pending_states[state] = now
    return state


def consume_oauth_state(state: str | None) -> bool:
    if not state:
        return False
    with _lock:
        created_at = _pending_states.pop(state, None)
    return created_at is not None and time.time() - created_at <= _STATE_TTL_SECONDS
