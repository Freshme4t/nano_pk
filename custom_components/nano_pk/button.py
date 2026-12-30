"""One-time hot water charge and confirmation of messages (Hargassner portal)."""
from functools import partial

from homeassistant.components.button import ButtonEntity

from .cloud import CloudEntity, setup_cloud_entities


class HargassnerButton(CloudEntity, ButtonEntity):

    def __init__(self, cloud, key, number, resource, icon):
        super().__init__(cloud, key)
        self._attr_unique_id = f"{cloud.id_base}{key}_{number}"
        self._attr_translation_placeholders = {"number": number}
        self._attr_icon = icon
        self._resource = resource

    @property
    def available(self):
        return super().available and self.coordinator.online

    async def async_press(self):
        await self.coordinator.press(self._resource)


def _build(cloud):
    for widget in cloud.data or []:
        if widget.type.startswith("BOILER"):
            # Not every heater announces this action, so the usual address is the fallback.
            resource = widget.actions.get("force_charging") or (
                f"/installations/{cloud.client.installation}/widgets/boilers/{widget.number}/actions/force-charging")
            yield ("force_charge", widget.number), partial(
                HargassnerButton, cloud, "force_charge", widget.number, resource, "mdi:water-boiler")
        if "confirm_all" in widget.actions:
            yield ("confirm_events", widget.number), partial(
                HargassnerButton, cloud, "confirm_events", widget.number, widget.actions["confirm_all"], "mdi:check-all")


async def async_setup_entry(hass, entry, async_add_entities):
    setup_cloud_entities(hass, entry, async_add_entities, _build)
