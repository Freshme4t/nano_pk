"""Optional control of the heater through the Hargassner web portal.

The local port of the heater is read-only, so changes have to go through
web.hargassner.at. Nothing in this module runs unless portal credentials were
entered in the options of the integration.
"""
import logging
import time
from datetime import datetime, timedelta, timezone

import aiohttp

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

API_URL = "https://web.hargassner.at/api"
# Identifies the web app, not the user. The portal sends both values to every visitor.
WEB_CLIENT_ID = "1"
WEB_CLIENT_SECRET = "aSYsAYj7Gsl5v9tPEDdS1hhXTUezgJk1NhOZ1bHR"
HEADERS = {"Branding": "BRANDING_HARGASSNER", "User-Agent": "nano_pk (+https://github.com/Freshme4t/nano_pk)"}
TIMEOUT = 25
UPDATE_INTERVAL = timedelta(minutes=5)  # same as the portal itself
REFRESH_AFTER_WRITE = 20  # seconds until the heater has reported the change
PARAMETER_INTERVAL = 1800  # seconds between two readings of the parameter list


class CloudError(HomeAssistantError):
    """The portal cannot be reached or refused a request."""


class CloudAuthError(CloudError):
    """The portal rejected email or password."""


class CloudClient:
    """Minimal client for the API used by the Hargassner web portal."""

    def __init__(self, session, email, password, installation=None):
        self._session = session
        self._email = email
        self._password = password
        self.installation = installation
        self._token = None
        self._token_expires = 0.0

    async def _send(self, method, path, body=None, auth=True, etag=None):
        """Send one request, return (status, decoded JSON or None, ETag or None)."""
        if not path.startswith("/"):
            raise CloudError("Unexpected address from the Hargassner portal")
        headers = dict(HEADERS)
        if auth:
            headers["Authorization"] = f"Bearer {self._token}"
        if etag:
            headers["If-Match"] = etag
        try:
            async with self._session.request(
                method, API_URL + path, json=body, headers=headers, timeout=aiohttp.ClientTimeout(total=TIMEOUT)
            ) as response:
                if 200 <= response.status < 300 and response.status != 204 and method != "PATCH":
                    try:
                        return response.status, await response.json(content_type=None), response.headers.get("ETag")
                    except ValueError:
                        pass
                return response.status, None, None
        except (aiohttp.ClientError, TimeoutError) as err:
            raise CloudError(f"Hargassner portal not reachable ({type(err).__name__})") from err

    async def login(self):
        status, body, _ = await self._send("POST", "/auth/login", {
            "email": self._email, "password": self._password,
            "client_id": WEB_CLIENT_ID, "client_secret": WEB_CLIENT_SECRET,
        }, auth=False)
        if status in (400, 401, 403, 422):
            raise CloudAuthError("The Hargassner portal rejected the login")
        body = body if isinstance(body, dict) else {}
        if isinstance(body.get("data"), dict):
            body = body["data"]
        if not body.get("access_token"):
            raise CloudError(f"Login at the Hargassner portal failed (status {status})")
        self._token = body["access_token"]
        self._token_expires = time.monotonic() + max(60, int(body.get("expires_in") or 1800) - 300)

    async def request(self, method, path, body=None, etag=None):
        """Send an authenticated request and return the decoded answer."""
        return (await self.request_with_etag(method, path, body, etag))[0]

    async def request_with_etag(self, method, path, body=None, etag=None):
        """Same as request, but return (answer, ETag); log in first if needed."""
        fresh = False
        if self._token is None or time.monotonic() >= self._token_expires:
            await self.login()
            fresh = True
        status, result, new_etag = await self._send(method, path, body, etag=etag)
        if status == 401 and not fresh:
            await self.login()
            status, result, new_etag = await self._send(method, path, body, etag=etag)
        if status == 412:
            raise CloudError("The setting was changed at the same time. Please try again")
        if not 200 <= status < 300:
            raise CloudError(f"The Hargassner portal refused the request (status {status})")
        return result, new_etag

    async def installations(self):
        """Return {id: name} of all heaters of the account."""
        result = await self.request("GET", "/installations?sort=name&pageSize=36&page=1")
        items = result.get("data") if isinstance(result, dict) else None
        return {str(i["id"]): str(i.get("name") or i["id"]) for i in items or [] if isinstance(i, dict) and i.get("id")}

    async def widgets(self):
        result = await self.request("GET", f"/installations/{self.installation}/widgets")
        if not isinstance(result, dict) or not isinstance(result.get("data"), list):
            raise CloudError("Unexpected answer from the Hargassner portal")
        return result

    async def devices(self):
        """Return the ids of the controllers of this installation."""
        result = _dict(await self.request("GET", f"/installations/{self.installation}?with=devices"))
        result = _dict(result.get("data")) or result
        return [str(d["id"]) for d in result.get("devices") or [] if isinstance(d, dict) and d.get("id")]

    async def parameters(self, device):
        """Return the customer parameters as {id: row}."""
        rows = {}
        for page in range(1, 11):
            result = _dict(await self.request(
                "GET", f"/devices/{device}/parameters?filterLevel=customer&page={page}&per_page=100"))
            data = result.get("data")
            if not isinstance(data, list) or not data:
                break
            rows.update({str(r["id"]).lower(): r for r in data if isinstance(r, dict) and r.get("id") is not None})
            if page >= (_dict(result.get("meta")).get("last_page") or 1):
                break
        return rows


class CloudWidget:
    """One tile of the portal (heater, buffer, heating circuit, hot water, ...)."""

    def __init__(self, raw):
        self.type = str(raw.get("widget") or "")
        self.number = str(raw.get("number") or 1)
        # Some parameters are plain values instead of objects. Only objects with an address can be changed.
        self.parameters = {
            k: dict(v) for k, v in _dict(raw.get("parameters")).items() if isinstance(v, dict) and v.get("resource")
        }
        self.actions = {
            k: v["resource"] for k, v in _dict(raw.get("actions")).items() if isinstance(v, dict) and v.get("resource")
        }


def _dict(value):
    return value if isinstance(value, dict) else {}  # the portal sends [] for "empty"


class CloudCoordinator(DataUpdateCoordinator):
    """Reads the portal every few minutes. Independent of the local connection."""

    def __init__(self, hass, entry, client, device_info):
        super().__init__(hass, _LOGGER, config_entry=entry, name="Hargassner portal", update_interval=UPDATE_INTERVAL)
        self.client = client
        self.device_info = device_info
        self.id_base = entry.data["unique_id"] + "_cloud_"
        self.online = False
        self.last_sync = None
        self._cancel_refresh = None
        self.german = entry.data["language"] == "DE"
        self.parameters = {}
        self.parameter_error = None
        self._device = None
        self._parameters_due = 0.0

    async def _async_update_parameters(self):
        """Read the parameter list now and then. The other entities work without it."""
        if time.monotonic() < self._parameters_due:
            return
        self._parameters_due = time.monotonic() + PARAMETER_INTERVAL
        try:
            if self._device is None:
                # One controller is the normal case. With several, the first one is the leading heater.
                devices = await self.client.devices()
                if not devices:
                    raise CloudError("The portal does not list a controller")
                self._device = devices[0]
            self.parameters = await self.client.parameters(self._device)
            self.parameter_error = None
        except CloudAuthError:
            raise
        except CloudError as err:
            if self.parameter_error is None:
                _LOGGER.warning("The parameter list of the Hargassner portal cannot be read: %s", err)
            self.parameter_error = str(err)

    async def write_parameter(self, pid, values):
        """Change an entry of the parameter list."""
        row = self.parameters.get(pid)
        if row is None:
            raise HomeAssistantError("The Hargassner portal does not offer this setting at the moment")
        path = f"/devices/{self._device}/parameters/{row['id']}"
        # The portal expects the current revision, so that parallel changes are not overwritten.
        detail, etag = await self.client.request_with_etag("GET", path)
        detail = _dict(_dict(detail).get("data"))
        if detail.get("type") != row.get("type"):
            raise CloudError("Unexpected answer from the Hargassner portal")
        await self.client.request("PATCH", path, values, etag)
        row.update(values)
        self.async_update_listeners()
        self._parameters_due = 0.0
        self.refresh_soon()

    async def _async_update_data(self):
        try:
            raw = await self.client.widgets()
            await self._async_update_parameters()
        except CloudAuthError as err:
            # Do not lock the account by trying a wrong password again and again
            self.update_interval = None
            raise UpdateFailed(f"{err}. Check email and password in the options of the integration.") from err
        except CloudError as err:
            raise UpdateFailed(str(err)) from err
        self.online = bool(_dict(raw.get("meta")).get("online_state", True))
        self.last_sync = datetime.now(timezone.utc)
        return [CloudWidget(w) for w in raw["data"] if isinstance(w, dict)]

    def find(self, widget_type, number):
        for widget in self.data or []:
            if widget.type.startswith(widget_type) and widget.number == number:
                return widget
        return None

    async def write(self, widget_type, number, key, value):
        """Change a parameter of the heater."""
        widget = self.find(widget_type, number)
        parameter = widget.parameters.get(key) if widget else None
        if parameter is None:
            raise HomeAssistantError("The Hargassner portal does not offer this setting at the moment")
        await self.client.request("PATCH", parameter["resource"], {"value": value})
        parameter["value"] = value
        self.async_update_listeners()
        self.refresh_soon()

    async def press(self, resource):
        await self.client.request("POST", resource)
        self.refresh_soon()

    @callback
    def refresh_soon(self):
        """Read the portal again once the heater had time to report the change."""
        self.cancel_refresh()

        async def _refresh(_now):
            self._cancel_refresh = None
            await self.async_refresh()

        self._cancel_refresh = async_call_later(self.hass, REFRESH_AFTER_WRITE, _refresh)

    @callback
    def cancel_refresh(self):
        if self._cancel_refresh:
            self._cancel_refresh()
            self._cancel_refresh = None


class CloudEntity(CoordinatorEntity):
    """Base of all entities that use the portal."""

    _attr_has_entity_name = True

    def __init__(self, cloud, key):
        super().__init__(cloud)
        if key:
            self._attr_translation_key = key
            self._attr_unique_id = cloud.id_base + key
        self._attr_device_info = cloud.device_info


class CloudParameterEntity(CloudEntity):
    """An entity that shows and changes one parameter."""

    def __init__(self, cloud, key, widget_type, number, parameter):
        super().__init__(cloud, key)
        self._attr_unique_id = f"{cloud.id_base}{key}_{number}"
        self._attr_translation_placeholders = {"number": number}
        self._where = (widget_type, number, parameter)

    @property
    def parameter(self):
        widget_type, number, key = self._where
        widget = self.coordinator.find(widget_type, number)
        return widget.parameters.get(key) if widget else None

    @property
    def available(self):
        return super().available and self.coordinator.online and self.parameter is not None

    async def _write(self, value):
        await self.coordinator.write(*self._where, value)


def setup_cloud_entities(hass, entry, async_add_entities, build):
    """Add the entities the portal offers, also if it is only reachable later.

    build(coordinator) yields (unique key, function that creates the entity).
    """
    cloud = hass.data[DOMAIN][entry.entry_id].cloud
    if cloud is None:
        return
    known = set()

    @callback
    def add_new():
        new = []
        for key, create in build(cloud):
            if key not in known:
                known.add(key)
                new.append(create())
        if new:
            async_add_entities(new)

    add_new()
    entry.async_on_unload(cloud.async_add_listener(add_new))
