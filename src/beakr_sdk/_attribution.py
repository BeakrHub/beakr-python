"""The agent-session headers a client sends: which session, which run, started by whom.

Attribution only, never authorization. The engine records them on every write
the request files (its provenance, ``api_origin``):

- ``X-Beakr-Session``: the agent's own conversation id (a Claude Code session,
  a Codex thread).
- ``X-Beakr-Run``: a run label inside a session, so one run's writes can be
  told apart and undone together.
- ``X-Beakr-Parent-Session`` and ``X-Beakr-Parent-Agent``: the session and
  agent that started this one (Claude Code running Codex). The engine keeps the
  parent agent only beside a parent session, and the parent only when it differs
  from the session.

The engine accepts a session, run or parent session only when it is 1 to 128
characters of ``[A-Za-z0-9._:-]`` and silently drops any other value. Every
value is cleaned the way the CLI cleans one before it is sent: each run of other
characters becomes ``-``, and it is cut to the limit; a value with nothing left
is not sent. Cleaning, not refusing, because the CLI hands the SDK whatever
``BEAKR_RUN`` holds, and a client that raised on it would stop every command.

An engine that does not know a header ignores it.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping

#: The engine's grammar for a session id, run label or parent session id
#: (``_RUN_LABEL`` in the engine's request authentication): 1 to 128 of these.
MAX_LABEL_CHARS = 128
_NOT_LABEL = re.compile(r"[^A-Za-z0-9._:-]+")

#: An agent label, as the CLI sends one (``claude-code/2.1.283``); the engine
#: keeps the first 200 characters.
MAX_AGENT_CHARS = 200
_NOT_AGENT = re.compile(r"[^A-Za-z0-9._:@+/ -]+")

#: Environment variables the CLI and the SDKs read for the session and the run.
SESSION_ENV = "BEAKR_SESSION"
RUN_ENV = "BEAKR_RUN"

SESSION_HEADER = "X-Beakr-Session"
RUN_HEADER = "X-Beakr-Run"
PARENT_SESSION_HEADER = "X-Beakr-Parent-Session"
PARENT_AGENT_HEADER = "X-Beakr-Parent-Agent"


def clean_label(value: str | None) -> str | None:
    """A session id or run label the engine accepts, or None when nothing is left.

    ``"codex thread/7"`` becomes ``"codex-thread-7"``; past 128 characters it is cut.
    """
    cleaned = _NOT_LABEL.sub("-", value or "").strip("-")[:MAX_LABEL_CHARS].strip("-")
    return cleaned or None


def clean_agent(value: str | None) -> str | None:
    """An agent label the way the CLI sends one, or None when nothing is left."""
    cleaned = _NOT_AGENT.sub("-", value or "").strip(" -")[:MAX_AGENT_CHARS].strip(" -")
    return cleaned or None


def label_option(value: str | None, *, environment: str) -> tuple[str | None, bool]:
    """The label to send and whether it came from the environment.

    ``None`` means the environment's (``environment``); ``""`` sends none even
    when it is set. Either way it is cleaned (:func:`clean_label`).
    """
    if value is None:
        cleaned = clean_label(os.environ.get(environment))
        return cleaned, cleaned is not None
    return clean_label(value), False


def header_value(headers: Mapping[str, str], name: str) -> str | None:
    """The value ``headers`` gives ``name``, in any letter case."""
    lowered = name.lower()
    return next((value for key, value in headers.items() if key.lower() == lowered), None)


def set_header(headers: dict[str, str], name: str, value: str) -> None:
    """Set ``name`` to ``value``, replacing it in any letter case so it is sent once."""
    lowered = name.lower()
    for key in [key for key in headers if key.lower() == lowered]:
        del headers[key]
    headers[name] = value
