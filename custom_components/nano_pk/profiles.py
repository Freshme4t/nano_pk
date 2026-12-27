"""Curated entity selection for a Nano.2 with buffer, one heating circuit, hot water and solar.

To add or drop a value, edit the lists below. The key is the channel name exactly as
the boiler writes it in the <DAQPRJ> block. Keys the firmware does not send are skipped.

Left out on purpose (still available with the parameter set FULL):
- not installed: heating circuits A, 2 and B, external circuits, hot water A and B,
  room units, differential controllers, cascade, water pressure sensor
- internals: motor currents, lambda heater, controller limits, SMA requests, ...
"""

# key, English name, German name, icon
NANO2_SENSORS = [
    ("Störungs Nr", "Error code", "Störungsnummer", "mdi:alert-circle-outline"),
    ("TK", "Boiler temperature", "Kesseltemperatur", None),
    ("TKsoll", "Boiler temperature target", "Kesseltemperatur Soll", None),
    ("TRL", "Return temperature", "Rücklauftemperatur", "mdi:coolant-temperature"),
    ("TRG", "Smoke gas temperature", "Rauchgastemperatur", None),
    ("O2", "O2", "Restsauerstoff", "mdi:molecule"),
    ("Leistung", "Output", "Kesselleistung", "mdi:fire"),
    ("SZist", "Draft", "Saugzuggebläse", "mdi:fan"),
    ("Effizienz", "Efficiency", "Effizienz", "mdi:gauge"),
    ("TPo", "Buffer temperature top", "Puffer oben", "mdi:thermometer-lines"),
    ("TPm", "Buffer temperature center", "Puffer Mitte", "mdi:thermometer-lines"),
    ("TPu", "Buffer temperature bottom", "Puffer unten", "mdi:thermometer-lines"),
    ("Puff Füllgrad", "Buffer level", "Puffer Füllgrad", "mdi:gauge"),
    ("Puffer_soll oben", "Buffer temperature top target", "Puffer oben Soll", "mdi:thermometer-lines"),
    ("TB1", "Hot water temperature", "Warmwasser", "mdi:water-thermometer"),
    ("TVL_1", "Flow temperature", "Vorlauf Heizkreis 1", "mdi:coolant-temperature"),
    ("TVLs_1", "Flow temperature target", "Vorlauf Heizkreis 1 Soll", "mdi:coolant-temperature"),
    ("Taus", "Outside temperature", "Außentemperatur", None),
    ("TA Gem.", "Mean outside temperature", "Außentemperatur gemittelt", None),
    ("Lagerstand", "Pellet stock", "Pelletvorrat", "mdi:silo"),
    ("Verbrauchszähler", "Pellet consumption", "Pelletverbrauch", "mdi:basket-unfill"),
    ("UsePos", "Suction position", "Saugsonde aktiv", "mdi:numeric"),
]

# German names of the entities with their own class (key as in _build_entities)
NANO2_NAMES_DE = {
    "connection": "Verbindung",
    "error": "Störung",
    "state": "Kesselzustand",
    "energy": "Energieverbrauch",
}

# Values of HKZustand_1. Only "Heizen" was seen in a log of this firmware; the others
# follow the state list of hargassner-modbus for Hargassner's Loxone interface.
HK_STATES_DE = ["Aus", "Heizen", "Absenken Rampe", "Absenken", "Tag-Nacht-Abschaltung", "Sommerabschaltung",
                "Frostschutz", "Estrich", "Handbetrieb", "Restwärme", "Sommerbadheizen"]
HK_STATES_EN = ["Off", "Heating", "Reduction ramp", "Reduction", "Day/night shutdown", "Summer shutdown",
                "Frost protection", "Screed", "Manual mode", "Residual heat", "Summer bathroom heating"]

# Status bits, created as binary sensors: key, English name, German name, icon, device class
NANO2_BINARY_SENSORS = [
    ("RLP/PuffP", "Buffer pump", "Pufferpumpe", "mdi:pump", "running"),
    ("HKP1", "Heating circuit 1 pump", "Pumpe Heizkreis 1", "mdi:pump", "running"),
    ("AS Saug", "Pellet suction", "Pellet-Saugturbine", "mdi:vacuum", "running"),
    ("FW Freig.", "Solar/external heat release", "Solar-/Fremdwärmefreigabe", "mdi:solar-power", None),
]
