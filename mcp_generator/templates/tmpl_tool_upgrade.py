UPGRADE_OPERATIONS = [
    "cancelOrgDeviceUpgrade",
    "cancelOrgMxEdgeUpgrade",
    "cancelOrgSsrUpgrade",
    "cancelSiteMxEdgeUpgrade",
    "getOrgDeviceUpgrade",
    "getOrgMxEdgeUpgrade",
    "getOrgSsrUpgrade",
    "getSiteMxEdgeUpgrade",
    "upgradeOrgDevices",
    "upgradeOrgMxEdges",
    "upgradeOrgSsrs",
    "upgradeSiteMxEdges",
    "listSiteMxEdgeUpgrades",
    "listOrgSsrUpgrades",
    "listOrgMxEdgeUpgrades",
    "listOrgDeviceUpgrades",
    "listOrgAvailableSsrVersions",
    "listOrgAvailableDeviceVersions",
]

# Template for individual tool files
TOOL_TEMPLATE_UPGRADE = '''"""
--------------------------------------------------------------------------------
-------------------------------- Mist MCP SERVER -------------------------------

    Written by: Thomas Munzer (tmunzer@juniper.net)
    Github    : https://github.com/tmunzer/mistmcp

    This package is licensed under the MIT License.

--------------------------------------------------------------------------------
"""

import json
from datetime import datetime, timezone
from enum import Enum
from typing import Annotated, Any
from uuid import UUID

import mistapi
from fastmcp import Context
from fastmcp.exceptions import ToolError
from pydantic import Field

from mistmcp.elicitation_processor import config_elicitation_handler
from mistmcp.logger import logger
from mistmcp.request_processor import get_apisession
from mistmcp.response_formatter import format_response
from mistmcp.response_processor import handle_network_error, process_response
from mistmcp.server import mcp


class UpgradeActionType(Enum):
    CANCEL_ORG_DEVICE_UPGRADE = "cancel_org_device_upgrade"
    CANCEL_ORG_MX_EDGE_UPGRADE = "cancel_org_mx_edge_upgrade"
    CANCEL_ORG_SSR_UPGRADE = "cancel_org_ssr_upgrade"
    CANCEL_SITE_MX_EDGE_UPGRADE = "cancel_site_mx_edge_upgrade"
    GET_ORG_DEVICE_UPGRADE = "get_org_device_upgrade"
    GET_ORG_MX_EDGE_UPGRADE = "get_org_mx_edge_upgrade"
    GET_ORG_SSR_UPGRADE = "get_org_ssr_upgrade"
    GET_SITE_MX_EDGE_UPGRADE = "get_site_mx_edge_upgrade"
    LIST_ORG_AVAILABLE_DEVICE_VERSIONS = "list_org_available_device_versions"
    LIST_ORG_AVAILABLE_SSR_VERSIONS = "list_org_available_ssr_versions"
    LIST_ORG_DEVICE_UPGRADES = "list_org_device_upgrades"
    LIST_ORG_MX_EDGE_UPGRADES = "list_org_mx_edge_upgrades"
    LIST_ORG_SSR_UPGRADES = "list_org_ssr_upgrades"
    LIST_SITE_AVAILABLE_DEVICE_VERSIONS = "list_site_available_device_versions"
    LIST_SITE_MX_EDGE_UPGRADES = "list_site_mx_edge_upgrades"
    UPGRADE_ORG_DEVICES = "upgrade_org_devices"
    UPGRADE_ORG_MX_EDGES = "upgrade_org_mx_edges"
    UPGRADE_ORG_SSRS = "upgrade_org_ssrs"
    UPGRADE_SITE_MX_EDGES = "upgrade_site_mx_edges"


class FirmwareType(Enum):
    AP = "ap"
    SWITCH = "switch"
    GATEWAY = "gateway"


class Channel(Enum):
    ALPHA = "alpha"
    BETA = "beta"
    STABLE = "stable"


PAYLOAD_REQUIRED_ACTIONS = {
    UpgradeActionType.UPGRADE_ORG_DEVICES,
    UpgradeActionType.UPGRADE_ORG_MX_EDGES,
    UpgradeActionType.UPGRADE_ORG_SSRS,
    UpgradeActionType.UPGRADE_SITE_MX_EDGES,
}

PAYLOAD_CONTRACTS: dict[UpgradeActionType, dict[str, Any]] = {
    UpgradeActionType.UPGRADE_ORG_DEVICES: {
        "schema": "upgrade_org_devices",
        "required": [],
        "attributes": [
            "all_sites",
            "canary_phases",
            "device_type",
            "download_strategy",
            "max_failure_percentage",
            "max_failures",
            "models",
            "p2p_cluster_size",
            "p2p_parallelism",
            "reboot_at",
            "reboot_datetime",
            "reboot_strategy",
            "rrm_first_batch_percentage",
            "rrm_max_batch_percentage",
            "rrm_mesh_upgrade",
            "rrm_node_order",
            "rrm_slow_ramp",
            "rules",
            "site_ids",
            "snapshot",
            "start_datetime",
            "start_time",
            "strategy",
            "versions",
        ],
        "attribute_descriptions": {
            "all_sites": "When true, applies the upgrade across all organization sites.",
            "canary_phases": "Canary rollout percentages. Used when strategy is canary.",
            "device_type": "Target device type for this upgrade batch.",
            "download_strategy": "Image download strategy before reboot/activation.",
            "max_failure_percentage": "Stop rollout when failure percentage exceeds this threshold.",
            "max_failures": "Stop rollout when the absolute failure count exceeds this value.",
            "models": "Optional list of hardware models to target.",
            "p2p_cluster_size": "Peer-to-peer download cluster size.",
            "p2p_parallelism": "Number of peer-to-peer download groups processed in parallel.",
            "reboot_at": "Epoch timestamp for scheduled reboot.",
            "reboot_datetime": "Datetime string for scheduled reboot.",
            "reboot_strategy": "How reboots are orchestrated across devices.",
            "rrm_first_batch_percentage": "First rollout batch size percentage when using RRM strategy.",
            "rrm_max_batch_percentage": "Maximum rollout batch size percentage when using RRM strategy.",
            "rrm_mesh_upgrade": "RRM mesh upgrade behavior control.",
            "rrm_node_order": "Node ordering policy for RRM/mesh rollout.",
            "rrm_slow_ramp": "Enable slower progressive ramp-up for rollout.",
            "rules": "Selection rules to match devices by attributes such as name/model/role.",
            "site_ids": "Optional list of site IDs to scope the upgrade.",
            "snapshot": "When true, create a snapshot before upgrading.",
            "start_datetime": "Datetime string for scheduled start.",
            "start_time": "Epoch timestamp for scheduled start.",
            "strategy": "Rollout strategy (for example canary, serial, big_bang, rrm).",
            "versions": "List of firmware targets. Each item can specify firmware_type/model/version fields.",
        },
        "example": {
            "device_type": "ap",
            "all_sites": True,
            "strategy": "canary",
            "canary_phases": [1, 10, 50, 100],
            "max_failure_percentage": 20,
            "versions": [
                {
                    "firmware_type": "ap",
                    "version": "0.13.24558",
                }
            ],
            "start_time": 1735718400,
        },
    },
    UpgradeActionType.UPGRADE_ORG_MX_EDGES: {
        "schema": "mxedge_upgrade_multi",
        "required": ["mxedge_ids"],
        "attributes": [
            "allow_downgrades",
            "canary_phases",
            "channel",
            "distro",
            "max_failure_percentage",
            "mxedge_ids",
            "start_time",
            "strategy",
            "versions",
        ],
        "attribute_descriptions": {
            "allow_downgrades": "Allow target versions older than currently running versions.",
            "canary_phases": "Canary rollout percentages when strategy is canary.",
            "channel": "Release channel to use (alpha, beta, stable).",
            "distro": "Target distro/build train identifier.",
            "max_failure_percentage": "Stop rollout when failure percentage exceeds this threshold.",
            "mxedge_ids": "List of MX Edge IDs to upgrade.",
            "start_time": "Epoch timestamp for scheduled start.",
            "strategy": "Rollout strategy (canary, serial, big_bang).",
            "versions": "Per-component target versions (for example mxagent, tunterm).",
        },
        "example": {
            "mxedge_ids": ["00000000-0000-0000-0000-000000000001"],
            "channel": "stable",
            "strategy": "serial",
            "max_failure_percentage": 20,
            "versions": {
                "mxagent": "0.8.10",
                "tunterm": "0.8.10",
            },
            "start_time": 1735718400,
        },
    },
    UpgradeActionType.UPGRADE_ORG_SSRS: {
        "schema": "ssr_upgrade_multi",
        "required": ["device_ids"],
        "attributes": [
            "channel",
            "device_ids",
            "reboot_at",
            "start_time",
            "strategy",
            "version",
        ],
        "attribute_descriptions": {
            "channel": "Release channel to use (alpha, beta, stable).",
            "device_ids": "List of SSR device IDs to upgrade.",
            "reboot_at": "Epoch timestamp for scheduled reboot.",
            "start_time": "Epoch timestamp for scheduled start.",
            "strategy": "Rollout strategy (serial or big_bang).",
            "version": "Target SSR version string.",
        },
        "example": {
            "device_ids": ["00000000-0000-0000-0000-000000000001"],
            "version": "6.2.0",
            "channel": "stable",
            "strategy": "serial",
            "start_time": 1735718400,
        },
    },
    UpgradeActionType.UPGRADE_SITE_MX_EDGES: {
        "schema": "mxedge_upgrade_multi",
        "required": ["mxedge_ids"],
        "attributes": [
            "allow_downgrades",
            "canary_phases",
            "channel",
            "distro",
            "max_failure_percentage",
            "mxedge_ids",
            "start_time",
            "strategy",
            "versions",
        ],
        "attribute_descriptions": {
            "allow_downgrades": "Allow target versions older than currently running versions.",
            "canary_phases": "Canary rollout percentages when strategy is canary.",
            "channel": "Release channel to use (alpha, beta, stable).",
            "distro": "Target distro/build train identifier.",
            "max_failure_percentage": "Stop rollout when failure percentage exceeds this threshold.",
            "mxedge_ids": "List of MX Edge IDs to upgrade.",
            "start_time": "Epoch timestamp for scheduled start.",
            "strategy": "Rollout strategy (canary, serial, big_bang).",
            "versions": "Per-component target versions (for example mxagent, tunterm).",
        },
        "example": {
            "mxedge_ids": ["00000000-0000-0000-0000-000000000001"],
            "channel": "stable",
            "strategy": "serial",
            "versions": {
                "mxagent": "0.8.10",
                "tunterm": "0.8.10",
            },
            "start_time": 1735718400,
        },
    },
}


def _filter_versions_by_model(data: Any, model: str) -> Any:
    """Keep only firmware entries for the requested comma-separated models."""
    models = {item.strip().lower() for item in model.split(",") if item.strip()}
    if not models or not isinstance(data, list):
        return data
    return [
        entry
        for entry in data
        if isinstance(entry, dict) and str(entry.get("model", "")).lower() in models
    ]


def _format_attribute_descriptions(contract: dict[str, Any]) -> str:
    descriptions: dict[str, str] = contract.get("attribute_descriptions", {})
    entries: list[str] = []
    for attribute in contract["attributes"]:
        details = descriptions.get(attribute, "No description available.")
        entries.append(f"{attribute}: {details}")
    return "; ".join(entries)


def _build_action_type_description() -> str:
    return "\\n".join(
        [
            "Upgrade action to execute.",
            "Read actions: get_*, list_*.",
            "Write actions: cancel_*, upgrade_* (elicitation required).",
            "Payload format is documented in the `payload` parameter description.",
        ]
    )


def _build_payload_description() -> str:
    lines = [
        "Payload for upgrade_* actions only.",
        "Do not send `payload` for get_*, list_*, or cancel_* actions.",
        "Per-action payload contracts:",
    ]

    for action in sorted(PAYLOAD_REQUIRED_ACTIONS, key=lambda value: value.value):
        contract = PAYLOAD_CONTRACTS[action]
        required = ", ".join(contract["required"]
                             ) if contract["required"] else "none"
        attributes = ", ".join(contract["attributes"])
        attribute_descriptions = _format_attribute_descriptions(contract)
        example_text = json.dumps(contract["example"], ensure_ascii=True)
        lines.append(
            f"- {action.value}: schema `{contract['schema']}`, required keys: {required}, "
            f"allowed attributes: {attributes}, "
            f"attribute descriptions: {attribute_descriptions}, "
            f"example: `{example_text}`"
        )

    lines.append(
        "If unsure, use the matching list/get action first to discover valid versions/channels and targets, then submit payload."
    )
    return "\\n".join(lines)


ACTION_TYPE_DESCRIPTION = _build_action_type_description()
PAYLOAD_DESCRIPTION = _build_payload_description()


def _ensure_parameter(value: Any, parameter_name: str, action: UpgradeActionType) -> None:
    if value is None:
        raise ToolError(
            {
                "status_code": 400,
                "message": f"`{parameter_name}` is required for `action_type={action.value}`.",
            }
        )


def _require_str(value: str | None, parameter_name: str, action: UpgradeActionType) -> str:
    _ensure_parameter(value, parameter_name, action)
    if value is None:
        raise AssertionError("unreachable")
    return value


def _require_payload_dict(
    value: dict[str, Any] | list[Any] | None,
    action: UpgradeActionType,
) -> dict[str, Any]:
    _ensure_parameter(value, "payload", action)
    if not isinstance(value, dict):
        raise ToolError(
            {
                "status_code": 400,
                "message": f"`payload` must be an object for `action_type={action.value}`.",
            }
        )
    return value


def _format_firmware_targets(payload: dict[str, Any], device_type: str | None) -> str:
    versions = payload.get("versions")
    family_labels = {"ap": "AP", "junos": "Junos", "ssr": "SSR"}
    targets: list[str] = []
    for entry in versions if isinstance(versions, list) else ():
        if not isinstance(entry, dict):
            continue
        model_versions = entry.get("model_version")
        if isinstance(model_versions, dict):
            targets.extend(
                f"{model} firmware version {version}"
                for model, version in model_versions.items()
            )
        elif entry.get("version") is not None:
            firmware_type = entry.get("firmware_type")
            if not isinstance(firmware_type, str):
                firmware_type = device_type
            family = family_labels.get(firmware_type or "", firmware_type)
            prefix = f"{family} " if family else ""
            target = f"{prefix}firmware version {entry['version']}"
            if model := entry.get("model"):
                target += f" for model {model}"
            targets.append(target)

    if targets:
        return " to " + "; ".join(targets)

    if payload.get("version") is not None:
        return f" to firmware version {payload['version']}"
    return " to the latest available firmware (Mist default)"


def _format_upgrade_schedule(payload: dict[str, Any]) -> str:
    details: list[str] = []
    for key in (
        "strategy",
        "download_strategy",
        "reboot_strategy",
        "start_datetime",
        "start_time",
        "reboot_datetime",
        "reboot_at",
    ):
        value = payload.get(key)
        if value is None:
            continue
        if (
            key in {"start_time", "reboot_at"}
            and isinstance(value, (int, float))
            and not isinstance(value, bool)
        ):
            try:
                value = datetime.fromtimestamp(value, tz=timezone.utc).isoformat(
                    timespec="seconds"
                )
            except (OverflowError, OSError, ValueError):
                value = f"Unix timestamp {value}"
        elif key in {"start_datetime", "reboot_datetime"} and isinstance(value, str):
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    value = f"{value} (site local time)"
            except ValueError:
                pass
        details.append(f"{key.replace('_', ' ')}: {value}")
    return f" Requested settings: {'; '.join(details)}." if details else ""


def _site_label(site: dict[str, Any] | None, site_id: str) -> str:
    if site and site.get("name"):
        return f"site {json.dumps(site['name'], ensure_ascii=False)}"
    return f"site ID {site_id}"


async def _resolve_site_label(apisession: Any, site_id: str) -> str:
    site_response = mistapi.api.v1.sites.sites.getSiteInfo(
        apisession, site_id=site_id
    )
    await process_response(site_response)
    site_info = site_response.data if isinstance(site_response.data, dict) else None
    return _site_label(site_info, site_id)


_MAX_LISTED_SITES = 10


async def _resolve_sites_scope(apisession: Any, org_id: str, site_ids: list[str]) -> str:
    listed_ids = site_ids[:_MAX_LISTED_SITES]
    # One search call resolves all displayed names; the id filter accepts CSV.
    search_response = mistapi.api.v1.orgs.sites.searchOrgSites(
        apisession,
        org_id=org_id,
        id=",".join(listed_ids),
        limit=len(listed_ids),
    )
    await process_response(search_response)
    search_data = search_response.data
    rows = search_data.get("results") if isinstance(search_data, dict) else None
    sites_by_id = {
        str(row["id"]): row
        for row in (rows if isinstance(rows, list) else [])
        if isinstance(row, dict) and row.get("id")
    }
    labels = [_site_label(sites_by_id.get(site_id), site_id) for site_id in listed_ids]
    if len(site_ids) == 1:
        return labels[0]
    names = ", ".join(label.removeprefix("site ") for label in labels)
    remaining = len(site_ids) - len(listed_ids)
    suffix = f" and {remaining} more" if remaining else ""
    return f"{len(site_ids)} selected sites: {names}{suffix}"


def _format_device_selection_rules(rules: Any) -> str:
    if not isinstance(rules, list):
        return "matching the requested device-selection rules"

    formatted_rules = [
        " and ".join(
            f"{json.dumps(key)}={json.dumps(value, ensure_ascii=False)}"
            for key, value in rule.items()
        )
        for rule in rules
        if isinstance(rule, dict)
    ]
    if not formatted_rules:
        return "matching the requested device-selection rules"
    return "matching device-selection rules: " + " OR ".join(formatted_rules)


async def _build_org_device_upgrade_confirmation_message(
    apisession: Any, org_id: str, payload: dict[str, Any]
) -> str:
    requested_device_type = payload.get("device_type")
    if isinstance(requested_device_type, Enum):
        requested_device_type = requested_device_type.value
    device_type = (
        requested_device_type if isinstance(requested_device_type, str) else None
    )
    type_labels = {
        "ap": "APs",
        "gateway": "gateways",
        "router": "routers",
        "switch": "switches",
    }
    plural = type_labels.get(device_type or "", "devices")

    target_site_ids: list[str] = []
    requested_site_ids = payload.get("site_ids")
    if payload.get("all_sites") is True:
        site_count_response = mistapi.api.v1.orgs.sites.countOrgSites(
            apisession,
            org_id=org_id,
            distinct="wifi_enabled",
            limit=10,
        )
        await process_response(site_count_response)
        site_count_data = site_count_response.data
        site_count_rows = (
            site_count_data.get("results")
            if isinstance(site_count_data, dict)
            else None
        )
        if not isinstance(site_count_rows, list) or any(
            not isinstance(row, dict)
            or not isinstance(row.get("count"), int)
            or isinstance(row.get("count"), bool)
            for row in site_count_rows
        ):
            raise ToolError(
                {
                    "status_code": 502,
                    "message": (
                        "Mist returned an invalid organization site-count "
                        "response; the upgrade was not submitted."
                    ),
                }
            )
        # A boolean site attribute bounds the aggregation to a few buckets.
        site_count = sum(row["count"] for row in site_count_rows)
        scope = f"all {site_count} sites in organization {org_id}"
    elif isinstance(requested_site_ids, list) and requested_site_ids:
        target_site_ids = list(
            dict.fromkeys(str(site_id) for site_id in requested_site_ids)
        )
        scope = await _resolve_sites_scope(apisession, org_id, target_site_ids)
    else:
        scope = (
            f"organization {org_id}; the request does not specify "
            "`all_sites` or `site_ids`"
        )

    rules = payload.get("rules")
    models = payload.get("models")
    model_names = [str(model) for model in models] if isinstance(models, list) else []
    count: int | None = None
    if (
        len(target_site_ids) == 1
        and not rules
        and device_type in {"ap", "gateway", "switch"}
    ):
        search_response = mistapi.api.v1.orgs.devices.searchOrgDevices(
            apisession,
            org_id=org_id,
            site_id=target_site_ids[0],
            type=device_type,
            model=",".join(model_names) if model_names else None,
            limit=1,
        )
        await process_response(search_response)
        if isinstance(search_response.data, dict):
            total = search_response.data.get("total")
            if isinstance(total, int) and not isinstance(total, bool):
                count = total

    prefix = f"{count} " if count is not None else ""
    target = f"{prefix}{plural} on {scope}"
    if model_names:
        target += f" (models: {', '.join(model_names)})"

    if rules:
        target += f" {_format_device_selection_rules(rules)}"
    if count is None:
        target += " (device count unavailable in the preflight)"

    message = (
        f"The agent wants to upgrade {target}"
        f"{_format_firmware_targets(payload, device_type)}."
    )
    if count is not None:
        message += (
            " This is the current inventory count; Mist determines final "
            "upgrade eligibility when it processes the request."
        )
    return message + _format_upgrade_schedule(payload)


def _build_named_device_upgrade_confirmation_message(
    device_name: str,
    scope: str,
    payload: dict[str, Any],
    device_ids_key: str,
) -> str:
    device_ids = payload.get(device_ids_key)
    if isinstance(device_ids, list):
        count = len({str(device_id) for device_id in device_ids})
        noun = device_name if count == 1 else f"{device_name}s"
        target = f"{count} {noun}"
    else:
        target = f"{device_name} devices"

    versions = payload.get("versions")
    version_details: list[str] = []
    if isinstance(versions, dict) and versions:
        version_details.append(
            "to component versions "
            + ", ".join(
                f"{component} {version}"
                for component, version in versions.items()
            )
        )
    elif payload.get("version") is not None:
        version_details.append(f"to firmware version {payload['version']}")
    if payload.get("channel") is not None:
        version_details.append(f"on the {payload['channel']} release channel")
    if not version_details:
        version_details.append("to the requested firmware version")

    message = (
        f"The agent wants to upgrade {target} on {scope} "
        + " and ".join(version_details)
        + "."
    )
    return message + _format_upgrade_schedule(payload)


async def _confirm_upgrade_write_action(
    ctx: Context, message: str
) -> dict[str, str] | None:
    try:
        elicitation_response = await config_elicitation_handler(
            message=f"{message}\\n\\nDo you approve this request?",
            ctx=ctx,
        )
    except Exception as exc:
        raise ToolError(
            {
                "status_code": 400,
                "message": (
                    "AI App does not support elicitation. You cannot use it to "
                    "trigger upgrade write actions. Please use the Mist API "
                    "directly or use an AI App with elicitation support."
                ),
            }
        ) from exc

    if elicitation_response.action == "decline":
        return {"message": "Action declined by user."}
    if elicitation_response.action == "cancel":
        return {"message": "Action canceled by user."}
    return None


@mcp.tool(
    name="mist_upgrades",
    description="""Manage all Mist device upgrade operations in a single tool. Supports listing and retrieving upgrade jobs and available versions, and running upgrade/cancel actions for org/site devices, MX Edges, and SSR devices. Before a mutating action, the confirmation summarizes its target, firmware, and any requested rollout strategy or timing. It includes a current inventory count when the target can be counted reliably; Mist determines final upgrade eligibility when processing the request.""",
    tags={"utilities_upgrade"},
    annotations={
        "title": "Upgrade operations",
        "readOnlyHint": False,
        "destructiveHint": True,
        "openWorldHint": True,
        "idempotentHint": False,
    },
)
async def upgrades(
    action_type: Annotated[
        UpgradeActionType,
        Field(
            description=ACTION_TYPE_DESCRIPTION
        ),
    ],
    org_id: Annotated[
        UUID | None,
        Field(
            description="""Organization ID. Required for org-scoped actions.""",
            default=None,
        ),
    ],
    site_id: Annotated[
        UUID | None,
        Field(
            description="""Site ID. Required for site-scoped actions.""",
            default=None,
        ),
    ],
    upgrade_id: Annotated[
        UUID | None,
        Field(
            description="""Upgrade job ID. Required for get/cancel actions on a specific upgrade.""",
            default=None,
        ),
    ],
    payload: Annotated[
        dict[str, Any] | list[Any] | None,
        Field(
            description=PAYLOAD_DESCRIPTION,
            default=None,
        ),
    ],
    firmware_type: Annotated[
        FirmwareType | None,
        Field(
            description="""Firmware type filter (ap, switch, gateway). Only for list_org_available_device_versions and list_site_available_device_versions.""",
            default=None,
        ),
    ],
    model: Annotated[
        str | None,
        Field(
            description="""Model filter for available device versions listing. Exact model name, case insensitive; use a comma-separated list for several models (e.g. `AP45,AP34`). Only versions for these models are returned.""",
            default=None,
        ),
    ],
    channel: Annotated[
        Channel | None,
        Field(
            description="""SSR release channel for list_org_available_ssr_versions. Defaults to stable if omitted.""",
            default=None,
        ),
    ],
    mac: Annotated[
        str | None,
        Field(
            description="""MAC filter for list_org_available_ssr_versions.""",
            default=None,
        ),
    ],
    status: Annotated[
        str | None,
        Field(
            description="""Status filter for list_site_device_upgrades.""",
            default=None,
        ),
    ],
    ctx: Context,
) -> dict | list | str:
    """Manage all upgrade-related operations."""

    logger.debug("Tool upgrades called")
    logger.debug(
        "Input Parameters: action_type=%s org_id=%s site_id=%s upgrade_id=%s payload=%s firmware_type=%s model=%s channel=%s mac=%s status=%s",
        action_type,
        org_id,
        site_id,
        upgrade_id,
        payload,
        firmware_type,
        model,
        channel,
        mac,
        status,
    )

    if payload is not None and action_type not in PAYLOAD_REQUIRED_ACTIONS:
        raise ToolError(
            {
                "status_code": 400,
                "message": (
                    f"`payload` is not supported for `action_type={action_type.value}`. "
                    "Use payload only with upgrade_* actions."
                ),
            }
        )

    apisession, response_format = await get_apisession()

    try:
        match action_type:
            case UpgradeActionType.CANCEL_ORG_DEVICE_UPGRADE:
                _ensure_parameter(org_id, "org_id", action_type)
                _ensure_parameter(upgrade_id, "upgrade_id", action_type)
                message = (
                    f"The agent wants to cancel device upgrade job {upgrade_id} "
                    f"for organization {org_id}."
                )
                if decision := await _confirm_upgrade_write_action(ctx, message):
                    return decision
                response = mistapi.api.v1.orgs.devices.cancelOrgDeviceUpgrade(
                    apisession,
                    org_id=str(org_id),
                    upgrade_id=str(upgrade_id),
                )
            case UpgradeActionType.CANCEL_ORG_MX_EDGE_UPGRADE:
                _ensure_parameter(org_id, "org_id", action_type)
                _ensure_parameter(upgrade_id, "upgrade_id", action_type)
                message = (
                    f"The agent wants to cancel Mist Edge upgrade job "
                    f"{upgrade_id} for organization {org_id}."
                )
                if decision := await _confirm_upgrade_write_action(ctx, message):
                    return decision
                response = mistapi.api.v1.orgs.mxedges.cancelOrgMxEdgeUpgrade(
                    apisession,
                    org_id=str(org_id),
                    upgrade_id=str(upgrade_id),
                )
            case UpgradeActionType.CANCEL_ORG_SSR_UPGRADE:
                _ensure_parameter(org_id, "org_id", action_type)
                _ensure_parameter(upgrade_id, "upgrade_id", action_type)
                message = (
                    f"The agent wants to cancel SSR upgrade job {upgrade_id} "
                    f"for organization {org_id}."
                )
                if decision := await _confirm_upgrade_write_action(ctx, message):
                    return decision
                response = mistapi.api.v1.orgs.ssr.cancelOrgSsrUpgrade(
                    apisession,
                    org_id=str(org_id),
                    upgrade_id=str(upgrade_id),
                )
            case UpgradeActionType.CANCEL_SITE_MX_EDGE_UPGRADE:
                _ensure_parameter(site_id, "site_id", action_type)
                _ensure_parameter(upgrade_id, "upgrade_id", action_type)
                site_label = await _resolve_site_label(apisession, str(site_id))
                message = (
                    f"The agent wants to cancel Mist Edge upgrade job "
                    f"{upgrade_id} for {site_label}."
                )
                if decision := await _confirm_upgrade_write_action(ctx, message):
                    return decision
                response = mistapi.api.v1.sites.mxedges.cancelSiteMxEdgeUpgrade(
                    apisession,
                    site_id=str(site_id),
                    upgrade_id=str(upgrade_id),
                )
            case UpgradeActionType.GET_ORG_DEVICE_UPGRADE:
                _ensure_parameter(org_id, "org_id", action_type)
                _ensure_parameter(upgrade_id, "upgrade_id", action_type)
                response = mistapi.api.v1.orgs.devices.getOrgDeviceUpgrade(
                    apisession,
                    org_id=str(org_id),
                    upgrade_id=str(upgrade_id),
                )
            case UpgradeActionType.GET_ORG_MX_EDGE_UPGRADE:
                _ensure_parameter(org_id, "org_id", action_type)
                _ensure_parameter(upgrade_id, "upgrade_id", action_type)
                response = mistapi.api.v1.orgs.mxedges.getOrgMxEdgeUpgrade(
                    apisession,
                    org_id=str(org_id),
                    upgrade_id=str(upgrade_id),
                )
            case UpgradeActionType.GET_ORG_SSR_UPGRADE:
                _ensure_parameter(org_id, "org_id", action_type)
                _ensure_parameter(upgrade_id, "upgrade_id", action_type)
                response = mistapi.api.v1.orgs.ssr.getOrgSsrUpgrade(
                    apisession,
                    org_id=str(org_id),
                    upgrade_id=str(upgrade_id),
                )
            case UpgradeActionType.GET_SITE_MX_EDGE_UPGRADE:
                _ensure_parameter(site_id, "site_id", action_type)
                _ensure_parameter(upgrade_id, "upgrade_id", action_type)
                response = mistapi.api.v1.sites.mxedges.getSiteMxEdgeUpgrade(
                    apisession,
                    site_id=str(site_id),
                    upgrade_id=str(upgrade_id),
                )
            case UpgradeActionType.LIST_ORG_AVAILABLE_DEVICE_VERSIONS:
                _ensure_parameter(org_id, "org_id", action_type)
                response = mistapi.api.v1.orgs.devices.listOrgAvailableDeviceVersions(
                    apisession,
                    org_id=str(org_id),
                    type=firmware_type.value if firmware_type else None,
                    model=model,
                )
            case UpgradeActionType.LIST_ORG_AVAILABLE_SSR_VERSIONS:
                _ensure_parameter(org_id, "org_id", action_type)
                response = mistapi.api.v1.orgs.ssr.listOrgAvailableSsrVersions(
                    apisession,
                    org_id=str(org_id),
                    channel=channel.value if channel else "stable",
                    mac=mac,
                )
            case UpgradeActionType.LIST_ORG_DEVICE_UPGRADES:
                _ensure_parameter(org_id, "org_id", action_type)
                response = mistapi.api.v1.orgs.devices.listOrgDeviceUpgrades(
                    apisession,
                    org_id=str(org_id),
                )
            case UpgradeActionType.LIST_ORG_MX_EDGE_UPGRADES:
                _ensure_parameter(org_id, "org_id", action_type)
                response = mistapi.api.v1.orgs.mxedges.listOrgMxEdgeUpgrades(
                    apisession,
                    org_id=str(org_id),
                )
            case UpgradeActionType.LIST_ORG_SSR_UPGRADES:
                _ensure_parameter(org_id, "org_id", action_type)
                response = mistapi.api.v1.orgs.ssr.listOrgSsrUpgrades(
                    apisession,
                    org_id=str(org_id),
                )
            case UpgradeActionType.LIST_SITE_AVAILABLE_DEVICE_VERSIONS:
                _ensure_parameter(site_id, "site_id", action_type)
                response = mistapi.api.v1.sites.devices.listSiteAvailableDeviceVersions(
                    apisession,
                    site_id=str(site_id),
                    type=firmware_type.value if firmware_type else None,
                    model=model,
                )
            case UpgradeActionType.LIST_SITE_MX_EDGE_UPGRADES:
                _ensure_parameter(site_id, "site_id", action_type)
                response = mistapi.api.v1.sites.mxedges.listSiteMxEdgeUpgrades(
                    apisession,
                    site_id=str(site_id),
                )
            case UpgradeActionType.UPGRADE_ORG_DEVICES:
                _ensure_parameter(org_id, "org_id", action_type)
                payload_value = _require_payload_dict(payload, action_type)
                message = await _build_org_device_upgrade_confirmation_message(
                    apisession, str(org_id), payload_value
                )
                if decision := await _confirm_upgrade_write_action(ctx, message):
                    return decision
                response = mistapi.api.v1.orgs.devices.upgradeOrgDevices(
                    apisession,
                    org_id=str(org_id),
                    body=payload_value,
                )
            case UpgradeActionType.UPGRADE_ORG_MX_EDGES:
                _ensure_parameter(org_id, "org_id", action_type)
                payload_value = _require_payload_dict(payload, action_type)
                message = _build_named_device_upgrade_confirmation_message(
                    "Mist Edge",
                    f"organization {org_id}",
                    payload_value,
                    "mxedge_ids",
                )
                if decision := await _confirm_upgrade_write_action(ctx, message):
                    return decision
                response = mistapi.api.v1.orgs.mxedges.upgradeOrgMxEdges(
                    apisession,
                    org_id=str(org_id),
                    body=payload_value,
                )
            case UpgradeActionType.UPGRADE_ORG_SSRS:
                _ensure_parameter(org_id, "org_id", action_type)
                payload_value = _require_payload_dict(payload, action_type)
                message = _build_named_device_upgrade_confirmation_message(
                    "SSR",
                    f"organization {org_id}",
                    payload_value,
                    "device_ids",
                )
                if decision := await _confirm_upgrade_write_action(ctx, message):
                    return decision
                response = mistapi.api.v1.orgs.ssr.upgradeOrgSsrs(
                    apisession,
                    org_id=str(org_id),
                    body=payload_value,
                )
            case UpgradeActionType.UPGRADE_SITE_MX_EDGES:
                _ensure_parameter(site_id, "site_id", action_type)
                payload_value = _require_payload_dict(payload, action_type)
                site_label = await _resolve_site_label(apisession, str(site_id))
                message = _build_named_device_upgrade_confirmation_message(
                    "Mist Edge",
                    site_label,
                    payload_value,
                    "mxedge_ids",
                )
                if decision := await _confirm_upgrade_write_action(ctx, message):
                    return decision
                response = mistapi.api.v1.sites.mxedges.upgradeSiteMxEdges(
                    apisession,
                    site_id=str(site_id),
                    body=payload_value,
                )
            case _:
                raise ToolError(
                    {
                        "status_code": 400,
                        "message": f"Invalid action_type: {action_type.value}",
                    }
                )

        await process_response(response)
        if model and action_type in (
            UpgradeActionType.LIST_ORG_AVAILABLE_DEVICE_VERSIONS,
            UpgradeActionType.LIST_SITE_AVAILABLE_DEVICE_VERSIONS,
        ):
            response.data = _filter_versions_by_model(response.data, model)
        return format_response(response, response_format)
    except ToolError:
        raise
    except Exception as exc:
        await handle_network_error(exc)
        raise AssertionError("unreachable") from exc
'''
