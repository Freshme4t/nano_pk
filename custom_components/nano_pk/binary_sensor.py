"""Binary sensors of the curated parameter set (pumps, pellet suction, solar release)."""
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_LANG, CONF_LANG_DE, CONF_PARAMS, CONF_PARAMS_NANO2, DOMAIN
from .profiles import NANO2_BINARY_SENSORS


class HargassnerBinarySensor(CoordinatorEntity, BinarySensorEntity):
    """One status bit of the boiler."""

    _attr_has_entity_name = True

    def __init__(self, bridge, name, paramName, icon, deviceClass):
        super().__init__(bridge)
        self._paramName = paramName
        self._attr_name = name
        self._attr_icon = icon
        self._attr_device_class = BinarySensorDeviceClass(deviceClass) if deviceClass else None
        self._attr_unique_id = bridge.getUniqueIdBase() + paramName
        self._attr_device_info = {"identifiers": {(DOMAIN, bridge.getUniqueIdBase())}}

    @property
    def available(self):
        return super().available and self.coordinator.is_connected

    @property
    def is_on(self):
        value = self.coordinator.getValue(self._paramName)
        return None if value is None else value == "True"


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up binary sensors; only the curated parameter set has any."""
    if entry.data[CONF_PARAMS] != CONF_PARAMS_NANO2:
        return
    bridge = hass.data[DOMAIN][entry.entry_id]
    german = entry.data[CONF_LANG] == CONF_LANG_DE
    async_add_entities(
        HargassnerBinarySensor(bridge, name_de if german else name_en, key, icon, device_class)
        for key, name_en, name_de, icon, device_class in NANO2_BINARY_SENSORS
        if key in bridge.parameters()
    )
