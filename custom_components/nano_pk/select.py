"""Operating modes of heater, heating circuits and solar operation (Hargassner portal)."""
from functools import partial

from homeassistant.components.select import SelectEntity

from .cloud import CloudParameterEntity, setup_cloud_entities

# key (translation), widget, parameter, icon
SELECTS = [
    ("heater_program", "HEATER", "program", "mdi:fire"),
    ("circuit_mode", "HEATING_CIRCUIT", "mode", "mdi:radiator"),
    ("bathroom_heating", "HEATING_CIRCUIT", "bathroom_heating", "mdi:shower"),
    ("solar_mode", "BUFFER", "solar_mode_active", "mdi:solar-power"),
]


class HargassnerSelect(CloudParameterEntity, SelectEntity):

    def __init__(self, cloud, key, widget_type, number, parameter, icon):
        super().__init__(cloud, key, widget_type, number, parameter)
        self._attr_icon = icon

    @property
    def _values(self):
        """Map the option names in Home Assistant to the values of the portal."""
        return {str(o).lower(): o for o in (self.parameter or {}).get("options") or []}

    @property
    def options(self):
        return list(self._values)

    @property
    def current_option(self):
        value = str((self.parameter or {}).get("value")).lower()
        return value if value in self._values else None

    async def async_select_option(self, option):
        await self._write(self._values[option])


def _build(cloud):
    for widget in cloud.data or []:
        for key, widget_type, parameter, icon in SELECTS:
            options = widget.parameters.get(parameter, {}).get("options")
            if widget.type.startswith(widget_type) and isinstance(options, list) and options:
                yield (key, widget.number), partial(
                    HargassnerSelect, cloud, key, widget_type, widget.number, parameter, icon)


async def async_setup_entry(hass, entry, async_add_entities):
    setup_cloud_entities(hass, entry, async_add_entities, _build)
