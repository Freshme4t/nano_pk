"""Adjustable values of the heater (Hargassner portal)."""
from functools import partial

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import EntityCategory

from .cloud import CloudParameterEntity, setup_cloud_entities
from .portal_parameters import PortalParameterEntity, editable_rows

# key (translation), widget, parameter, unit, min, max, step, icon, setting
# The limits are only used if the portal does not send any.
NUMBERS = [
    ("hot_water_target", "BOILER", "boiler_temperature_target", "°C", 10, 84, 1, "mdi:water-thermometer", False),
    ("pellet_stock", "HEATER", "fuel_stock", "kg", 0, 32000, 1, "mdi:silo", True),
    ("room_correction", "HEATING_CIRCUIT", "room_temperature_correction", "°C", -3, 3, 0.5, "mdi:thermometer-plus", False),
    ("room_heating", "HEATING_CIRCUIT", "room_temperature_heating", "°C", 14, 26, 0.5, "mdi:home-thermometer", True),
    ("room_reduction", "HEATING_CIRCUIT", "room_temperature_reduction", "°C", 8, 24, 0.5, "mdi:home-thermometer-outline", True),
    ("steepness", "HEATING_CIRCUIT", "steepness", None, 0.2, 3.5, 0.05, "mdi:slope-uphill", True),
    ("limit_heating", "HEATING_CIRCUIT", "deactivation_limit_heating", "°C", 0, 50, 1, "mdi:thermometer-off", True),
    ("limit_day", "HEATING_CIRCUIT", "deactivation_limit_reduction_day", "°C", -40, 50, 1, "mdi:thermometer-off", True),
    ("limit_night", "HEATING_CIRCUIT", "deactivation_limit_reduction_night", "°C", -40, 50, 1, "mdi:thermometer-off", True),
]


class HargassnerNumber(CloudParameterEntity, NumberEntity):

    _attr_mode = NumberMode.BOX

    def __init__(self, cloud, key, widget_type, number, parameter, unit, low, high, step, icon, setting):
        super().__init__(cloud, key, widget_type, number, parameter)
        self._defaults = {"min": low, "max": high, "step": step}
        self._attr_native_unit_of_measurement = unit
        self._attr_icon = icon
        self._attr_entity_category = EntityCategory.CONFIG if setting else None

    def _limit(self, name):
        try:
            return float((self.parameter or {})[name])
        except (KeyError, TypeError, ValueError):
            return float(self._defaults[name])

    @property
    def native_min_value(self):
        return self._limit("min")

    @property
    def native_max_value(self):
        return self._limit("max")

    @property
    def native_step(self):
        return self._limit("step") or float(self._defaults["step"])

    @property
    def native_value(self):
        try:
            return float((self.parameter or {}).get("value"))
        except (TypeError, ValueError):
            return None

    async def async_set_native_value(self, value):
        await self._write(int(value) if float(value).is_integer() else round(value, 2))


class HargassnerParameterNumber(PortalParameterEntity, NumberEntity):
    """A number of the parameter list."""

    _attr_mode = NumberMode.BOX
    _attr_icon = "mdi:tune"

    @property
    def native_unit_of_measurement(self):
        return self.row.get("unit") or None

    @property
    def native_min_value(self):
        return float(min(self.row["range"]))

    @property
    def native_max_value(self):
        return float(max(self.row["range"]))

    @property
    def native_step(self):
        return float(self.row.get("increment") or 1)

    @property
    def native_value(self):
        value = self.row.get("value")
        return float(value) if isinstance(value, (int, float)) else None

    async def async_set_native_value(self, value):
        low, step = self.native_min_value, self.native_step
        value = round(low + round((value - low) / step) * step, 3)  # only multiples of the step are accepted
        await self._write({"value": int(value) if value.is_integer() else value})


def _has_range(row):
    limits = row.get("range")
    return isinstance(limits, list) and len(limits) > 1 and all(isinstance(x, (int, float)) for x in limits)


def _build(cloud):
    for pid, row in editable_rows(cloud, "NUMERIC"):
        if _has_range(row):
            yield ("parameter", pid), partial(HargassnerParameterNumber, cloud, pid)
    for widget in cloud.data or []:
        for key, widget_type, parameter, *rest in NUMBERS:
            if widget.type.startswith(widget_type) and parameter in widget.parameters:
                yield (key, widget.number), partial(
                    HargassnerNumber, cloud, key, widget_type, widget.number, parameter, *rest)


async def async_setup_entry(hass, entry, async_add_entities):
    setup_cloud_entities(hass, entry, async_add_entities, _build)
