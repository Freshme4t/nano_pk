# Modified 2026 by Freshme4t, see NOTICE
"""Platform for sensor integration."""
import logging
from functools import partial

from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.const import EntityCategory
from .cloud import CloudEntity, setup_cloud_entities
from .const import (
    DOMAIN, CONF_PARAMS, CONF_PARAMS_STANDARD, CONF_PARAMS_FULL, CONF_PARAMS_NANO2,
    CONF_LANG, CONF_LANG_DE, CONF_LANG_FR, CONF_LANG_EN,
    BRIDGE_STATE_OK, CONF_UNIQUE_ID, PELLET_KWH_PER_KG,
    CONF_HEAT_VALUE, CONF_EFFICIENCY, DEFAULT_EFFICIENCY
)
from .errors import ERRORS
from .hargassner import HargassnerBridge
from .profiles import HK_STATES_DE, HK_STATES_EN, NANO2_NAMES_DE, NANO2_SENSORS

_LOGGER = logging.getLogger(__name__)


class HargassnerSensor(CoordinatorEntity, SensorEntity):
    """Representation of a Sensor."""

    def __init__(self, bridge, description, paramName, icon=None):
        """Initialize the sensor."""
        super().__init__(bridge)
        self._description = description
        self._paramName = paramName
        self._icon = icon
        self._unique_id = bridge.getUniqueIdBase()
        self._unit = bridge.getUnit(paramName)
        self._attr_has_entity_name = True
        
        sc = bridge.getStateClass(paramName)
        if sc == "measurement": self._stateClass = SensorStateClass.MEASUREMENT
        elif sc == "total": self._stateClass = SensorStateClass.TOTAL
        elif sc == "total_increasing": self._stateClass = SensorStateClass.TOTAL_INCREASING
        else: self._stateClass = None

        if self._unit == "°C": self._deviceClass = SensorDeviceClass.TEMPERATURE
        else: self._deviceClass = None

        if bridge.isDigital(paramName):
            self._stateClass = None
            self._deviceClass = SensorDeviceClass.ENUM
            self._attr_options = ["True", "False"]

    @property
    def name(self):
        return self._description

    @property
    def device_class(self):
        return self._deviceClass

    @property
    def state_class(self):
        return self._stateClass

    @property
    def native_unit_of_measurement(self):
        return self._unit

    @property
    def icon(self):
        return self._icon
        
    @property
    def available(self):
        # Sensor is available if the bridge is connected and the coordinator has data
        return super().available and self.coordinator.is_connected

    @property
    def native_value(self):
        """Return the state of the sensor."""
        return self.coordinator.getValue(self._paramName)

    @property
    def unique_id(self):
        return self._unique_id + self._paramName

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, self.coordinator.getUniqueIdBase())},
            "name": self.coordinator.name.replace(" connection", ""),
            "manufacturer": "Hargassner",
            "model": "Nano-PK",
        }


class HargassnerEnergySensor(HargassnerSensor):

    def __init__(self, bridge, factor=PELLET_KWH_PER_KG, description="Energy consumption", suffix="-E"):
        """factor: kWh per kg of pellets"""
        super().__init__(bridge, description, "Verbrauchszähler", "mdi:radiator")
        self._factor = factor
        self._suffix = suffix
        self._deviceClass = SensorDeviceClass.ENERGY
        self._unit = "kWh"

    @property
    def native_value(self):
        try:
            val = self.coordinator.getValue(self._paramName)
            if val is not None:
                return round(self._factor * float(val), 1)
        except Exception:
            pass
        return None

    @property
    def unique_id(self):
        return self._unique_id + self._paramName + self._suffix


class HargassnerErrorSensor(HargassnerSensor):

    def __init__(self, bridge, lang):
        super().__init__(bridge, "Operation", "Störung", "mdi:alert")
        self._german = lang == CONF_LANG_DE
        self._stateClass = None
        self._deviceClass = None  # plain text, so that unknown numbers can be shown as well
        self._attr_options = None

    @property
    def native_value(self):
        rawState = self.coordinator.getValue(self._paramName)
        if rawState is None:
            return None
        if rawState == "False":
            return "OK"
        number = self.coordinator.getValue("Störungs Nr")
        if number in ERRORS:
            return ERRORS[number][1 if self._german else 0]
        return f"{'Störung' if self._german else 'Error'} {number}"

    @property
    def icon(self):
        if self.native_value == "OK":
            return "mdi:check"
        return "mdi:alert"


class HargassnerStateSensor(HargassnerSensor):

    def __init__(self, bridge, lang):
        super().__init__(bridge, "Boiler state", "ZK")
        self._stateClass = None
        self._deviceClass = SensorDeviceClass.ENUM
        if lang==CONF_LANG_DE:
            self._attr_options = ["Unbekannt", "Aus", "Startvorbereitung", "Kessel Start", "Zündüberwachung", "Zündung", "Übergang LB", "Leistungsbrand", "Gluterhaltung", "Warten auf EA", "Entaschung", "-", "Putzen", "Füllen Start", "Füllen", "Handbetrieb"]
        elif lang==CONF_LANG_FR:
            self._attr_options = ["Inconnu", "Arrêt", "Préparation démarrage", "Démarrage chaudière", "Contrôle allumage", "Allumage", "Transition combustion", "Combustion", "Veille", "Décendrage dans 7mn", "Décendrage", "-", "Nettoyage", "Début remplissage", "Remplissage", "Mode manuel"]
        else:
            self._attr_options = ["Unknown", "Off", "Preparing start", "Boiler start", "Monitoring ignition", "Ignition", "Transition to FF", "Full firing", "Ember preservation", "Waiting for AR", "Ash removal", "-", "Cleaning", "Filling start", "Filling", "Manual mode"]

    @property
    def native_value(self):
        rawState = self.coordinator.getValue(self._paramName)
        try:
            if rawState is None:
                idxState = 0
            else:
                idxState = int(rawState)
                if not (idxState >= 0 and idxState < len(self._attr_options)):
                    idxState = 0
        except Exception:
            idxState = 0
        return self._attr_options[idxState]

    @property
    def icon(self):
        val = self.native_value
        if val in [self._attr_options[6], self._attr_options[7]]:
            return "mdi:fireplace" 
        return "mdi:fireplace-off"


class HargassnerCircuitStateSensor(HargassnerSensor):
    """State of heating circuit 1 as text."""

    def __init__(self, bridge, lang):
        german = lang == CONF_LANG_DE
        super().__init__(bridge, "Heizkreis 1 Zustand" if german else "Heating circuit 1 state", "HKZustand_1", "mdi:radiator")
        self._states = HK_STATES_DE if german else HK_STATES_EN
        self._stateClass = None
        self._deviceClass = SensorDeviceClass.ENUM
        self._attr_options = list(self._states)

    @property
    def native_value(self):
        try:
            idx = int(self.coordinator.getValue(self._paramName))
        except (TypeError, ValueError):
            return None
        if 0 <= idx < len(self._states):
            return self._states[idx]
        _LOGGER.debug("Unknown state %d of heating circuit 1", idx)
        return None


class HargassnerConnectionSensor(CoordinatorEntity, SensorEntity):
    """Representation of the Bridge Connection State."""

    def __init__(self, bridge):
        super().__init__(bridge)
        self._name = "Connection"
        self._unique_id = bridge.getUniqueIdBase() + "_Connection"
        self._attr_has_entity_name = True

    @property
    def name(self):
        return self._name

    @property
    def unique_id(self):
        return self._unique_id

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, self.coordinator.getUniqueIdBase())},
            "name": self.coordinator.name.replace(" connection", ""),
            "manufacturer": "Hargassner",
            "model": "Nano-PK",
        }

    @property
    def native_value(self):
        return self.coordinator.state

    @property
    def icon(self):
        if self.coordinator.is_connected: return "mdi:network-outline"
        else: return "mdi:network-off-outline"


class HargassnerPortalSyncSensor(CloudEntity, SensorEntity):
    """Time of the last successful update from the Hargassner portal."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def available(self):
        return True

    @property
    def native_value(self):
        return self.coordinator.last_sync


# --- CONFIGURATION AND SETUP ---


def _build_entities(bridge, lang, param_set, heat_value=PELLET_KWH_PER_KG, efficiency=DEFAULT_EFFICIENCY):
    """Build the list of sensor entities for the given bridge and settings."""
    entities = [HargassnerConnectionSensor(bridge)]
    energy = HargassnerEnergySensor(bridge, heat_value)
    heat = HargassnerEnergySensor(
        bridge, heat_value * efficiency / 100, "Wärmemenge" if lang == CONF_LANG_DE else "Heat output", "-H")

    if param_set == CONF_PARAMS_FULL:
        for p in bridge.parameters().values():
            if p.key() == "Störung":
                entities.append(HargassnerErrorSensor(bridge, lang))
            elif p.key() == "ZK":
                entities.append(HargassnerStateSensor(bridge, lang))
            else:
                entities.append(HargassnerSensor(bridge, p.description().capitalize(), p.key()))
        entities.extend([energy, heat])
    elif param_set == CONF_PARAMS_NANO2:
        german = lang == CONF_LANG_DE
        known = bridge.parameters()
        error, state = HargassnerErrorSensor(bridge, lang), HargassnerStateSensor(bridge, lang)
        if german:
            entities[0]._name = NANO2_NAMES_DE["connection"]
            error._description = NANO2_NAMES_DE["error"]
            state._description = NANO2_NAMES_DE["state"]
            energy._description = NANO2_NAMES_DE["energy"]
        entities.extend([error, state])
        if "HKZustand_1" in known:
            entities.append(HargassnerCircuitStateSensor(bridge, lang))
        for key, name_en, name_de, icon in NANO2_SENSORS:
            if key in known:
                entities.append(HargassnerSensor(bridge, name_de if german else name_en, key, icon))
        entities.extend([energy, heat])
    else:
        entities.extend([
            HargassnerErrorSensor(bridge, lang),
            HargassnerStateSensor(bridge, lang),
            HargassnerSensor(bridge, "Boiler temperature", "TK"),
            HargassnerSensor(bridge, "Smoke gas temperature", "TRG"),
            HargassnerSensor(bridge, "Output", "Leistung", "mdi:fire"),
            HargassnerSensor(bridge, "Outside temperature", "Taus"),
            HargassnerSensor(bridge, "Buffer temperature 0", "TB1", "mdi:thermometer-lines"),
            HargassnerSensor(bridge, "Buffer temperature 1", "TPo", "mdi:thermometer-lines"),
            HargassnerSensor(bridge, "Buffer temperature 2", "TPm", "mdi:thermometer-lines"),
            HargassnerSensor(bridge, "Buffer temperature 3", "TPu", "mdi:thermometer-lines"),
            HargassnerSensor(bridge, "Return temperature", "TRL", "mdi:coolant-temperature"),
            HargassnerSensor(bridge, "Buffer level", "Puff Füllgrad", "mdi:gauge"),
            HargassnerSensor(bridge, "Pellet stock", "Lagerstand", "mdi:silo"),
            HargassnerSensor(bridge, "Pellet consumption", "Verbrauchszähler", "mdi:basket-unfill"),
            HargassnerSensor(bridge, "Flow temperature", "TVL_1", "mdi:coolant-temperature"),
            energy,
            heat,
        ])

    return entities


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up sensors from a config entry."""
    bridge = hass.data[DOMAIN][entry.entry_id]
    lang = entry.data[CONF_LANG]
    param_set = entry.data[CONF_PARAMS]

    entities = _build_entities(
        bridge, lang, param_set,
        entry.options.get(CONF_HEAT_VALUE, PELLET_KWH_PER_KG),
        entry.options.get(CONF_EFFICIENCY, DEFAULT_EFFICIENCY),
    )
    setup_cloud_entities(hass, entry, async_add_entities, lambda cloud: [
        ("portal_sync", partial(HargassnerPortalSyncSensor, cloud, "portal_sync"))])
    async_add_entities(entities)
    _LOGGER.info("Hargassner Nano-PK: %d entities added via config entry.", len(entities))
