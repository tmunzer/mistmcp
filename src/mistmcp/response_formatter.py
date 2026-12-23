"""
--------------------------------------------------------------------------------
-------------------------------- Mist MCP SERVER -------------------------------

    Written by: Thomas Munzer (tmunzer@juniper.net)
    Github    : https://github.com/tmunzer/mistmcp

    This package is licensed under the MIT License.

--------------------------------------------------------------------------------
"""

import json
import re
from collections.abc import Callable
from urllib.parse import parse_qs, parse_qsl, urlencode, urlparse

from fastmcp.exceptions import ToolError
from mistapi.__api_response import APIResponse

from mistmcp.logger import logger


def summarize_items(items: list, key: str = "name") -> list:
    """Reduce list entries to ``{key, id}``, dropping entries without ``key``."""
    return [
        {key: item.get(key), "id": item.get("id")}
        for item in items
        if isinstance(item, dict) and item.get(key)
    ]


def add_inventory_device_ids(items: list) -> list:
    """Add the device ID derived from the device (or virtual chassis) MAC."""
    for device in items:
        if isinstance(device, dict) and (
            mac := device.get("vc_mac") or device.get("mac")
        ):
            device["device_id"] = f"00000000-0000-0000-1000-{mac}"
    return items


# Pages fetched through ``mist_get_next_page`` must keep the shape returned by
# the tool that produced the ``next`` URL. Matching on the URL path keeps this
# stateless across server processes.
_NAME_SUMMARY_COLLECTIONS = {
    "orgs": (
        "aamwprofiles|alarmtemplates|avprofiles|deviceprofiles|evpn_topologies|"
        "gatewaytemplates|idpprofiles|mxclusters|mxedges|mxtunnels|"
        "networktemplates|rftemplates|securityzones|servicepolicies|services|"
        "sites|sitetemplates|templates|webhooks|zonepolicies"
    ),
    "sites": "evpn_topologies|maps|mxedges|webhooks",
}
_INVENTORY_SEARCH_PATH = re.compile(r"^/api/v1/orgs/[^/]+/inventory/search$")
_PAGE_FORMATTERS: tuple[tuple[re.Pattern, Callable[[list], list]], ...] = (
    (_INVENTORY_SEARCH_PATH, add_inventory_device_ids),
    (
        re.compile(r"^/api/v1/(?:orgs|sites)/[^/]+/wlans$"),
        lambda items: summarize_items(items, "ssid"),
    ),
    *(
        (re.compile(rf"^/api/v1/{scope}/[^/]+/(?:{names})$"), summarize_items)
        for scope, names in _NAME_SUMMARY_COLLECTIONS.items()
    ),
)
_CONFIG_HISTORY_PATH = re.compile(
    r"^/api/v1/sites/[^/]+/devices/(?:config_history|last_config)/search$"
)


def apply_page_formatter(url: str, response: APIResponse) -> None:
    """Apply the originating tool's item formatting to a page fetched from ``url``."""
    path = urlparse(url).path.rstrip("/")
    for pattern, formatter in _PAGE_FORMATTERS:
        if not pattern.match(path):
            continue
        if isinstance(response.data, list):
            response.data = formatter(response.data)
        elif isinstance(response.data, dict) and isinstance(
            response.data.get("results"), list
        ):
            response.data["results"] = formatter(response.data["results"])
        return


def _validate_config_history_mac(response: APIResponse) -> None:
    # Use the SDK's full request URL so initial and cursor pages get the same check.
    url = urlparse(response.url)
    if not _CONFIG_HISTORY_PATH.fullmatch(url.path):
        return
    query = parse_qs(url.query)
    device_type = (query.get("type") or query.get("device_type") or ["ap"])[0]
    # History is filtered with `<type>=<mac>`; last_configs uses `mac`.
    if not (mac := query.get("mac") or query.get(device_type)):
        return

    def normalize(value: str) -> str:
        return value.replace(":", "").replace("-", "").lower()

    expected = normalize(mac[0])
    results = response.data.get("results") if isinstance(response.data, dict) else None
    if isinstance(results, list):
        for record in results:
            if not isinstance(record, dict):
                break
            record_mac = record.get("mac") or record.get(device_type)
            if not isinstance(record_mac, str) or normalize(record_mac) != expected:
                break
        else:
            return

    message = (
        "Mist returned config history that does not match the requested MAC "
        "or could not be verified. No records were returned."
    )
    logger.warning(message)
    raise ToolError({"status_code": 502, "message": message})


def _get_total(response: APIResponse) -> int | None:
    """Extract total entries count from an API response if available.

    The total count of entries in a paginated list response can be provided by
    Mist in two ways:
    - In the response body under the "total" key (common in list endpoints)
    - In the "X-Page-Total" response header (common in search endpoints)

    This function checks both places and returns the total count as an integer
    if found, or None if not available.
    """
    total = None
    if response.headers and "X-Page-Total" in response.headers:
        try:
            total = int(response.headers["X-Page-Total"])
        except ValueError:
            pass
    elif isinstance(response.data, dict) and "total" in response.data:
        try:
            total = int(response.data["total"])
        except (ValueError, TypeError):
            pass
    return total


def format_response_data(response: APIResponse) -> dict | list:
    """Extract data from an API response and inject ``_next`` pagination URL if present.

    Both Mist pagination mechanisms are handled transparently by the mistapi
    library which always exposes the next-page URL through ``response.next``:
    - Cursor-based (search endpoints): ``response.data["next"]`` URL
    - Header-based (list endpoints): synthesized from ``X-Page-*`` headers

    Returns a plain ``dict`` or ``list``.  If ``response.next`` is set the
    return value is enriched with a ``"_next"`` key so the caller can pass
    that URL to ``getNextPage`` to fetch the subsequent page.
    """
    total = _get_total(response)

    data = response.data

    if response.next:
        if isinstance(data, list):
            data = {"results": data, "next": response.next, "has_more": True}
            if total is not None:
                data["total"] = int(total)
        elif isinstance(data, dict):
            data = dict(data)
            data["next"] = response.next
            data["has_more"] = True
            if total is not None and "total" not in data:
                data["total"] = int(total)
    else:
        if isinstance(data, dict):
            data = dict(data)
            data["has_more"] = False

    return data


def _pin_inventory_window(response: APIResponse, data: dict | list) -> None:
    """Keep the inventory search ``start``/``end`` window fixed across pages.

    Mist returns a fresh ``now-1h..now`` window on every inventory page (and in
    its ``next`` URL). Reuse the window of the request when it has one (later
    pages), otherwise the window of the first response.
    """
    url = urlparse(response.url or "")
    if not isinstance(data, dict) or not _INVENTORY_SEARCH_PATH.fullmatch(
        url.path.rstrip("/")
    ):
        return
    query = parse_qs(url.query)
    window = {
        key: (query[key][0] if key in query else data.get(key))
        for key in ("start", "end")
    }
    if any(value is None for value in window.values()):
        return
    for key, value in window.items():
        if key in data:
            data[key] = _to_number(value)
    if isinstance(data.get("next"), str):
        next_url = urlparse(data["next"])
        next_query = [
            (key, str(window[key]) if key in window else value)
            for key, value in parse_qsl(next_url.query)
        ]
        data["next"] = next_url._replace(query=urlencode(next_query)).geturl()


def _to_number(value: object) -> object:
    if isinstance(value, str):
        try:
            return float(value) if "." in value else int(value)
        except ValueError:
            return value
    return value


def format_response(
    response: APIResponse | dict | list, response_format: str
) -> dict | list | str:
    """Format an API response with pagination metadata and optional string serialisation.

    Combines :func:`format_response_data` (pagination injection) with the
    ``response_format`` preference coming from :func:`get_apisession`.
    """
    if isinstance(response, APIResponse):
        _validate_config_history_mac(response)
        logger.debug("Formatting API response with pagination metadata")
        data = format_response_data(response)
        _pin_inventory_window(response, data)
    else:
        data = response
    if response_format == "string":
        logger.debug("Serializing response data to JSON string")
        return json.dumps(data)
    logger.debug("Returning response data as dict/list")
    return data
