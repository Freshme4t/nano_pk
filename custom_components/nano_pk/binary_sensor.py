"""Binary sensors of the curated parameter set (pumps, pellet suction, solar release)."""
from functools import partial

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .cloud import CloudEntity, setup_cloud_entities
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


class HargassnerPortalSensor(CloudEntity, BinarySensorEntity):
    """Shows if the portal can be reached and the heater is connected to it."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self):
        return True

    @property
    def is_on(self):
        return self.coordinator.last_update_success and self.coordinator.online


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up binary sensors; the status bits belong to the curated parameter set."""
    setup_cloud_entities(hass, entry, async_add_entities, lambda cloud: [
        ("portal", partial(HargassnerPortalSensor, cloud, "portal"))])
    if entry.data[CONF_PARAMS] != CONF_PARAMS_NANO2:
        return
    bridge = hass.data[DOMAIN][entry.entry_id]
    german = entry.data[CONF_LANG] == CONF_LANG_DE
    async_add_entities(
        HargassnerBinarySensor(bridge, name_de if german else name_en, key, icon, device_class)
        for key, name_en, name_de, icon, device_class in NANO2_BINARY_SENSORS
        if key in bridge.parameters()
    )
