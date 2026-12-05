"""The agent-session headers: session, run, and the session and agent that started it.

The engine records ``X-Beakr-Session``, ``X-Beakr-Run``,
``X-Beakr-Parent-Session`` and ``X-Beakr-Parent-Agent`` on every write a request
files, and drops a session, run or parent session that is not 1 to 128
characters of ``[A-Za-z0-9._:-]`` without a word. The SDK cleans each value the
way the CLI does before sending it (the CLI hands the SDK whatever ``BEAKR_RUN``
holds, so refusing would stop every CLI command).
"""

from __future__ import annotations

import pytest
import respx

from beakr_sdk import AsyncBeakr, Beakr

from .conftest import BASE

ATTRIBUTION_HEADERS = (
    "x-beakr-session",
    "x-beakr-run",
    "x-beakr-parent-session",
    "x-beakr-parent-agent",
)


def _sent(**options) -> dict[str, str]:
    """The attribution headers one request from a client made with ``options`` sends."""
    with respx.mock:
        route = respx.get(f"{BASE}/v1/me").respond(json={"user": {}})
        with Beakr(api_key="bk_live_k", base_url=BASE, **options) as beakr:
            beakr.me.get()
        headers = route.calls.last.request.headers
        return {name: headers[name] for name in ATTRIBUTION_HEADERS if name in headers}


def test_each_option_is_sent_as_its_header() -> None:
    assert _sent(
        session="codex-root-1",
        run="thread-7",
        parent_session="cc-123",
        parent_agent="claude-code",
    ) == {
        "x-beakr-session": "codex-root-1",
        "x-beakr-run": "thread-7",
        "x-beakr-parent-session": "cc-123",
        "x-beakr-parent-agent": "claude-code",
    }


def test_no_attribution_header_is_sent_when_none_is_given() -> None:
    assert _sent() == {}


async def test_the_async_client_sends_the_same_headers() -> None:
    with respx.mock:
        route = respx.get(f"{BASE}/v1/me").respond(json={"user": {}})
        async with AsyncBeakr(
            api_key="bk_live_k",
            base_url=BASE,
            session="s1",
            run="r1",
            parent_session="p1",
            parent_agent="claude-code",
        ) as beakr:
            await beakr.me.get()
        headers = route.calls.last.request.headers
    assert headers["x-beakr-session"] == "s1"
    assert headers["x-beakr-run"] == "r1"
    assert headers["x-beakr-parent-session"] == "p1"
    assert headers["x-beakr-parent-agent"] == "claude-code"


def test_the_run_defaults_to_beakr_run_and_empty_sends_none(monkeypatch) -> None:
    monkeypatch.setenv("BEAKR_RUN", "nightly-3")
    assert _sent() == {"x-beakr-run": "nightly-3"}
    assert _sent(run="mine") == {"x-beakr-run": "mine"}
    assert _sent(run="") == {}


def test_the_parent_has_no_environment_default(monkeypatch) -> None:
    monkeypatch.setenv("BEAKR_PARENT_SESSION", "p1")
    monkeypatch.setenv("BEAKR_PARENT_AGENT", "claude-code")
    assert _sent() == {}


@pytest.mark.parametrize(
    ("given", "sent"),
    [
        ("codex thread/7", "codex-thread-7"),
        ("  padded  ", "padded"),
        ("019a\u00e9\u00e9b", "019a-b"),
        ("x" * 200, "x" * 128),
    ],
)
def test_values_are_cleaned_to_what_the_engine_accepts(given: str, sent: str) -> None:
    assert _sent(session=given, run=given) == {"x-beakr-session": sent, "x-beakr-run": sent}
    assert _sent(parent_session=given)["x-beakr-parent-session"] == sent


def test_a_value_with_nothing_usable_is_not_sent() -> None:
    assert _sent(session="///", run=" ", parent_session="??", parent_agent="claude-code") == {}


def test_environment_values_are_cleaned_too(monkeypatch) -> None:
    monkeypatch.setenv("BEAKR_SESSION", "my session")
    monkeypatch.setenv("BEAKR_RUN", "batch/2026-12-05")
    assert _sent() == {"x-beakr-session": "my-session", "x-beakr-run": "batch-2026-12-05"}


def test_the_parent_agent_is_cleaned_like_the_cli_agent_label() -> None:
    sent = _sent(parent_session="p1", parent_agent="claude-code/2.1.337\n(x)")
    assert sent["x-beakr-parent-agent"] == "claude-code/2.1.337-x"


def test_the_parent_is_not_sent_when_it_is_the_session() -> None:
    # The engine keeps the parent only when it differs from the session.
    assert _sent(session="same", parent_session="same", parent_agent="claude-code") == {
        "x-beakr-session": "same"
    }


def test_the_parent_agent_is_not_sent_without_a_parent_session() -> None:
    # The engine keeps the parent agent only beside a parent session.
    assert _sent(session="s1", parent_agent="claude-code") == {"x-beakr-session": "s1"}


def test_environment_values_never_replace_default_headers(monkeypatch) -> None:
    # The CLI sends the session it detected as a default header; BEAKR_SESSION
    # (or BEAKR_RUN) read by the SDK must not overwrite it.
    monkeypatch.setenv("BEAKR_SESSION", "from-env")
    monkeypatch.setenv("BEAKR_RUN", "env-run")
    sent = _sent(default_headers={"x-beakr-session": "from-cli", "X-Beakr-Run": "cli-run"})
    assert sent == {"x-beakr-session": "from-cli", "x-beakr-run": "cli-run"}


@respx.mock
def test_an_explicit_option_replaces_a_default_header_and_is_sent_once() -> None:
    route = respx.get(f"{BASE}/v1/me").respond(json={"user": {}})
    with Beakr(
        api_key="bk_live_k",
        base_url=BASE,
        session="explicit",
        default_headers={"x-beakr-session": "default"},
    ) as beakr:
        beakr.me.get()
    assert route.calls.last.request.headers.get_list("x-beakr-session") == ["explicit"]


def test_the_parent_is_compared_with_a_session_from_default_headers() -> None:
    sent = _sent(default_headers={"X-Beakr-Session": "cc-1"}, parent_session="cc-1")
    assert sent == {"x-beakr-session": "cc-1"}
