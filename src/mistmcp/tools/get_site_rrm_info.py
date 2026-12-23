"""
--------------------------------------------------------------------------------
-------------------------------- Mist MCP SERVER -------------------------------

    Written by: Thomas Munzer (tmunzer@juniper.net)
    Github    : https://github.com/tmunzer/mistmcp

    This package is licensed under the MIT License.

--------------------------------------------------------------------------------
"""

import mistapi
from fastmcp import Context
from fastmcp.exceptions import ToolError
from mistmcp.request_processor import get_apisession
from mistmcp.response_processor import process_response, handle_network_error
from mistmcp.response_formatter import format_response
from mistmcp.server import mcp
from mistmcp.logger import logger

from pydantic import Field
from typing import Annotated
from uuid import UUID
from enum import Enum


class Rrm_info_type(Enum):
    CHANNEL_SCORES = "channel_scores"
    CURRENT_CHANNEL_PLANNING = "current_channel_planning"
    CURRENT_RRM_CONSIDERATIONS = "current_rrm_considerations"
    CURRENT_RRM_NEIGHBORS = "current_rrm_neighbors"
    EVENTS = "events"


class Band(Enum):
    B24 = "24"
    B5 = "5"
    B5_DEDICATED = "5-dedicated"
    B5_SELECTABLE = "5-selectable"
    B6 = "6"
    B6_DEDICATED = "6-dedicated"
    B6_SELECTABLE = "6-selectable"


@mcp.tool(
    name="mist_get_site_rrm_info",
    description="""Retrieve Radio Resource Management (RRM) information for a site. Use current_channel_planning to get the current channel plan, current_rrm_considerations to get RRM considerations for a specific device and band, current_rrm_neighbors to list current RRM neighbor APs for a band, or events to list RRM change events over a time range.""",
    tags={"sites_rrm"},
    annotations={
        "title": "Get site rrm info",
        "readOnlyHint": True,
        "destructiveHint": False,
        "openWorldHint": True,
        "idempotentHint": True,
    },
)
async def get_site_rrm_info(
    site_id: Annotated[UUID, Field(description="""Site ID""")],
    rrm_info_type: Annotated[
        Rrm_info_type,
        Field(
            description="""Type of RRM information to retrieve: current_channel_planning returns the current channel plan for the site; current_rrm_considerations returns per-AP RRM considerations (requires device_id and band); current_rrm_neighbors lists current RRM neighbor APs for a band (requires band); events lists RRM change events for a band over a time range (requires band)"""
        ),
    ],
    device_id: Annotated[
        UUID,
        Field(
            description="""ID of the AP to retrieve RRM considerations for. Required when rrm_info_type is current_rrm_considerations""",
            default=None,
        ),
    ],
    band: Annotated[
        Band,
        Field(
            description="""802.11 band. Required when rrm_info_type is channel_scores, current_rrm_considerations, current_rrm_neighbors or events""",
            default=None,
        ),
    ],
    start: Annotated[
        int, Field(description="""Start of time range (epoch seconds)""", default=None)
    ],
    end: Annotated[
        int, Field(description="""End of time range (epoch seconds)""", default=None)
    ],
    duration: Annotated[
        str,
        Field(
            description="""Time range duration (e.g. 1d, 1h, 10m). Only applicable when rrm_info_type is events""",
            default=None,
        ),
    ],
    limit: Annotated[
        int,
        Field(
            description="""Max number of results per page (Mist defaults to 100). Only applicable when rrm_info_type is events""",
            default=None,
        ),
    ],
    page: Annotated[
        int,
        Field(
            description="""Page number for pagination (Mist defaults to 1). Only applicable when rrm_info_type is events""",
            default=None,
        ),
    ],
) -> dict | list | str:
    """Retrieve Radio Resource Management (RRM) information for a site. Use current_channel_planning to get the current channel plan, current_rrm_considerations to get RRM considerations for a specific device and band, current_rrm_neighbors to list current RRM neighbor APs for a band, or events to list RRM change events over a time range."""

    logger.debug("Tool get_site_rrm_info called")
    logger.debug(
        "Input Parameters: site_id: %s, rrm_info_type: %s, device_id: %s, band: %s, start: %s, end: %s, duration: %s, limit: %s, page: %s",
        site_id,
        rrm_info_type,
        device_id,
        band,
        start,
        end,
        duration,
        limit,
        page,
    )

    apisession, response_format = await get_apisession()

    try:
        object_type = rrm_info_type

        if object_type.value == "current_rrm_considerations":
            if not device_id:
                raise ToolError(
                    {
                        "status_code": 400,
                        "message": '`device_id` parameter is required when `rrm_info_type` is "current_rrm_considerations".',
                    }
                )

        if object_type.value == "current_rrm_considerations":
            if not band:
                raise ToolError(
                    {
                        "status_code": 400,
                        "message": '`band` parameter is required when `rrm_info_type` is "current_rrm_considerations".',
                    }
                )

        if object_type.value == "current_rrm_neighbors":
            if not band:
                raise ToolError(
                    {
                        "status_code": 400,
                        "message": '`band` parameter is required when `rrm_info_type` is "current_rrm_neighbors".',
                    }
                )

        if object_type.value == "channel_scores":
            if not band:
                raise ToolError(
                    {
                        "status_code": 400,
                        "message": '`band` parameter is required when `rrm_info_type` is "channel_scores".',
                    }
                )

        if object_type.value == "events":
            if not band:
                raise ToolError(
                    {
                        "status_code": 400,
                        "message": '`band` parameter is required when `rrm_info_type` is "events".',
                    }
                )

        if duration and rrm_info_type.value not in ["events"]:
            raise ToolError(
                {
                    "status_code": 400,
                    "message": '`duration` parameter can only be used when `rrm_info_type` is "events".',
                }
            )

        if limit and rrm_info_type.value not in ["events"]:
            raise ToolError(
                {
                    "status_code": 400,
                    "message": '`limit` parameter can only be used when `rrm_info_type` is "events".',
                }
            )

        if page and rrm_info_type.value not in ["events"]:
            raise ToolError(
                {
                    "status_code": 400,
                    "message": '`page` parameter can only be used when `rrm_info_type` is "events".',
                }
            )

        match object_type.value:
            case "channel_scores":
                response = mistapi.api.v1.sites.rrm.getSiteChannelScores(
                    apisession,
                    site_id=str(site_id),
                    band=str(band.value),
                    start=str(start) if start else None,
                    end=str(end) if end else None,
                )
                await process_response(response)
            case "current_channel_planning":
                response = mistapi.api.v1.sites.rrm.getSiteCurrentChannelPlanning(
                    apisession, site_id=str(site_id)
                )
                await process_response(response)
            case "current_rrm_considerations":
                response = mistapi.api.v1.sites.rrm.getSiteCurrentRrmConsiderations(
                    apisession,
                    site_id=str(site_id),
                    device_id=str(device_id),
                    band=str(band.value),
                )
                await process_response(response)
            case "current_rrm_neighbors":
                response = mistapi.api.v1.sites.rrm.listSiteCurrentRrmNeighbors(
                    apisession, site_id=str(site_id), band=str(band.value)
                )
                await process_response(response)
            case "events":
                response = mistapi.api.v1.sites.rrm.listSiteRrmEvents(
                    apisession,
                    site_id=str(site_id),
                    band=str(band.value),
                    start=str(start) if start else None,
                    end=str(end) if end else None,
                    duration=duration if duration else None,
                    limit=limit,
                    page=page,
                )
                await process_response(response)

            case _:
                raise ToolError(
                    {
                        "status_code": 400,
                        "message": f"Invalid object_type: {object_type.value}. Valid values are: {[e.value for e in Rrm_info_type]}",
                    }
                )

    except ToolError:
        raise
    except Exception as _exc:
        await handle_network_error(_exc)

    return format_response(response, response_format)
