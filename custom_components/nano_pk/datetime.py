"""Points in time that can be set on the heater (Hargassner portal)."""
from functools import partial

from homeassistant.components.datetime import DateTimeEntity
from homeassistant.util import dt as dt_util

from .cloud import setup_cloud_entities
from .portal_parameters import PortalParameterEntity, editable_rows


class HargassnerDateTime(PortalParameterEntity, DateTimeEntity):

    _attr_icon = "mdi:calendar-clock"

    @property
    def native_value(self):
        value = dt_util.parse_datetime(str(self.row.get("value")))
        if value is not None and value.tzinfo is None:  # the heater uses local time
            value = value.replace(tzinfo=dt_util.get_default_time_zone())
        return value

    async def async_set_value(self, value):
        local = dt_util.as_local(value).replace(tzinfo=None, second=0, microsecond=0)
        await self._write({"value": local.isoformat(timespec="seconds")})


async def async_setup_entry(hass, entry, async_add_entities):
    setup_cloud_entities(hass, entry, async_add_entities, lambda cloud: [
        (pid, partial(HargassnerDateTime, cloud, pid)) for pid, _ in editable_rows(cloud, "TIME")])
