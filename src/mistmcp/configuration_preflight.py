import json
from uuid import UUID

import mistapi
from fastmcp.exceptions import ToolError
from jsonschema import Draft202012Validator, validators
from jsonschema.exceptions import ValidationError

from mistmcp.response_processor import process_response
from mistmcp.tools.get_configuration_objects import (
    _org_configuration_objects_getter,
    _site_configuration_objects_getter,
)
from mistmcp.tools.schemas_data import SCHEMAS_DATA

_SCHEMA_KEYS = {
    "org_gatewaytemplates": "gatewaytemplate",
    "org_servicepolicies": "org_servicepolicy",
    "org_zonepolicies": "org_zonepolicy",
    "org_wxrules": "org_wxlanrule",
    "org_wxtags": "org_wxlantag",
    "site_wxrules": "site_wxlanrule",
    "site_wxtags": "site_wxlantag",
}
_DEVICE_TYPES = {"ap", "switch", "gateway"}
_SAFE_SCALARS = {"name", "hostname", "ssid", "enabled", "hide_ssid", "vlan_id"}
_MISSING = object()


def _additional_properties(validator, constraint, instance, schema):
    # A bundled schema can lag the cloud; enforce known fields and typed maps.
    if constraint is not False:
        yield from Draft202012Validator.VALIDATORS["additionalProperties"](
            validator, constraint, instance, schema
        )


_CompatibleValidator = validators.extend(
    Draft202012Validator, {"additionalProperties": _additional_properties}
)


def _payload_error(detail: str) -> ToolError:
    return ToolError({"status_code": 400, "message": f"Invalid payload: {detail}"})


def _schema_error(error: ValidationError) -> ToolError:
    path = "payload" + "".join(f"[{part!r}]" for part in error.absolute_path)
    constraint = error.validator_value
    if error.validator == "required" and isinstance(constraint, list):
        missing = [key for key in constraint if key not in error.instance]
        detail = "missing required fields: " + ", ".join(missing)
    elif error.validator == "type":
        detail = f"expected {constraint}"
    else:
        detail = f"does not satisfy the Mist schema's {error.validator} constraint"
    return _payload_error(f"{path}: {detail}.")


def validate_configuration_payload(
    action: str, object_type: str, payload: dict | None, current: dict | None = None
) -> dict:
    if action == "delete":
        if payload is not None and payload != {}:
            raise _payload_error("delete does not take a configuration payload.")
        return {}
    if not isinstance(payload, dict) or any(
        not isinstance(key, str) or not key for key in payload
    ):
        raise _payload_error("expected a JSON object with nonempty field names.")
    if action == "update" and not payload:
        raise _payload_error("update must include at least one field.")

    fields = {}
    for key, value in payload.items():
        if not key.startswith("-"):
            fields[key] = value
        elif (
            action != "update"
            or not key[1:]
            or key.startswith("--")
            or value != ""
            or key[1:] in payload
        ):
            raise _payload_error(
                'remove a field only on update using {"-field": ""}, '
                "without also setting that field."
            )
    try:
        json.dumps(fields, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise _payload_error("field values must be valid JSON.") from exc

    if object_type in {"site_devices", "org_deviceprofiles"}:
        if current is None and "type" not in fields and action == "update":
            # A partial update can omit the discriminator; use it once read.
            return payload
        current_type = current.get("type") if current is not None else None
        device_type = fields.get("type", current_type)
        if not isinstance(device_type, str) or device_type not in _DEVICE_TYPES:
            raise _payload_error("type must be ap, switch, or gateway.")
        if current_type is not None and current_type != device_type:
            raise _payload_error("type does not match the current device or profile.")
        schema_key = f"{object_type.removesuffix('s')}_{device_type}"
    else:
        schema_key = _SCHEMA_KEYS.get(object_type, object_type.removesuffix("s"))

    schema = SCHEMAS_DATA[schema_key]["schema"]
    if action == "update":
        schema = {key: value for key, value in schema.items() if key != "required"}
    validator = _CompatibleValidator(
        schema, format_checker=Draft202012Validator.FORMAT_CHECKER
    )
    error = next(validator.iter_errors(fields), None)
    if error is not None:
        raise _schema_error(error)
    return payload


async def read_configuration_target(
    apisession: mistapi.APISession,
    object_type: str,
    org_id: UUID | None,
    site_id: UUID | None,
    object_id: UUID,
) -> dict:
    if object_type == "org_sites":
        response = mistapi.api.v1.sites.sites.getSiteInfo(
            apisession, site_id=str(object_id)
        )
        await process_response(response)
    elif object_type.startswith("org_"):
        response = await _org_configuration_objects_getter(
            apisession, object_type, str(org_id), object_id=str(object_id)
        )
    else:
        response = await _site_configuration_objects_getter(
            apisession,
            object_type,
            str(org_id) if org_id else "",
            str(site_id),
            object_id=str(object_id),
        )
    current = response.data
    if not isinstance(current, dict):
        raise ToolError(
            {
                "status_code": 502,
                "message": "Mist returned an invalid configuration object.",
            }
        )
    if object_type == "org_sites" and str(current.get("org_id")) != str(org_id):
        raise ToolError(
            {
                "status_code": 400,
                "message": "The target site does not match the requested organization.",
            }
        )
    return current


def _quoted(text: str) -> str:
    return json.dumps(
        text[:100] + ("..." if len(text) > 100 else ""), ensure_ascii=False
    )


def _describe_value(key: str, value: object) -> str:
    if value is _MISSING:
        return "not set"
    if isinstance(value, dict):
        return f"object ({len(value)} fields)"
    if isinstance(value, list):
        return f"list ({len(value)} items)"
    if key in _SAFE_SCALARS:
        if isinstance(value, str):
            return _quoted(value)
        if value is None or isinstance(value, (bool, int, float)):
            return json.dumps(value)
    return "value hidden"


def configuration_confirmation_message(
    action: str,
    object_type: str,
    scope: str,
    object_id: UUID | None,
    payload: dict,
    current: dict | None,
) -> str:
    target = payload if current is None else current
    name = next(
        (
            target[key]
            for key in ("name", "ssid", "hostname")
            if isinstance(target.get(key), str) and target[key]
        ),
        None,
    )
    kind = {
        "org_wlans": "WLAN",
        "site_wlans": "WLAN",
        "site_devices": "device",
        "org_sites": "site",
        "org_info": "organization information",
        "org_securityzones": "security zone",
        "org_zonepolicies": "zone policy",
        "org_settings": "organization settings",
        "site_settings": "site settings",
    }.get(object_type, object_type)
    label = f"{kind} {_quoted(name)}" if name else kind
    if object_id is not None and action != "create":
        label += f" (ID {object_id})"
    lines = [f"The agent wants to {action} {label} in {scope}."]

    if action != "delete" and payload:
        lines += ["", "Proposed fields:"]
        for key in list(payload)[:12]:
            if key.startswith("-"):
                lines.append(f"- Remove {_quoted(key[1:])}.")
                continue
            value = payload[key]
            new = _describe_value(key, value)
            if current is None:
                lines.append(f"- {_quoted(key)}: {new}")
                continue
            old_value = current.get(key, _MISSING)
            old = _describe_value(key, old_value)
            if old == new == "value hidden":
                lines.append(f"- {_quoted(key)}: set (values hidden)")
            else:
                lines.append(f"- {_quoted(key)}: {old} -> {new}")
        if len(payload) > 12:
            lines.append(f"- {len(payload) - 12} more fields in the request.")
        if current is not None and any(
            isinstance(v, (dict, list)) for v in payload.values()
        ):
            lines.append(
                "Objects and lists shown above are replaced in full, not merged."
            )
    return "\n".join([*lines, "", "Do you approve this request?"])
