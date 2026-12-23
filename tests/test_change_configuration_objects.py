from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import pytest
from fastmcp.exceptions import ToolError

from mistmcp.tools import change_configuration_objects as change
from mistmcp.tools import get_configuration_objects as read

ORG_ID = UUID(int=1)
WLAN_ID = UUID(int=2)


@pytest.mark.parametrize(
    ("action", "payload", "error"),
    [
        (
            change.Action_type.CREATE,
            {"enabled": False},
            "missing required fields: ssid",
        ),
        (
            change.Action_type.UPDATE,
            {"auth": {"key_idx": "bad"}},
            "['auth']['key_idx']",
        ),
        (change.Action_type.UPDATE, {"-auth": "bad"}, "remove a field only on update"),
        (change.Action_type.DELETE, {"ssid": "ignored"}, "delete does not take"),
    ],
)
async def test_invalid_payload_stops_before_api_and_approval(
    monkeypatch, action, payload, error
):
    session = AsyncMock()
    confirm = AsyncMock()
    monkeypatch.setattr(change, "get_apisession", session)
    monkeypatch.setattr(change, "config_elicitation_handler", confirm)

    with pytest.raises(ToolError) as exc:
        await change.change_configuration_objects(
            action, change.Object_type.ORG_WLANS, payload, ORG_ID, None, WLAN_ID, Mock()
        )

    assert error in str(exc.value)
    assert "bad" not in str(exc.value)
    session.assert_not_awaited()
    confirm.assert_not_awaited()


@pytest.mark.parametrize("decision", ["accept", "decline"])
async def test_update_previews_only_target_and_keeps_original_payload(
    monkeypatch, decision
):
    session = Mock()
    payload = {
        "enabled": False,
        "auth": {"type": "psk", "psk": "proposed-credential"},
        "-bonjour": "",
        "future_field": "future-value",
    }
    wlan_api = change.mistapi.api.v1.orgs.wlans
    get_wlan = Mock(
        return_value=SimpleNamespace(
            status_code=200,
            data={"ssid": "Corp", "enabled": True, "auth": {"psk": "old-credential"}},
        )
    )
    write = Mock(return_value=SimpleNamespace(status_code=200, data={"ok": True}))
    list_wlans = Mock(side_effect=AssertionError("must not list WLANs"))
    monkeypatch.setattr(wlan_api, "getOrgWLAN", get_wlan)
    monkeypatch.setattr(wlan_api, "listOrgWlans", list_wlans)
    monkeypatch.setattr(wlan_api, "updateOrgWlan", write)
    monkeypatch.setattr(
        change, "get_apisession", AsyncMock(return_value=(session, "json"))
    )
    monkeypatch.setattr(change, "format_response", lambda response, _: response.data)

    async def confirm(*, message, ctx):
        write.assert_not_called()
        assert f'update WLAN "Corp" (ID {WLAN_ID}) in organization {ORG_ID}.' in message
        assert '"enabled": true -> false' in message
        assert 'Remove "bonjour"' in message
        assert "replaced in full" in message
        assert "credential" not in message and "future-value" not in message
        assert message.endswith("Do you approve this request?")
        return SimpleNamespace(action=decision)

    monkeypatch.setattr(change, "config_elicitation_handler", confirm)
    result = await change.change_configuration_objects(
        change.Action_type.UPDATE,
        change.Object_type.ORG_WLANS,
        payload,
        ORG_ID,
        None,
        WLAN_ID,
        Mock(),
    )

    get_wlan.assert_called_once_with(session, org_id=str(ORG_ID), wlan_id=str(WLAN_ID))
    list_wlans.assert_not_called()
    if decision == "accept":
        write.assert_called_once_with(
            session, org_id=str(ORG_ID), wlan_id=str(WLAN_ID), body=payload
        )
        assert result == {"ok": True}
    else:
        write.assert_not_called()
        assert result == {"message": "Action declined by user."}


@pytest.fixture(params=["securityzones", "zonepolicies"])
def zone_config(request):
    collection = request.param
    fields = {"name": "Office"}
    if collection == "zonepolicies":
        fields.update(from_zones=["corp"], to_zones=["wan"], services=["dns"])
    return f"org_{collection}", f"/api/v1/orgs/{ORG_ID}/{collection}", fields


async def test_read_org_zone_objects(monkeypatch, zone_config):
    object_type, uri, fields = zone_config
    session = Mock()
    obj = {"id": str(WLAN_ID), **fields}
    session.mist_get.side_effect = [
        SimpleNamespace(status_code=200, data=[obj]),
        SimpleNamespace(status_code=200, data=obj),
    ]
    monkeypatch.setattr(
        read, "get_apisession", AsyncMock(return_value=(session, "json"))
    )
    monkeypatch.setattr(read, "format_response", lambda response, _: response.data)

    args = (ORG_ID, read.Object_type(object_type), None)
    listed = await read.get_configuration_objects(*args, None, None, None, False, 5)
    detail = await read.get_configuration_objects(*args, WLAN_ID, None, None, False, 5)

    assert listed == [{"name": "Office", "id": str(WLAN_ID)}]
    assert detail == obj
    assert [call.kwargs["uri"] for call in session.mist_get.call_args_list] == [
        uri,
        f"{uri}/{WLAN_ID}",
    ]
    assert session.mist_get.call_args_list[0].kwargs["query"]["limit"] == "5"


async def test_new_zone_types_require_create_fields(monkeypatch, zone_config):
    object_type, _, _ = zone_config
    session = AsyncMock()
    monkeypatch.setattr(change, "get_apisession", session)

    with pytest.raises(ToolError, match="missing required fields: name"):
        await change.change_configuration_objects(
            change.Action_type.CREATE,
            change.Object_type(object_type),
            {},
            ORG_ID,
            None,
            None,
            Mock(),
        )
    session.assert_not_awaited()


@pytest.mark.parametrize(
    ("action", "method"),
    [("create", "mist_post"), ("update", "mist_put"), ("delete", "mist_delete")],
)
async def test_write_org_zone_objects_after_approval(
    monkeypatch, zone_config, action, method
):
    object_type, uri, fields = zone_config
    session = Mock()
    write = getattr(session, method)
    write.return_value = SimpleNamespace(status_code=200, data={"ok": True})
    session.mist_get.return_value = SimpleNamespace(
        status_code=200, data={"name": "Office"}
    )
    monkeypatch.setattr(
        change, "get_apisession", AsyncMock(return_value=(session, "json"))
    )
    monkeypatch.setattr(change, "format_response", lambda response, _: response.data)
    object_id = None if action == "create" else WLAN_ID
    payload = (
        fields
        if action == "create"
        else {"name": "Renamed"}
        if action == "update"
        else None
    )

    async def confirm(*, message, ctx):
        write.assert_not_called()
        assert message.startswith(f"The agent wants to {action} ")
        assert '"Office"' in message
        if object_id is not None:
            session.mist_get.assert_called_once_with(uri=f"{uri}/{object_id}", query={})
        else:
            session.mist_get.assert_not_called()
        return SimpleNamespace(action="accept")

    monkeypatch.setattr(change, "config_elicitation_handler", confirm)
    result = await change.change_configuration_objects(
        change.Action_type(action),
        change.Object_type(object_type),
        payload,
        ORG_ID,
        None,
        object_id,
        Mock(),
    )
    assert result == {"ok": True}
    write.assert_called_once()
    assert write.call_args.kwargs["uri"] == (
        uri if object_id is None else f"{uri}/{object_id}"
    )
    if payload is not None:
        assert write.call_args.kwargs["body"] == payload
