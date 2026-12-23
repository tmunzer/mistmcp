"""
--------------------------------------------------------------------------------
-------------------------------- Mist MCP SERVER -------------------------------

    Written by: Thomas Munzer (tmunzer@juniper.net)
    Github    : https://github.com/tmunzer/mistmcp

    This package is licensed under the MIT License.

--------------------------------------------------------------------------------
"""

import mistapi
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


class Object_type(Enum):
    SITE = "site"
    CLIENT = "client"
    AP = "ap"
    GATEWAY = "gateway"
    MXEDGE = "mxedge"
    SWITCH = "switch"


@mcp.tool(
    name="mist_get_insight_metrics",
    description="""Get insight metrics for a given object""",
    tags={"sites_insights"},
    annotations={
        "title": "Get insight metrics",
        "readOnlyHint": True,
        "destructiveHint": False,
        "openWorldHint": True,
        "idempotentHint": True,
    },
)
async def get_insight_metrics(
    site_id: Annotated[UUID, Field(description="""Site ID""")],
    object_type: Annotated[
        Object_type, Field(description="""Type of object to retrieve metrics for""")
    ],
    metric: Annotated[
        str,
        Field(
            description="""Name of the metric to retrieve. Use the tool`mist_get_constants` with `object_type=insight_metrics` to see available metrics"""
        ),
    ],
    mac: Annotated[
        str,
        Field(
            description="""MAC address of the client or device to retrieve metrics for. Required if object_type is 'client', 'ap', 'mxedge' or 'switch'""",
            default=None,
        ),
    ],
    device_id: Annotated[
        UUID,
        Field(
            description="""ID of the gateway device to retrieve metrics for. Required if object_type is 'gateway'""",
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
        Field(description="""Time range duration (e.g. 1d, 1h, 10m)""", default=None),
    ],
    interval: Annotated[
        str, Field(description="""Aggregation interval (e.g. 1h, 1d)""", default=None)
    ],
    page: Annotated[
        int, Field(description="""Page number for pagination""", default=None)
    ],
    limit: Annotated[
        int, Field(description="""Max number of results per page""", default=20)
    ] = 20,
) -> dict | list | str:
    """Get insight metrics for a given object"""

    logger.debug("Tool get_insight_metrics called")
    logger.debug(
        "Input Parameters: site_id: %s, object_type: %s, metric: %s, mac: %s, device_id: %s, start: %s, end: %s, duration: %s, interval: %s, page: %s, limit: %s",
        site_id,
        object_type,
        metric,
        mac,
        device_id,
        start,
        end,
        duration,
        interval,
        page,
        limit,
    )

    apisession, response_format = await get_apisession()

    try:
        match object_type.value:
            case "site":
                response = mistapi.api.v1.sites.insights.getSiteInsightMetricsForSite(
                    apisession,
                    site_id=str(site_id),
                    metrics=metric,
                    start=str(start) if start is not None else None,
                    end=str(end) if end is not None else None,
                    duration=duration,
                    interval=interval,
                    limit=limit,
                    page=page,
                )
                await process_response(response)
            case "client":
                response = apisession.mist_get(
                    f"/api/v1/sites/{site_id}/insights/client/{mac}/stats",
                    query={
                        k: str(v)
                        for k, v in {
                            "metrics": metric,
                            "start": start,
                            "end": end,
                            "duration": duration,
                            "interval": interval,
                            "limit": limit,
                            "page": page,
                        }.items()
                        if v is not None
                    },
                )
                await process_response(response)
            case "ap":
                response = mistapi.api.v1.sites.insights.getSiteInsightMetricsForDevice(
                    apisession,
                    site_id=str(site_id),
                    device_mac=str(mac),
                    metric=str(metric),
                    start=str(start) if start else None,
                    end=str(end) if end else None,
                    duration=str(duration) if duration else None,
                    interval=str(interval) if interval else None,
                    limit=limit,
                    page=page,
                )
                await process_response(response)
            case "gateway":
                response = (
                    mistapi.api.v1.sites.insights.getSiteInsightMetricsForGateway(
                        apisession,
                        site_id=str(site_id),
                        device_id=str(device_id),
                        metrics=str(metric),
                        start=str(start) if start else None,
                        end=str(end) if end else None,
                        duration=str(duration) if duration else None,
                        interval=str(interval) if interval else None,
                        limit=limit,
                        page=page,
                    )
                )
                await process_response(response)
            case "mxedge":
                response = mistapi.api.v1.sites.insights.getSiteInsightMetricsForMxEdge(
                    apisession,
                    site_id=str(site_id),
                    device_mac=str(mac),
                    metric=str(metric),
                    start=str(start) if start else None,
                    end=str(end) if end else None,
                    duration=str(duration) if duration else None,
                    interval=str(interval) if interval else None,
                    limit=limit,
                    page=page,
                )
                await process_response(response)
            case "switch":
                response = mistapi.api.v1.sites.insights.getSiteInsightMetricsForSwitch(
                    apisession,
                    site_id=str(site_id),
                    device_mac=str(mac),
                    metric=str(metric),
                    start=str(start) if start else None,
                    end=str(end) if end else None,
                    duration=str(duration) if duration else None,
                    interval=str(interval) if interval else None,
                    limit=limit,
                    page=page,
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

    return format_response(response, response_format)
