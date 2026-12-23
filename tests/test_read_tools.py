import json
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError
from mistapi.__api_response import APIResponse
from requests import Response

from mistmcp.server import mcp
from mistmcp.tools import (
    get_insight_metrics,
    get_next_page,
    get_site_rrm_info,
    search_device_config_history,
)

SITE_ID = "11111111-1111-1111-1111-111111111111"


def test_generator_rejects_default_for_mode_specific_parameter(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "mcp_generator"))
    from mcp_generator.generate_from_openapi import (
        _gen_tools_additional_required_parameters,
    )

    with pytest.raises(ValueError, match="Parameter 'limit' uses only_if"):
        _gen_tools_additional_required_parameters(
            [
                {
                    "name": "limit",
                    "schema": {"default": 20},
                    "only_if": {"mode": ["events"]},
                }
            ]
        )


def api_response(url, data, headers=None):
    response = Response()
    response.status_code = 200
    response._content = json.dumps(data).encode()
    if headers:
        response.headers.update(headers)
    return APIResponse(response, url)


@pytest.mark.asyncio
async def test_rrm_channel_scores_accept_dedicated_band_without_pagination(monkeypatch):
    session = Mock()
    session.mist_get.return_value = api_response("", {"scores": [1]})
    monkeypatch.setattr(
        get_site_rrm_info, "get_apisession", AsyncMock(return_value=(session, "json"))
    )

    async with Client(mcp) as client:
        await client.call_tool(
            "mist_get_site_rrm_info",
            {
                "site_id": SITE_ID,
                "rrm_info_type": "channel_scores",
                "band": "5-dedicated",
            },
        )

    session.mist_get.assert_called_once_with(
        uri=f"/api/v1/sites/{SITE_ID}/rrm/channel_scores/band/5-dedicated", query={}
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("path", "data", "headers", "expected"),
    [
        (
            f"/api/v1/orgs/{SITE_ID}/sites?page=2&limit=1",
            [{"name": "Branch", "id": "site-2", "extra": True}],
            {"X-Page-Total": "3", "X-Page-Page": "2", "X-Page-Limit": "1"},
            {"name": "Branch", "id": "site-2"},
        ),
        (
            f"/api/v1/orgs/{SITE_ID}/inventory/search?search_after=1",
            {
                "results": [{"mac": "001122334455", "vc_mac": "aabbccddeeff"}],
                "total": 3,
            },
            {},
            {
                "mac": "001122334455",
                "vc_mac": "aabbccddeeff",
                "device_id": "00000000-0000-0000-1000-aabbccddeeff",
            },
        ),
    ],
)
async def test_next_page_preserves_originating_tool_shape(
    monkeypatch, path, data, headers, expected
):
    session = Mock()
    session.mist_get.return_value = api_response(path, data, headers)
    monkeypatch.setattr(
        get_next_page, "get_apisession", AsyncMock(return_value=(session, "string"))
    )

    result = json.loads(await get_next_page.get_next_page(path))
    assert result["results"] == [expected]
    assert result["total"] == 3


@pytest.mark.asyncio
@pytest.mark.parametrize("following_page", [False, True])
@pytest.mark.parametrize("matches", [False, True])
async def test_config_history_verifies_returned_records(
    monkeypatch, following_page, matches
):
    path = f"/api/v1/sites/{SITE_ID}/devices/config_history/search?type=ap&mac=AA%3ABB%3ACC%3ADD%3AEE%3AFF"
    records = [{"ap": "aabbccddeeff"}]
    if not matches:
        records.append({"ap": "001122334455"})
    session = Mock()
    session.mist_get.return_value = api_response(path, {"results": records})
    session_factory = AsyncMock(return_value=(session, "string"))
    monkeypatch.setattr(search_device_config_history, "get_apisession", session_factory)
    monkeypatch.setattr(get_next_page, "get_apisession", session_factory)

    if following_page:
        tool, arguments = "mist_get_next_page", {"url": path}
    else:
        tool = "mist_search_device_config_history"
        arguments = {
            "site_id": SITE_ID,
            "query_type": "history",
            "device_type": "ap",
            "device_mac": "AA:BB:CC:DD:EE:FF",
        }

    async with Client(mcp) as client:
        if matches:
            response = await client.call_tool(tool, arguments)
            assert json.loads(response.content[0].text)["results"] == records
        else:
            with pytest.raises(ToolError, match="does not match the requested MAC"):
                await client.call_tool(tool, arguments)


@pytest.mark.asyncio
async def test_site_insights_use_site_stats_route(monkeypatch):
    session = Mock()
    session.mist_get.return_value = api_response("", {"num_clients": [2]})
    monkeypatch.setattr(
        get_insight_metrics, "get_apisession", AsyncMock(return_value=(session, "json"))
    )

    async with Client(mcp) as client:
        await client.call_tool(
            "mist_get_insight_metrics",
            {
                "site_id": SITE_ID,
                "object_type": "site",
                "metric": "num_clients",
                "duration": "1h",
            },
        )

    session.mist_get.assert_called_once_with(
        uri=f"/api/v1/sites/{SITE_ID}/insights/site/{SITE_ID}/stats",
        query={"metrics": "num_clients", "duration": "1h", "limit": "20"},
    )
