"""The customer parameters of the heater, as listed under "Parameter" in the Hargassner portal."""
import re

from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError

from .cloud import CloudEntity

# id: (German name, English name, word the portal text must contain)
# Numbers and meaning as on a Nano.2 with one heating circuit and one hot water tank.
NAMES = {
    "1": ("Boiler 1 Ladezeiten", "Hot water 1 charging times", "tagesuhr"),
    "2": ("Boiler 1 Solltemperatur", "Hot water 1 target temperature", "solltemperatur"),
    "3": ("Heizkreis 1 Heizzeiten", "Heating circuit 1 heating times", "tagesuhr"),
    "4": ("Heizkreis 1 Tages-Raumtemperatur", "Heating circuit 1 day room temperature", "raumtemperatur"),
    "5": ("Heizkreis 1 Absenk-Raumtemperatur", "Heating circuit 1 reduced room temperature", "raumtemperatur"),
    "11": ("Heizkreise aus über Außentemperatur", "Heating circuits off above outside temperature", "außentemperatur"),
    "12": ("Heizkreise aus bei Tagabsenkung über", "Heating circuits off at day reduction above", "tagabsenkung"),
    "13": ("Heizkreise aus bei Nachtabsenkung über", "Heating circuits off at night reduction above", "nachtabsenkung"),
    "14": ("Pellets füllen Zeiten", "Pellet filling times", "füllen"),
    "15": ("Urlaubsschaltung", "Holiday mode", "urlaub"),
    "21": ("Freigabe Fernwartung", "Allow remote maintenance", "fernwartung"),
    "21b": ("Freigabe Fernsteuerung", "Allow remote control", "fernsteuerung"),
    "21c": ("Sperrdauer nach Bedienung am Display", "Remote control lock after use of the display", "sperrdauer"),
    "22": ("Feuerung aus ab", "Firing off from", "feuerung"),
    "42": ("Rauchfangkehrer Zeitpunkt", "Chimney sweeper time", "rauchfangkehrer"),
    "43": ("Rauchfangkehrer danach weiter mit Auto", "Chimney sweeper back to automatic after", "rauchfangkehrer"),
}

# The same settings offered by the dashboard of the portal. Shown only once.
SAME_AS_WIDGET = {
    "2": ("BOILER", "boiler_temperature_target"),
    "4": ("HEATING_CIRCUIT", "room_temperature_heating"),
    "5": ("HEATING_CIRCUIT", "room_temperature_reduction"),
    "11": ("HEATING_CIRCUIT", "deactivation_limit_heating"),
    "12": ("HEATING_CIRCUIT", "deactivation_limit_reduction_day"),
    "13": ("HEATING_CIRCUIT", "deactivation_limit_reduction_night"),
}

# Switching these off locks out Home Assistant, switching them on lets others in.
DISABLED = ("21", "21b")


def editable_rows(cloud, kind):
    """Yield (id, row) of all parameters of one type that can be changed."""
    for pid, row in cloud.parameters.items():
        if row.get("type") != kind or row.get("readonly") or row.get("read_only") or row.get("writable") is False:
            continue
        same = SAME_AS_WIDGET.get(pid)
        if same and any(w.type.startswith(same[0]) and same[1] in w.parameters for w in cloud.data or []):
            continue
        yield pid, row


class PortalParameterEntity(CloudEntity):
    """One parameter of the list."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, cloud, pid):
        super().__init__(cloud, None)
        self._pid = pid
        self._last_row = {}
        self._type = cloud.parameters[pid]["type"]
        self._attr_unique_id = f"{cloud.id_base}parameter_{pid}"
        text = str(self.row.get("text") or "")
        known = NAMES.get(pid)
        if known and known[2] in text.lower():
            self._attr_name = known[0 if cloud.german else 1]
        else:
            self._attr_name = f"{text} ({pid})".strip()
        self._attr_entity_registry_enabled_default = pid not in DISABLED
        self._attr_extra_state_attributes = {"parameter": pid, "portal_text": text}

    @property
    def row(self):
        row = self.coordinator.parameters.get(self._pid)
        if row and row.get("type") == self._type:
            self._last_row = row
        return self._last_row

    @property
    def available(self):
        return super().available and self.coordinator.online and self.coordinator.parameters.get(self._pid, {}).get("type") == self._type

    async def _write(self, values):
        await self.coordinator.write_parameter(self._pid, values)


_PERIOD = re.compile(r"T(\d\d):(\d\d)PT(?:(\d+)H)?(?:(\d+)M)?")
_RANGE = re.compile(r"(\d{1,2}):(\d\d)\s*[-–]\s*(\d{1,2}):(\d\d)")
NO_TIMES = "-"


def times_to_text(times):
    """["T05:45PT17H15M"] -> "05:45-23:00" """
    result = []
    for entry in times or []:
        match = _PERIOD.fullmatch(str(entry))
        if not match:
            return None
        hour, minute, hours, minutes = (int(x or 0) for x in match.groups())
        end = hour * 60 + minute + hours * 60 + minutes
        result.append(f"{hour:02}:{minute:02}-{end // 60:02}:{end % 60:02}")
    return ", ".join(result) or NO_TIMES


def text_to_times(text, limit):
    """ "05:45-23:00" -> ["T05:45PT17H15M"] """
    text = text.strip()
    if text in ("", NO_TIMES):
        return []
    ranges = []
    for part in text.split(","):
        match = _RANGE.fullmatch(part.strip())
        if not match:
            raise HomeAssistantError(f"'{part.strip()}' is not a time range. Example: 05:45-12:00, 15:00-23:00")
        h1, m1, h2, m2 = map(int, match.groups())
        start, end = h1 * 60 + m1, h2 * 60 + m2
        if m1 > 59 or m2 > 59 or end > 1440 or start >= end:
            raise HomeAssistantError(f"'{part.strip()}' is not valid: the end must be after the start, at most 24:00")
        if start % 15 or end % 15:
            raise HomeAssistantError("Only quarter hours are possible (:00, :15, :30, :45)")
        ranges.append((start, end))
    ranges.sort()
    if any(a[1] >= b[0] for a, b in zip(ranges, ranges[1:])):
        raise HomeAssistantError("The time ranges overlap")
    if len(ranges) > limit:
        raise HomeAssistantError(f"At most {limit} time ranges are possible")
    result = []
    for start, end in ranges:
        hours, minutes = divmod(end - start, 60)
        duration = (f"{hours}H" if hours else "") + (f"{minutes}M" if minutes else "")
        result.append(f"T{start // 60:02}:{start % 60:02}PT{duration}")
    return result
