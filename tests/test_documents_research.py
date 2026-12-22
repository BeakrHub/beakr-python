import json

import pytest
import respx
from httpx import Response

from beakr_sdk import AsyncBeakr, Beakr


@pytest.mark.parametrize("asynchronous", [True, False])
@pytest.mark.asyncio
async def test_documents_preserves_scope_and_read_bounds(asynchronous):
    with respx.mock:
        route = respx.post("https://api.test/v1/knowledge/documents").mock(
            return_value=Response(200, json={"content": "window", "sources": {}, "is_error": False})
        )
        if asynchronous:
            async with AsyncBeakr(api_key="test", base_url="https://api.test") as client:
                result = await client.knowledge.documents(
                    "read", project_id="project", document="memo", start_line=21, end_line=40
                )
        else:
            with Beakr(api_key="test", base_url="https://api.test") as client:
                result = client.knowledge.documents(
                    "read", project_id="project", document="memo", start_line=21, end_line=40
                )
    assert result["content"] == "window"
    assert json.loads(route.calls[0].request.content) == {
        "command": "read",
        "arguments": {"document": "memo", "start_line": 21, "end_line": 40},
        "project_id": "project",
    }


@pytest.mark.asyncio
async def test_research_preserves_server_metadata_in_both_clients():
    data = {
        "text": "finding",
        "citations": [],
        "checked": "one file",
        "not_checked": "others",
        "stopped_early": True,
        "cost_usd": None,
    }
    with respx.mock:
        respx.post("https://api.test/v1/knowledge/research").mock(
            return_value=Response(200, json=data)
        )
        with Beakr(api_key="test", base_url="https://api.test") as client:
            assert client.knowledge.research("question") == data
        async with AsyncBeakr(api_key="test", base_url="https://api.test") as client:
            assert await client.knowledge.research("question") == data


@pytest.mark.parametrize("timeout, expected", [(None, 170.0), (220.0, 220.0)])
def test_full_research_waits_for_server_and_preserves_longer_client_timeout(timeout, expected):
    with respx.mock:
        route = respx.post("https://api.test/v1/knowledge/research").mock(
            return_value=Response(200, json={"text": "ok"})
        )
        with Beakr(
            api_key="test",
            base_url="https://api.test",
            **({"timeout": timeout} if timeout is not None else {}),
        ) as client:
            client.knowledge.research("q", quick=False)
    assert route.calls[0].request.extensions["timeout"]["read"] == expected


@pytest.mark.asyncio
async def test_research_is_quick_by_default_and_waits_less_in_both_clients():
    # Decision (2026-11-08): research is quick unless the caller passes
    # quick=False, which runs the full researcher (connected services, 150s).
    with respx.mock:
        route = respx.post("https://api.test/v1/knowledge/research").mock(
            return_value=Response(200, json={"text": "ok", "engine": "quick"})
        )
        with Beakr(api_key="test", base_url="https://api.test", timeout=5.0) as client:
            assert client.knowledge.research("q")["engine"] == "quick"
        async with AsyncBeakr(api_key="test", base_url="https://api.test") as client:
            await client.knowledge.research("q", quick=True)
        with Beakr(api_key="test", base_url="https://api.test") as client:
            client.knowledge.research("q", quick=False)
    sent = [json.loads(call.request.content) for call in route.calls]
    assert sent == [{"query": "q", "quick": True}, {"query": "q", "quick": True}, {"query": "q"}]
    assert route.calls[0].request.extensions["timeout"]["read"] == 30.0
    assert route.calls[2].request.extensions["timeout"]["read"] == 170.0


@pytest.mark.asyncio
async def test_a_research_mode_sends_mode_and_have_without_quick_in_both_clients():
    # The engine refuses mode beside quick (422 mode_conflicts_with_quick), so a
    # mode call must not carry the quick default; it waits as long as full research.
    have = ["Acme Supplies", "contracts/acme-2024.pdf"]
    with respx.mock:
        route = respx.post("https://api.test/v1/knowledge/research").mock(
            return_value=Response(200, json={"text": "ok", "engine": "research_list"})
        )
        with Beakr(api_key="test", base_url="https://api.test") as client:
            client.knowledge.research("which suppliers?", mode="list", have=have)
        async with AsyncBeakr(api_key="test", base_url="https://api.test") as client:
            await client.knowledge.research("which suppliers?", mode="evidence")
    sent = [json.loads(call.request.content) for call in route.calls]
    assert sent == [
        {"query": "which suppliers?", "mode": "list", "have": have},
        {"query": "which suppliers?", "mode": "evidence"},
    ]
    assert route.calls[0].request.extensions["timeout"]["read"] == 170.0


@pytest.mark.asyncio
async def test_web_search_is_sent_without_quick_in_both_clients():
    # The engine refuses web_search beside quick (422 web_search_needs_full_research),
    # so the quick default must not travel with it; it waits as long as full research.
    with respx.mock:
        route = respx.post("https://api.test/v1/knowledge/research").mock(
            return_value=Response(200, json={"text": "ok"})
        )
        with Beakr(api_key="test", base_url="https://api.test") as client:
            client.knowledge.research("what does the label say?", web_search=True)
            client.knowledge.research("what does the label say?", web_search=False)
        async with AsyncBeakr(api_key="test", base_url="https://api.test") as client:
            await client.knowledge.research("what does the label say?", web_search=True)
    sent = [json.loads(call.request.content) for call in route.calls]
    web = {"query": "what does the label say?", "web_search": True}
    assert sent == [web, {"query": "what does the label say?", "quick": True}, web]
    assert route.calls[0].request.extensions["timeout"]["read"] == 170.0
