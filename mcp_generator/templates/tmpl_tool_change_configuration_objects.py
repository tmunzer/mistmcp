CHANGE_CONFIGURATION_OBJECTS_OPERATION_IDS = [
    "updateOrg",
    "updateOrgSettings",
    "updateOrgAlarmTemplate",
    "createOrgAlarmTemplate",
    "deleteOrgAlarmTemplate",
    "updateOrgWlan",
    "createOrgWlan",
    "deleteOrgWlan",
    "updateOrgSiteGroup",
    "createOrgSiteGroup",
    "deleteOrgSiteGroup",
    "createOrgSite",
    "updateOrgAntivirusProfile",
    "createOrgAntivirusProfile",
    "deleteOrgAntivirusProfile",
    "updateOrgDeviceProfile",
    "createOrgDeviceProfile",
    "deleteOrgDeviceProfile",
    "updateOrgGatewayTemplate",
    "createOrgGatewayTemplate",
    "deleteOrgGatewayTemplate",
    "updateOrgIdpProfile",
    "createOrgIdpProfile",
    "deleteOrgIdpProfile",
    "updateOrgAAMWProfile",
    "createOrgAAMWProfile",
    "deleteOrgAAMWProfile",
    "updateOrgNacTag",
    "createOrgNacTag",
    "deleteOrgNacTag",
    "updateOrgNacRule",
    "createOrgNacRule",
    "deleteOrgNacRule",
    "updateOrgNetworkTemplate",
    "createOrgNetworkTemplate",
    "deleteOrgNetworkTemplate",
    "updateOrgNetwork",
    "createOrgNetwork",
    "deleteOrgNetwork",
    "updateOrgPsk",
    "createOrgPsk",
    "deleteOrgPsk",
    "updateOrgRfTemplate",
    "createOrgRfTemplate",
    "deleteOrgRfTemplate",
    "updateOrgService",
    "createOrgService",
    "deleteOrgService",
    "updateOrgServicePolicy",
    "createOrgServicePolicy",
    "deleteOrgServicePolicy",
    "createOrgSecurityZone",
    "updateOrgSecurityZone",
    "deleteOrgSecurityZone",
    "createOrgZonePolicy",
    "updateOrgZonePolicy",
    "deleteOrgZonePolicy",
    "updateOrgSiteTemplate",
    "createOrgSiteTemplate",
    "deleteOrgSiteTemplate",
    "updateOrgVpn",
    "createOrgVpn",
    "deleteOrgVpn",
    "updateOrgWebhook",
    "createOrgWebhook",
    "deleteOrgWebhook",
    "updateOrgTemplate",
    "createOrgTemplate",
    "deleteOrgTemplate",
    "updateOrgWxRule",
    "createOrgWxRule",
    "deleteOrgWxRule",
    "updateOrgWxTag",
    "createOrgWxTag",
    "deleteOrgWxTag",
    "updateSiteInfo",
    "deleteSite",
    "updateSiteSettings",
    "updateSiteDevice",
    "updateSitePsk",
    "createSitePsk",
    "deleteSitePsk",
    "updateSiteWebhook",
    "createSiteWebhook",
    "deleteSiteWebhook",
    "updateSiteWlan",
    "createSiteWlan",
    "deleteSiteWlan",
    "updateSiteWxRule",
    "createSiteWxRule",
    "deleteSiteWxRule",
    "updateSiteWxTag",
    "createSiteWxTag",
    "deleteSiteWxTag",
]


CHANGE_CONFIGURATION_OBJECTS_TEMPLATE = r'''
"""
--------------------------------------------------------------------------------
-------------------------------- Mist MCP SERVER -------------------------------

    Written by: Thomas Munzer (tmunzer@juniper.net)
    Github    : https://github.com/tmunzer/mistmcp

    This package is licensed under the MIT License.

--------------------------------------------------------------------------------
"""

from enum import Enum
from typing import Annotated
from uuid import UUID

import mistapi
from fastmcp import Context
from fastmcp.exceptions import ToolError
from mistapi.__api_response import APIResponse
from pydantic import Field

from mistmcp.configuration_preflight import (
    configuration_confirmation_message,
    read_configuration_target,
    validate_configuration_payload,
)
from mistmcp.elicitation_processor import config_elicitation_handler
from mistmcp.logger import logger
from mistmcp.request_processor import get_apisession
from mistmcp.response_formatter import format_response
from mistmcp.response_processor import handle_network_error, process_response
from mistmcp.server import mcp


class Object_type(Enum):
    ORG_INFO = "org_info"
    ORG_SETTINGS = "org_settings"
    ORG_ALARMTEMPLATES = "org_alarmtemplates"
    ORG_WLANS = "org_wlans"
    ORG_SITEGROUPS = "org_sitegroups"
    ORG_AVPROFILES = "org_avprofiles"
    ORG_DEVICEPROFILES = "org_deviceprofiles"
    ORG_GATEWAYTEMPLATES = "org_gatewaytemplates"
    ORG_IDPPROFILES = "org_idpprofiles"
    ORG_AAMWPROFILES = "org_aamwprofiles"
    ORG_NACTAGS = "org_nactags"
    ORG_NACRULES = "org_nacrules"
    ORG_NETWORKTEMPLATES = "org_networktemplates"
    ORG_NETWORKS = "org_networks"
    ORG_PSKS = "org_psks"
    ORG_RFTEMPLATES = "org_rftemplates"
    ORG_SERVICES = "org_services"
    ORG_SERVICEPOLICIES = "org_servicepolicies"
    ORG_SECURITYZONES = "org_securityzones"
    ORG_ZONEPOLICIES = "org_zonepolicies"
    ORG_SITES = "org_sites"
    ORG_SITETEMPLATES = "org_sitetemplates"
    ORG_VPNS = "org_vpns"
    ORG_WEBHOOKS = "org_webhooks"
    ORG_WLANTEMPLATES = "org_wlantemplates"
    ORG_WXRULES = "org_wxrules"
    ORG_WXTAGS = "org_wxtags"
    SITE_SETTINGS = "site_settings"
    SITE_DEVICES = "site_devices"
    SITE_PSKS = "site_psks"
    SITE_WEBHOOKS = "site_webhooks"
    SITE_WLANS = "site_wlans"
    SITE_WXRULES = "site_wxrules"
    SITE_WXTAGS = "site_wxtags"


class Action_type(Enum):
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"


@mcp.tool(
    name="mist_change_configuration_objects",
    description="""Update, create or delete configuration object for a specified org or site.

Known payload fields are validated against the bundled Mist schemas before approval.
Update and delete confirmations read only the target object. Previews do not display credentials or nested values.

IMPORTANT:
When updating an existing object:
1. Retrieve the current object with `mist_get_configuration_objects`
2. Modify the desired attributes
3. Submit only the attributes that need to be created or updated

It is not required to send all root attributes in the request payload. Root attributes omitted from the payload are not removed from Mist; Mist replaces the values of the root attributes included in the payload with the values sent.

When creating a new configuration object, make sure to use the`mist_get_configuration_object_schema` tool to discover the attributes of the configuration object and which of them are required.

When deleting an org WLAN template (`org_wlantemplates`), make sure to delete all WLANs that are using the template before deleting it, otherwise the deletion will fail
When creating a WLAN, make sure to set the `template_id` attribute in the payload to the ID of an existing WLAN Template. If needed, create a new WLAN Template using this tool before creating the WLAN and use the ID of the newly created template in the WLAN payload

NOTE:
- To remove a root attribute, include it in the payload with the same name prefixed by "-" and an empty string value. Example: {"-dhcpd_config": ""} removes the root attribute "dhcpd_config".

WARNING:
- when updating a nested object or list, the entire nested object or list will be replaced with the new value provided in the payload. This means that any existing values not included in the payload will be removed. To avoid accidental data loss, it is recommended to first retrieve the current configuration object using the `mist_get_configuration_objects` tool and use the retrieved object as a base for the payload, modifying only the desired attributes.
""",
    tags={"write_delete"},
    annotations={
        "title": "Change configuration objects",
        "readOnlyHint": False,
        "destructiveHint": True,
        "openWorldHint": True,
        "idempotentHint": False,
    },
)
async def change_configuration_objects(
    action_type: Annotated[
        Action_type,
        Field(
            description="Whether the action is creating a new object, updating an existing one, or deleting an existing one. When updating or deleting, the object_id parameter must be provided."
        ),
    ],
    object_type: Annotated[
        Object_type,
        Field(
            description="""Type of configuration object to create, update, or delete"""
        ),
    ],
    payload: Annotated[
        dict | None,
        Field(
            description="""JSON payload of the configuration object to update or create. When updating an existing object, include the attributes to create or update; root attributes omitted from the payload are not removed from Mist. To remove a root attribute, include it in the payload with the same name prefixed by '-' and an empty string value; for example, {'-dhcpd_config': ''} removes the root attribute 'dhcpd_config'. It is recommended to first retrieve the current configuration object using the `mist_get_configuration_objects` tool and use the retrieved object as a base for the payload, modifying only the desired attributes""",
            default=None,
        ),
    ],
    org_id: Annotated[
        UUID | None,
        Field(
            description="""Organization ID. Required when object_type starts with 'org_'""",
            default=None,
        ),
    ],
    site_id: Annotated[
        UUID | None,
        Field(
            description="""Site ID. Required when object_type starts with 'site_'""",
            default=None,
        ),
    ],
    object_id: Annotated[
        UUID | None,
        Field(
            description="""ID of the specific configuration object to update. Required when action_type is 'update' or 'delete'""",
            default=None,
        ),
    ],
    ctx: Context,
) -> dict | list | str:
    """Update, create or delete configuration object for a specified org or site.

    IMPORTANT:

    When updating an existing object:

    1. Retrieve the current object with `mist_get_configuration_objects`

    2. Modify the desired attributes

    3. Submit only the attributes that need to be created or updated

    It is not required to send all root attributes in the request payload. Root attributes omitted from the payload are not removed from Mist; Mist replaces the values of the root attributes included in the payload with the values sent.



    When creating a new configuration object, make sure to use the`mist_get_configuration_object_schema` tool to discover the attributes of the configuration object and which of them are required.



    When deleting an org WLAN template (`org_wlantemplates`), make sure to delete all WLANs that are using the template before deleting it, otherwise the deletion will fail

    When creating a WLAN, make sure to set the `template_id` attribute in the payload to the ID of an existing WLAN Template. If needed, create a new WLAN Template using this tool before creating the WLAN and use the ID of the newly created template in the WLAN payload

    NOTE:
    - To remove a root attribute, include it in the payload with the same name prefixed by "-" and an empty string value. Example: {"-dhcpd_config": ""} removes the root attribute "dhcpd_config".
    """

    logger.debug("Tool change_configuration_objects called")
    logger.debug(
        "Input Parameters: action_type: %s, object_type: %s, org_id: %s, site_id: %s, object_id: %s",
        action_type,
        object_type,
        org_id,
        site_id,
        object_id,
    )

    if action_type != Action_type.CREATE and object_id is None:
        raise ToolError(
            {
                "status_code": 400,
                "message": f"object_id parameter is required when action_type is '{action_type.value}'.",
            }
        )

    if object_type.value.startswith("org_") and not org_id:
        raise ToolError(
            {
                "status_code": 400,
                "message": (
                    "`org_id` parameter is required when `object_type` starts "
                    "with `org_`."
                ),
            }
        )

    if object_type.value.startswith("site_") and not site_id:
        raise ToolError(
            {
                "status_code": 400,
                "message": (
                    "`site_id` parameter is required when `object_type` starts "
                    "with `site_`."
                ),
            }
        )

    if object_type in {
        Object_type.ORG_INFO,
        Object_type.ORG_SETTINGS,
        Object_type.SITE_SETTINGS,
        Object_type.SITE_DEVICES,
    } and action_type != Action_type.UPDATE:
        raise ToolError(
            {
                "status_code": 400,
                "message": (
                    f"`{object_type.value}` supports `update` only. "
                    "Use `action_type=update` with `object_id`."
                ),
            }
        )

    payload = validate_configuration_payload(action_type.value, object_type.value, payload)
    apisession, response_format = await get_apisession()

    if ctx:
        current = None
        if action_type != Action_type.CREATE and object_id is not None:
            try:
                current = await read_configuration_target(
                    apisession, object_type.value, org_id, site_id, object_id
                )
            except OSError as exc:
                await handle_network_error(exc)
                raise AssertionError("unreachable") from exc
            if (
                object_type in {Object_type.SITE_DEVICES, Object_type.ORG_DEVICEPROFILES}
                and action_type == Action_type.UPDATE
            ):
                validate_configuration_payload(action_type.value, object_type.value, payload, current)
        scope = (
            f"organization {org_id}"
            if object_type.value.startswith("org_")
            else f"site {site_id}"
        )
        message = configuration_confirmation_message(
            action_type.value, object_type.value, scope, object_id, payload, current
        )
        try:
            elicitation_response = await config_elicitation_handler(
                message=message,
                ctx=ctx,
            )
        except Exception as exc:
            raise ToolError(
                {
                    "status_code": 400,
                    "message": (
                        "AI App does not support elicitation. You cannot use it to "
                        "modify configuration objects. Please use the Mist API "
                        "directly or use an AI App with elicitation support to "
                        "modify configuration objects."
                    ),
                }
            ) from exc

        if elicitation_response.action == "decline":
            return {"message": "Action declined by user."}
        elif elicitation_response.action == "cancel":
            return {"message": "Action canceled by user."}

    if object_type.value.startswith("org_") and org_id is not None:
        response = await _org_function(
            object_type=object_type,
            action_type=action_type,
            apisession=apisession,
            org_id=org_id,
            object_id=object_id,
            payload=payload,
        )
    elif object_type.value.startswith("site_") and site_id is not None:
        response = await _site_function(
            object_type=object_type,
            action_type=action_type,
            apisession=apisession,
            site_id=site_id,
            object_id=object_id,
            payload=payload,
        )
    else:
        raise ToolError(
            {
                "status_code": 400,
                "message": "Invalid object_type. Must start with 'org_' or 'site_'.",
            }
        )

    return format_response(response, response_format)


async def _org_function(
    object_type: Object_type,
    action_type: Action_type,
    apisession: mistapi.APISession,
    org_id: UUID,
    object_id: UUID | None,
    payload: dict,
) -> APIResponse:
    try:
        match object_type.value:
            case "org_info":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.orgs.updateOrg(
                        apisession,
                        org_id=str(org_id),
                        body=payload,
                    )
                    await process_response(response)
                else:
                    raise ToolError(
                        {
                            "status_code": 400,
                            "message": "Only 'update' action is supported for 'org_info' object type.",
                        }
                    )
            case "org_settings":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.setting.updateOrgSettings(
                        apisession,
                        org_id=str(org_id),
                        body=payload,
                    )
                    await process_response(response)
                else:
                    raise ToolError(
                        {
                            "status_code": 400,
                            "message": "Only 'update' action is supported for 'org_settings' object type.",
                        }
                    )
            case "org_alarmtemplates":
                if action_type.value == "update":
                    response = (
                        mistapi.api.v1.orgs.alarmtemplates.updateOrgAlarmTemplate(
                            apisession,
                            org_id=str(org_id),
                            alarmtemplate_id=str(object_id),
                            body=payload,
                        )
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = (
                        mistapi.api.v1.orgs.alarmtemplates.createOrgAlarmTemplate(
                            apisession, org_id=str(org_id), body=payload
                        )
                    )
                    await process_response(response)
                else:
                    response = (
                        mistapi.api.v1.orgs.alarmtemplates.deleteOrgAlarmTemplate(
                            apisession,
                            org_id=str(org_id),
                            alarmtemplate_id=str(object_id),
                        )
                    )
                    await process_response(response)
            case "org_wlans":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.wlans.updateOrgWlan(
                        apisession,
                        org_id=str(org_id),
                        wlan_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.orgs.wlans.createOrgWlan(
                        apisession, org_id=str(org_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.orgs.wlans.deleteOrgWlan(
                        apisession, org_id=str(org_id), wlan_id=str(object_id)
                    )
                    await process_response(response)
            case "org_sitegroups":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.sitegroups.updateOrgSiteGroup(
                        apisession,
                        org_id=str(org_id),
                        sitegroup_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.orgs.sitegroups.createOrgSiteGroup(
                        apisession, org_id=str(org_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.orgs.sitegroups.deleteOrgSiteGroup(
                        apisession, org_id=str(org_id), sitegroup_id=str(object_id)
                    )
                    await process_response(response)
            case "org_sites":
                if action_type.value == "update":
                    response = mistapi.api.v1.sites.sites.updateSiteInfo(
                        apisession,
                        site_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.orgs.sites.createOrgSite(
                        apisession, org_id=str(org_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.sites.sites.deleteSite(
                        apisession, site_id=str(object_id)
                    )
                    await process_response(response)
            case "org_avprofiles":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.avprofiles.updateOrgAntivirusProfile(
                        apisession,
                        org_id=str(org_id),
                        avprofile_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.orgs.avprofiles.createOrgAntivirusProfile(
                        apisession, org_id=str(org_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.orgs.avprofiles.deleteOrgAntivirusProfile(
                        apisession, org_id=str(org_id), avprofile_id=str(object_id)
                    )
                    await process_response(response)
            case "org_deviceprofiles":
                if action_type.value == "update":
                    response = (
                        mistapi.api.v1.orgs.deviceprofiles.updateOrgDeviceProfile(
                            apisession,
                            org_id=str(org_id),
                            deviceprofile_id=str(object_id),
                            body=payload,
                        )
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = (
                        mistapi.api.v1.orgs.deviceprofiles.createOrgDeviceProfile(
                            apisession, org_id=str(org_id), body=payload
                        )
                    )
                    await process_response(response)
                else:
                    response = (
                        mistapi.api.v1.orgs.deviceprofiles.deleteOrgDeviceProfile(
                            apisession,
                            org_id=str(org_id),
                            deviceprofile_id=str(object_id),
                        )
                    )
                    await process_response(response)
            case "org_gatewaytemplates":
                if action_type.value == "update":
                    response = (
                        mistapi.api.v1.orgs.gatewaytemplates.updateOrgGatewayTemplate(
                            apisession,
                            org_id=str(org_id),
                            gatewaytemplate_id=str(object_id),
                            body=payload,
                        )
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = (
                        mistapi.api.v1.orgs.gatewaytemplates.createOrgGatewayTemplate(
                            apisession, org_id=str(org_id), body=payload
                        )
                    )
                    await process_response(response)
                else:
                    response = (
                        mistapi.api.v1.orgs.gatewaytemplates.deleteOrgGatewayTemplate(
                            apisession,
                            org_id=str(org_id),
                            gatewaytemplate_id=str(object_id),
                        )
                    )
                    await process_response(response)
            case "org_idpprofiles":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.idpprofiles.updateOrgIdpProfile(
                        apisession,
                        org_id=str(org_id),
                        idpprofile_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.orgs.idpprofiles.createOrgIdpProfile(
                        apisession, org_id=str(org_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.orgs.idpprofiles.deleteOrgIdpProfile(
                        apisession, org_id=str(org_id), idpprofile_id=str(object_id)
                    )
                    await process_response(response)
            case "org_aamwprofiles":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.aamwprofiles.updateOrgAAMWProfile(
                        apisession,
                        org_id=str(org_id),
                        aamwprofile_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.orgs.aamwprofiles.createOrgAAMWProfile(
                        apisession, org_id=str(org_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.orgs.aamwprofiles.deleteOrgAAMWProfile(
                        apisession, org_id=str(org_id), aamwprofile_id=str(object_id)
                    )
                    await process_response(response)
            case "org_nactags":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.nactags.updateOrgNacTag(
                        apisession,
                        org_id=str(org_id),
                        nactag_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.orgs.nactags.createOrgNacTag(
                        apisession, org_id=str(org_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.orgs.nactags.deleteOrgNacTag(
                        apisession, org_id=str(org_id), nactag_id=str(object_id)
                    )
                    await process_response(response)
            case "org_nacrules":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.nacrules.updateOrgNacRule(
                        apisession,
                        org_id=str(org_id),
                        nacrule_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.orgs.nacrules.createOrgNacRule(
                        apisession, org_id=str(org_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.orgs.nacrules.deleteOrgNacRule(
                        apisession, org_id=str(org_id), nacrule_id=str(object_id)
                    )
                    await process_response(response)
            case "org_networktemplates":
                if action_type.value == "update":
                    response = (
                        mistapi.api.v1.orgs.networktemplates.updateOrgNetworkTemplate(
                            apisession,
                            org_id=str(org_id),
                            networktemplate_id=str(object_id),
                            body=payload,
                        )
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = (
                        mistapi.api.v1.orgs.networktemplates.createOrgNetworkTemplate(
                            apisession, org_id=str(org_id), body=payload
                        )
                    )
                    await process_response(response)
                else:
                    response = (
                        mistapi.api.v1.orgs.networktemplates.deleteOrgNetworkTemplate(
                            apisession,
                            org_id=str(org_id),
                            networktemplate_id=str(object_id),
                        )
                    )
                    await process_response(response)
            case "org_networks":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.networks.updateOrgNetwork(
                        apisession,
                        org_id=str(org_id),
                        network_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.orgs.networks.createOrgNetwork(
                        apisession, org_id=str(org_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.orgs.networks.deleteOrgNetwork(
                        apisession, org_id=str(org_id), network_id=str(object_id)
                    )
                    await process_response(response)
            case "org_psks":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.psks.updateOrgPsk(
                        apisession,
                        org_id=str(org_id),
                        psk_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.orgs.psks.createOrgPsk(
                        apisession, org_id=str(org_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.orgs.psks.deleteOrgPsk(
                        apisession, org_id=str(org_id), psk_id=str(object_id)
                    )
                    await process_response(response)
            case "org_rftemplates":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.rftemplates.updateOrgRfTemplate(
                        apisession,
                        org_id=str(org_id),
                        rftemplate_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.orgs.rftemplates.createOrgRfTemplate(
                        apisession, org_id=str(org_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.orgs.rftemplates.deleteOrgRfTemplate(
                        apisession, org_id=str(org_id), rftemplate_id=str(object_id)
                    )
                    await process_response(response)
            case "org_services":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.services.updateOrgService(
                        apisession,
                        org_id=str(org_id),
                        service_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.orgs.services.createOrgService(
                        apisession, org_id=str(org_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.orgs.services.deleteOrgService(
                        apisession, org_id=str(org_id), service_id=str(object_id)
                    )
                    await process_response(response)
            case "org_servicepolicies":
                if action_type.value == "update":
                    response = (
                        mistapi.api.v1.orgs.servicepolicies.updateOrgServicePolicy(
                            apisession,
                            org_id=str(org_id),
                            servicepolicy_id=str(object_id),
                            body=payload,
                        )
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = (
                        mistapi.api.v1.orgs.servicepolicies.createOrgServicePolicy(
                            apisession, org_id=str(org_id), body=payload
                        )
                    )
                    await process_response(response)
                else:
                    response = (
                        mistapi.api.v1.orgs.servicepolicies.deleteOrgServicePolicy(
                            apisession,
                            org_id=str(org_id),
                            servicepolicy_id=str(object_id),
                        )
                    )
                    await process_response(response)
            case "org_securityzones" | "org_zonepolicies":
                if object_type == Object_type.ORG_SECURITYZONES:
                    create_object = mistapi.api.v1.orgs.securityzones.createOrgSecurityZone
                    update_object = mistapi.api.v1.orgs.securityzones.updateOrgSecurityZone
                    delete_object = mistapi.api.v1.orgs.securityzones.deleteOrgSecurityZone
                else:
                    create_object = mistapi.api.v1.orgs.zonepolicies.createOrgZonePolicy
                    update_object = mistapi.api.v1.orgs.zonepolicies.updateOrgZonePolicy
                    delete_object = mistapi.api.v1.orgs.zonepolicies.deleteOrgZonePolicy
                if action_type == Action_type.CREATE:
                    response = create_object(apisession, str(org_id), payload)
                elif action_type == Action_type.UPDATE:
                    response = update_object(apisession, str(org_id), str(object_id), payload)
                else:
                    response = delete_object(apisession, str(org_id), str(object_id))
                await process_response(response)
            case "org_sitetemplates":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.sitetemplates.updateOrgSiteTemplate(
                        apisession,
                        org_id=str(org_id),
                        sitetemplate_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.orgs.sitetemplates.createOrgSiteTemplate(
                        apisession, org_id=str(org_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.orgs.sitetemplates.deleteOrgSiteTemplate(
                        apisession, org_id=str(org_id), sitetemplate_id=str(object_id)
                    )
                    await process_response(response)
            case "org_vpns":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.vpns.updateOrgVpn(
                        apisession,
                        org_id=str(org_id),
                        vpn_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.orgs.vpns.createOrgVpn(
                        apisession, org_id=str(org_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.orgs.vpns.deleteOrgVpn(
                        apisession, org_id=str(org_id), vpn_id=str(object_id)
                    )
                    await process_response(response)
            case "org_webhooks":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.webhooks.updateOrgWebhook(
                        apisession,
                        org_id=str(org_id),
                        webhook_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.orgs.webhooks.createOrgWebhook(
                        apisession, org_id=str(org_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.orgs.webhooks.deleteOrgWebhook(
                        apisession, org_id=str(org_id), webhook_id=str(object_id)
                    )
                    await process_response(response)
            case "org_wlantemplates":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.templates.updateOrgTemplate(
                        apisession,
                        org_id=str(org_id),
                        template_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.orgs.templates.createOrgTemplate(
                        apisession, org_id=str(org_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.orgs.templates.deleteOrgTemplate(
                        apisession, org_id=str(org_id), template_id=str(object_id)
                    )
                    await process_response(response)
            case "org_wxrules":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.wxrules.updateOrgWxRule(
                        apisession,
                        org_id=str(org_id),
                        wxrule_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.orgs.wxrules.createOrgWxRule(
                        apisession, org_id=str(org_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.orgs.wxrules.deleteOrgWxRule(
                        apisession, org_id=str(org_id), wxrule_id=str(object_id)
                    )
                    await process_response(response)
            case "org_wxtags":
                if action_type.value == "update":
                    response = mistapi.api.v1.orgs.wxtags.updateOrgWxTag(
                        apisession,
                        org_id=str(org_id),
                        wxtag_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.orgs.wxtags.createOrgWxTag(
                        apisession, org_id=str(org_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.orgs.wxtags.deleteOrgWxTag(
                        apisession, org_id=str(org_id), wxtag_id=str(object_id)
                    )
                    await process_response(response)

    except ToolError:
        raise
    except Exception as _exc:
        await handle_network_error(_exc)

    return response


async def _site_function(
    object_type: Object_type,
    action_type: Action_type,
    apisession: mistapi.APISession,
    site_id: UUID,
    object_id: UUID | None,
    payload: dict,
) -> APIResponse:
    try:
        match object_type.value:
            case "site_settings":
                if action_type.value == "update":
                    response = mistapi.api.v1.sites.setting.updateSiteSettings(
                        apisession,
                        site_id=str(site_id),
                        body=payload,
                    )
                    await process_response(response)
                else:
                    raise ToolError(
                        {
                            "status_code": 400,
                            "message": "Only 'update' action is supported for 'site_settings' object type.",
                        }
                    )
            case "site_devices":
                if action_type.value == "update":
                    response = mistapi.api.v1.sites.devices.updateSiteDevice(
                        apisession,
                        site_id=str(site_id),
                        device_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
            case "site_psks":
                if action_type.value == "update":
                    response = mistapi.api.v1.sites.psks.updateSitePsk(
                        apisession,
                        site_id=str(site_id),
                        psk_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.sites.psks.createSitePsk(
                        apisession, site_id=str(site_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.sites.psks.deleteSitePsk(
                        apisession, site_id=str(site_id), psk_id=str(object_id)
                    )
                    await process_response(response)
            case "site_webhooks":
                if action_type.value == "update":
                    response = mistapi.api.v1.sites.webhooks.updateSiteWebhook(
                        apisession,
                        site_id=str(site_id),
                        webhook_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.sites.webhooks.createSiteWebhook(
                        apisession, site_id=str(site_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.sites.webhooks.deleteSiteWebhook(
                        apisession, site_id=str(site_id), webhook_id=str(object_id)
                    )
                    await process_response(response)
            case "site_wlans":
                if action_type.value == "update":
                    response = mistapi.api.v1.sites.wlans.updateSiteWlan(
                        apisession,
                        site_id=str(site_id),
                        wlan_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.sites.wlans.createSiteWlan(
                        apisession, site_id=str(site_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.sites.wlans.deleteSiteWlan(
                        apisession, site_id=str(site_id), wlan_id=str(object_id)
                    )
                    await process_response(response)
            case "site_wxrules":
                if action_type.value == "update":
                    response = mistapi.api.v1.sites.wxrules.updateSiteWxRule(
                        apisession,
                        site_id=str(site_id),
                        wxrule_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.sites.wxrules.createSiteWxRule(
                        apisession, site_id=str(site_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.sites.wxrules.deleteSiteWxRule(
                        apisession, site_id=str(site_id), wxrule_id=str(object_id)
                    )
                    await process_response(response)
            case "site_wxtags":
                if action_type.value == "update":
                    response = mistapi.api.v1.sites.wxtags.updateSiteWxTag(
                        apisession,
                        site_id=str(site_id),
                        wxtag_id=str(object_id),
                        body=payload,
                    )
                    await process_response(response)
                elif action_type.value == "create":
                    response = mistapi.api.v1.sites.wxtags.createSiteWxTag(
                        apisession, site_id=str(site_id), body=payload
                    )
                    await process_response(response)
                else:
                    response = mistapi.api.v1.sites.wxtags.deleteSiteWxTag(
                        apisession, site_id=str(site_id), wxtag_id=str(object_id)
                    )
                    await process_response(response)

            case _:
                raise ToolError(
                    {
                        "status_code": 400,
                        "message": f"Invalid object_type: {object_type.value}. Valid values are: {[e.value for e in Object_type]}",
                    }
                )

    except ToolError:
        raise
    except Exception as _exc:
        await handle_network_error(_exc)

    return response

'''
