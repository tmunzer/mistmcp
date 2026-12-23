from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import pytest
from mistapi.__api_response import APIResponse

import mistmcp.tools.upgrades as upgrades


@pytest.mark.asyncio
@pytest.mark.parametrize("scope", ["org", "site"])
async def test_available_device_versions_filter_models_in_api_response(
    monkeypatch, scope
) -> None:
    entries = [
        {"model": "AP45", "version": "1.0"},
        {"model": "AP34", "version": "2.0"},
        {"model": "AP45E", "version": "3.0"},
    ]
    sdk = (
        upgrades.mistapi.api.v1.orgs
        if scope == "org"
        else upgrades.mistapi.api.v1.sites
    )
    response = APIResponse(None, "")
    response.status_code = 200
    response.data = entries
    monkeypatch.setattr(
        sdk.devices,
        f"list{scope.title()}AvailableDeviceVersions",
        Mock(return_value=response),
    )
    monkeypatch.setattr(
        upgrades, "get_apisession", AsyncMock(return_value=(object(), "json"))
    )
    scope_id = UUID("11111111-1111-1111-1111-111111111111")

    result = await upgrades.upgrades(
        action_type=upgrades.UpgradeActionType(
            f"list_{scope}_available_device_versions"
        ),
        org_id=scope_id if scope == "org" else None,
        site_id=scope_id if scope == "site" else None,
        upgrade_id=None,
        payload=None,
        firmware_type=None,
        model="ap45, AP34",
        channel=None,
        mac=None,
        status=None,
        ctx=Mock(),
    )

    assert result == entries[:2]


@pytest.mark.asyncio
async def test_org_device_upgrade_confirmation_includes_inventory_and_schedule(
    monkeypatch,
) -> None:
    site_response = SimpleNamespace(data={"results": [{"id": "site-1", "name": "HQ"}]})
    search_response = SimpleNamespace(data={"total": 3})
    search_calls: list[dict[str, object]] = []
    session = object()

    search_sites = Mock(return_value=site_response)
    monkeypatch.setattr(
        upgrades.mistapi.api.v1.orgs.sites,
        "searchOrgSites",
        search_sites,
    )

    def search_devices(*args, **kwargs):
        search_calls.append(kwargs)
        return search_response

    monkeypatch.setattr(
        upgrades.mistapi.api.v1.orgs.devices,
        "searchOrgDevices",
        search_devices,
    )
    monkeypatch.setattr(upgrades, "process_response", AsyncMock())

    message = await upgrades._build_org_device_upgrade_confirmation_message(
        session,
        "org-1",
        {
            "device_type": "ap",
            "site_ids": ["site-1"],
            "models": ["AP43"],
            "versions": [{"firmware_type": "ap", "version": "0.14.23451"}],
            "download_strategy": "serial",
            "start_time": 1735689600,
        },
    )

    assert message.startswith(
        'The agent wants to upgrade 3 APs on site "HQ" '
        "(models: AP43) to AP firmware version 0.14.23451."
    )
    assert "download strategy: serial" in message
    assert "start time: 2025-01-01T00:00:00+00:00" in message
    assert "current inventory count" in message
    search_sites.assert_called_once_with(
        session,
        org_id="org-1",
        id="site-1",
        limit=1,
    )
    assert search_calls == [
        {
            "org_id": "org-1",
            "site_id": "site-1",
            "type": "ap",
            "model": "AP43",
            "limit": 1,
        }
    ]


@pytest.mark.asyncio
async def test_org_device_upgrade_rule_preview_does_not_claim_a_device_count(
    monkeypatch,
) -> None:
    site_response = SimpleNamespace(data={"results": [{"id": "site-1", "name": "HQ"}]})
    search_devices = AsyncMock()
    monkeypatch.setattr(
        upgrades.mistapi.api.v1.orgs.sites,
        "searchOrgSites",
        lambda *args, **kwargs: site_response,
    )
    monkeypatch.setattr(
        upgrades.mistapi.api.v1.orgs.devices,
        "searchOrgDevices",
        search_devices,
    )
    monkeypatch.setattr(upgrades, "process_response", AsyncMock())

    message = await upgrades._build_org_device_upgrade_confirmation_message(
        object(),
        "org-1",
        {
            "device_type": "ap",
            "site_ids": ["site-1"],
            "rules": [{"match_model": "AP43"}, {"match_name[0:3]": "HQ-"}],
            "versions": [{"firmware_type": "ap", "version": "0.14.23451"}],
        },
    )

    assert 'APs on site "HQ"' in message
    assert '"match_model"="AP43"' in message
    assert '"match_name[0:3]"="HQ-"' in message
    assert "device count unavailable in the preflight" in message
    search_devices.assert_not_called()


@pytest.mark.asyncio
async def test_all_sites_preview_uses_aggregate_count_without_listing_sites(
    monkeypatch,
) -> None:
    session = object()
    count_response = SimpleNamespace(
        data={
            "results": [
                {"wifi_enabled": True, "count": 4},
                {"wifi_enabled": False, "count": 2},
            ]
        }
    )
    count_sites = Mock(return_value=count_response)
    list_sites = Mock(side_effect=AssertionError("must not list every site"))
    monkeypatch.setattr(
        upgrades.mistapi.api.v1.orgs.sites,
        "countOrgSites",
        count_sites,
    )
    monkeypatch.setattr(
        upgrades.mistapi.api.v1.orgs.sites,
        "listOrgSites",
        list_sites,
    )
    monkeypatch.setattr(upgrades, "process_response", AsyncMock())

    message = await upgrades._build_org_device_upgrade_confirmation_message(
        session,
        "org-1",
        {
            "device_type": "ap",
            "all_sites": True,
            "site_ids": ["ignored-site"],
            "versions": [{"firmware_type": "ap", "version": "0.14.23451"}],
        },
    )

    assert "APs on all 6 sites in organization org-1" in message
    assert "device count unavailable in the preflight" in message
    count_sites.assert_called_once_with(
        session,
        org_id="org-1",
        distinct="wifi_enabled",
        limit=10,
    )
    list_sites.assert_not_called()


@pytest.mark.asyncio
async def test_multi_site_preview_resolves_names_with_one_search_call(
    monkeypatch,
) -> None:
    session = object()
    site_ids = [f"site-{index}" for index in range(12)]
    search_sites = Mock(
        return_value=SimpleNamespace(
            data={
                "results": [
                    {"id": "site-0", "name": "HQ"},
                    {"id": "site-1", "name": "Branch"},
                ]
            }
        )
    )
    get_site = Mock(side_effect=AssertionError("must not fetch sites one by one"))
    monkeypatch.setattr(
        upgrades.mistapi.api.v1.orgs.sites, "searchOrgSites", search_sites
    )
    monkeypatch.setattr(upgrades.mistapi.api.v1.sites.sites, "getSiteInfo", get_site)
    monkeypatch.setattr(upgrades, "process_response", AsyncMock())

    message = await upgrades._build_org_device_upgrade_confirmation_message(
        session,
        "org-1",
        {
            "device_type": "ap",
            "site_ids": site_ids,
            "versions": [{"firmware_type": "ap", "version": "0.14.23451"}],
        },
    )

    assert 'APs on 12 selected sites: "HQ", "Branch", ID site-2, ID site-3' in message
    assert "ID site-9 and 2 more" in message
    search_sites.assert_called_once_with(
        session,
        org_id="org-1",
        id=",".join(site_ids[:10]),
        limit=10,
    )


def test_named_device_upgrade_confirmation_includes_count_version_and_schedule() -> (
    None
):
    message = upgrades._build_named_device_upgrade_confirmation_message(
        "Mist Edge",
        "organization org-1",
        {
            "mxedge_ids": ["edge-1", "edge-2"],
            "versions": {"mxagent": "0.8.10", "tunterm": "0.8.10"},
            "strategy": "canary",
            "start_datetime": "2026-12-24T01:00:00Z",
        },
        "mxedge_ids",
    )

    assert message == (
        "The agent wants to upgrade 2 Mist Edges on organization org-1 to "
        "component versions mxagent 0.8.10, tunterm 0.8.10. Requested settings: "
        "strategy: canary; start datetime: 2026-12-24T01:00:00Z."
    )


def test_upgrade_schedule_marks_naive_datetimes_as_site_local() -> None:
    assert (
        upgrades._format_upgrade_schedule({"start_datetime": "2026-12-24 01:00:00"})
        == " Requested settings: start datetime: 2026-12-24 01:00:00 (site local time)."
    )


@pytest.mark.asyncio
async def test_confirmation_message_ends_with_an_explicit_approval_question(
    monkeypatch,
) -> None:
    elicitation = AsyncMock(return_value=SimpleNamespace(action="accept"))
    monkeypatch.setattr(upgrades, "config_elicitation_handler", elicitation)

    await upgrades._confirm_upgrade_write_action(
        None,
        "The agent wants to upgrade 3 APs.",
    )

    assert elicitation.await_args.kwargs["message"] == (
        "The agent wants to upgrade 3 APs.\n\nDo you approve this request?"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("decision", "expected_write_calls"),
    [("accept", 1), ("decline", 0)],
)
async def test_org_device_upgrade_confirms_inventory_preview_before_writing(
    monkeypatch, decision: str, expected_write_calls: int
) -> None:
    session = object()
    site_response = SimpleNamespace(data={"results": [{"id": "site-1", "name": "HQ"}]})
    search_response = SimpleNamespace(data={"total": 3})
    upgrade_response = SimpleNamespace(status_code=200, data={"ok": True})
    payload = {
        "device_type": "ap",
        "site_ids": ["site-1"],
        "versions": [{"firmware_type": "ap", "version": "0.14.23451"}],
    }
    elicitation = AsyncMock(return_value=SimpleNamespace(action=decision))
    write_upgrade = Mock(return_value=upgrade_response)

    monkeypatch.setattr(
        upgrades,
        "get_apisession",
        AsyncMock(return_value=(session, "json")),
    )
    monkeypatch.setattr(
        upgrades.mistapi.api.v1.orgs.sites,
        "searchOrgSites",
        lambda *args, **kwargs: site_response,
    )
    monkeypatch.setattr(
        upgrades.mistapi.api.v1.orgs.devices,
        "searchOrgDevices",
        lambda *args, **kwargs: search_response,
    )
    monkeypatch.setattr(
        upgrades.mistapi.api.v1.orgs.devices,
        "upgradeOrgDevices",
        write_upgrade,
    )
    monkeypatch.setattr(upgrades, "config_elicitation_handler", elicitation)
    monkeypatch.setattr(upgrades, "process_response", AsyncMock())
    monkeypatch.setattr(
        upgrades, "format_response", lambda response, fmt: response.data
    )

    result = await upgrades.upgrades(
        action_type=upgrades.UpgradeActionType.UPGRADE_ORG_DEVICES,
        org_id=UUID("11111111-1111-1111-1111-111111111111"),
        site_id=None,
        upgrade_id=None,
        payload=payload,
        firmware_type=None,
        model=None,
        channel=None,
        mac=None,
        status=None,
        ctx=None,
    )

    assert elicitation.await_args.kwargs["message"].startswith(
        'The agent wants to upgrade 3 APs on site "HQ" '
        "to AP firmware version 0.14.23451."
    )
    assert write_upgrade.call_count == expected_write_calls
    if decision == "decline":
        assert result == {"message": "Action declined by user."}
