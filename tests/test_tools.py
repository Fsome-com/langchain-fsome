"""Every request is checked against the FSOME OpenAPI file, so a filter that does not exist fails here."""

import json
from pathlib import Path

import httpx
import pytest
from jsonschema import Draft202012Validator

from langchain_fsome import FSOMEEnrichPerson, FSOMESearchContacts, FSOMEToolkit
from langchain_fsome import client as client_module

SPEC = json.loads((Path(__file__).parent / "openapi.json").read_text("utf-8"))
CASES = {
    "fsome_search_contacts": {"job_titles": ["VP Sales"], "levels": ["vp"], "company_countries": ["Germany"], "min_employees": 51, "max_employees": 500, "has_mobile": True, "limit": 2},
    "fsome_search_companies": {"keywords": ["robotics"], "countries": ["France"], "last_funding_within": "past90"},
    "fsome_enrich_person": {"name": "Jane Doe", "domain": "example.com"},
    "fsome_enrich_company": {"domain": "example.com"},
    "fsome_get_company_contacts": {"company_id": 1001, "levels": ["c_level"]},
    "fsome_search_funding_rounds": {"investment_types": ["series_a"], "announced_within": "past30"},
    "fsome_search_leadership_changes": {"changes": ["joined"], "title": "chief revenue"},
    "fsome_search_news": {"title": "raises", "published_within": "past30"},
}


@pytest.fixture
def api(monkeypatch):
    seen, answers = [], []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        if answers:
            return answers.pop(0)
        path = req.url.path.replace("/1001/", "/{id}/")
        op = SPEC["paths"][path]["post"]
        schema = {**op["requestBody"]["content"]["application/json"]["schema"], "components": SPEC["components"]}
        errors = [e.message for e in Draft202012Validator(schema).iter_errors(json.loads(req.content))]
        assert not errors, errors
        return httpx.Response(200, json=op["responses"]["200"]["content"]["application/json"]["example"])

    transport = httpx.MockTransport(handler)
    for name in ("Client", "AsyncClient"):
        real = getattr(httpx, name)
        monkeypatch.setattr(client_module.httpx, name, lambda real=real, **k: real(transport=transport, **k))
    monkeypatch.setattr(client_module.time, "sleep", lambda s: None)
    return type("Api", (), {"seen": seen, "answers": answers})


@pytest.mark.parametrize("name", CASES)
def test_every_tool_sends_a_valid_request(api, name):
    tool = {t.name: t for t in FSOMEToolkit(api_key="k").get_tools()}[name]
    out = json.loads(tool.invoke(CASES[name]))
    assert out and "logo_url" not in json.dumps(out) and "null" not in json.dumps(out)
    assert api.seen[-1].headers["authorization"] == "Bearer k"
    assert api.seen[-1].headers["x-fsome-client"] == "langchain"


async def test_async(api):
    for t in FSOMEToolkit(api_key="k").get_tools():
        assert json.loads(await t.ainvoke(CASES[t.name]))


def test_body(api):
    FSOMESearchContacts(api_key="k").invoke({**CASES["fsome_search_contacts"], "cursor": "abc"})
    assert json.loads(api.seen[-1].content) == {
        "filters": {"job_titles": ["VP Sales"], "levels": ["vp"], "company_countries": ["Germany"], "has_mobile": True, "employees": {"min": 51, "max": 500}},
        "limit": 2, "cursor": "abc",
    }


def test_key_from_environment_and_missing_key(api, monkeypatch):
    monkeypatch.setenv("FSOME_API_KEY", "from-env")
    FSOMEEnrichPerson().invoke({"email": "jane@example.com"})
    assert api.seen[-1].headers["authorization"] == "Bearer from-env"
    monkeypatch.delenv("FSOME_API_KEY")
    with pytest.raises(ValueError, match="FSOME_API_KEY"):
        FSOMEEnrichPerson()


def test_the_key_is_never_shown(api):
    assert "secret-key" not in repr(FSOMEEnrichPerson(api_key="secret-key"))


def test_errors_reach_the_agent_as_text(api):
    tool = FSOMESearchContacts(api_key="k")
    api.answers.append(httpx.Response(400, json={"detail": "levels: use one of board, c_level", "error": "invalid_filters"}))
    assert "levels" in tool.invoke({})
    api.answers.append(httpx.Response(401, json={"detail": "x"}))
    assert "refused the API key" in tool.invoke({})
    api.answers.append(httpx.Response(502, text="<html>"))
    assert "502" in tool.invoke({})


def test_429_is_tried_again_then_reported(api):
    tool = FSOMESearchContacts(api_key="k")
    api.answers.append(httpx.Response(429, headers={"retry-after": "1"}, json={}))
    assert json.loads(tool.invoke({}))["count"] == 1
    api.answers.extend(httpx.Response(429, headers={"retry-after": "1"}, json={"detail": "Too many requests."}) for _ in range(3))
    assert "Try again in 1 seconds" in tool.invoke({})
    api.answers.append(httpx.Response(429, headers={"retry-after": "9999"}, json={"detail": "Monthly limit."}))
    before = len(api.seen)
    assert "Monthly limit" in tool.invoke({}) and len(api.seen) == before + 1


def test_wrong_input_is_refused_before_it_is_sent(api):
    for bad in ({"name": "Jane"}, {}):
        with pytest.raises(Exception):
            FSOMEEnrichPerson(api_key="k").invoke(bad)
    with pytest.raises(Exception):
        FSOMESearchContacts(api_key="k").invoke({"levels": ["boss"]})
    assert not api.seen
