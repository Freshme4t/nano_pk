"""Time programs of the heater as text, for example "05:45-23:00" (Hargassner portal)."""
from functools import partial

from homeassistant.components.text import TextEntity

from .cloud import setup_cloud_entities
from .portal_parameters import PortalParameterEntity, editable_rows, text_to_times, times_to_text

MAX_RANGES = 2  # start and end 1 and 2 on the touch screen


class HargassnerTimes(PortalParameterEntity, TextEntity):

    _attr_icon = "mdi:clock-outline"
    _attr_native_max = 60

    @property
    def native_value(self):
        return times_to_text(self.row.get("times"))

    async def async_set_value(self, value):
        limit = self.row.get("limit")
        await self._write({"times": text_to_times(value, limit if isinstance(limit, int) and limit > 0 else MAX_RANGES)})


async def async_setup_entry(hass, entry, async_add_entities):
    setup_cloud_entities(hass, entry, async_add_entities, lambda cloud: [
        (pid, partial(HargassnerTimes, cloud, pid)) for pid, _ in editable_rows(cloud, "DAILY")])
