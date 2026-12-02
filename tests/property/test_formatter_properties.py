"""Property-based tests for formatter idempotency and span safety."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from pravopys import format_text


@given(st.text(alphabet="АБВГҐДЕЄЖЗИІЇЙКЛМНОПРСТУФХЦЧШЩЬЮЯабвгґдеєжзиіїйклмнопрстуфхцчшщьюя .,-\"'\n", max_size=120))
@settings(max_examples=40, deadline=None)
def test_formatter_is_idempotent(sample: str) -> None:
    once = format_text(sample)
    twice = format_text(once)
    assert once == twice
