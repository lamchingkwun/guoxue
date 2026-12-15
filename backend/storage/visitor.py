"""Per-request visitor namespace shared by REST, streaming tasks and SQLite helpers."""

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterator


_client_id = ContextVar("client_id", default="default")


def current_client_id() -> str:
    return _client_id.get()


@contextmanager
def visitor_scope(client_id: str) -> Iterator[None]:
    token = _client_id.set(client_id)
    try:
        yield
    finally:
        _client_id.reset(token)
