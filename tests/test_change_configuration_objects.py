from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import pytest
from fastmcp.exceptions import ToolError

from mistmcp.tools import change_configuration_objects as change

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
