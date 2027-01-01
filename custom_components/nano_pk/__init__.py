# Modified 2026 by Freshme4t, see NOTICE
"""The Hargassner Nano-PK integration."""
import homeassistant.helpers.config_validation as cv
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    DOMAIN,
    CONF_HOST,
    CONF_FORMAT,
    CONF_NAME,
    CONF_UNIQUE_ID,
    CONF_PARAMS,
    CONF_PARAMS_STANDARD,
    CONF_PARAMS_FULL,
    CONF_PARAMS_NANO2,
    CONF_LANG,
    CONF_LANG_EN,
    CONF_LANG_DE,
    CONF_LANG_FR,
    CONF_CLOUD_EMAIL,
    CONF_CLOUD_PASSWORD,
    CONF_CLOUD_INSTALLATION,
)
from .cloud import CloudClient, CloudCoordinator
from .hargassner import HargassnerBridge

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.SELECT, Platform.NUMBER, Platform.BUTTON,
             Platform.TEXT, Platform.DATETIME]

CONFIG_SCHEMA = vol.Schema(
    {
        DOMAIN: vol.Schema(
            {
                vol.Required(CONF_HOST): cv.string,
                vol.Required(CONF_FORMAT): cv.string,
                vol.Optional(CONF_NAME, default="Hargassner"): cv.string,
                vol.Optional(CONF_UNIQUE_ID, default="1"): cv.string,
                vol.Optional(CONF_PARAMS, default=CONF_PARAMS_STANDARD): vol.In(
                    [CONF_PARAMS_STANDARD, CONF_PARAMS_FULL, CONF_PARAMS_NANO2]
                ),
                vol.Optional(CONF_LANG, default=CONF_LANG_EN): vol.In(
                    [CONF_LANG_EN, CONF_LANG_DE, CONF_LANG_FR]
                ),
            }
        )
    },
    extra=vol.ALLOW_EXTRA,
)

async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up the Nano-PK integration from YAML."""
    if DOMAIN not in config:
        return True

    hass.async_create_task(
        hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": "import"},
            data=dict(config[DOMAIN]),
        )
    )

    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Nano-PK from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    host = entry.data[CONF_HOST]
    name = entry.data[CONF_NAME]
    unique_id = entry.data[CONF_UNIQUE_ID]
    msg_format = entry.data[CONF_FORMAT]

    bridge = HargassnerBridge(hass, host, name, unique_id, msgFormat=msg_format)
    await bridge.async_config_entry_first_refresh()

    hass.data[DOMAIN][entry.entry_id] = bridge

    # Optional control through the Hargassner portal. It must never hold up or break the local values.
    options = entry.options
    if options.get(CONF_CLOUD_EMAIL) and options.get(CONF_CLOUD_INSTALLATION):
        client = CloudClient(
            async_get_clientsession(hass),
            options[CONF_CLOUD_EMAIL],
            options.get(CONF_CLOUD_PASSWORD, ""),
            options[CONF_CLOUD_INSTALLATION],
        )
        bridge.cloud = CloudCoordinator(hass, entry, client, {"identifiers": {(DOMAIN, unique_id)}})
        entry.async_on_unload(bridge.cloud.cancel_refresh)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    if bridge.cloud:
        entry.async_create_background_task(hass, bridge.cloud.async_refresh(), "nano_pk portal")
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if unload_ok:
        bridge = hass.data[DOMAIN].pop(entry.entry_id)
        if bridge._writer:
            bridge._writer.close()
            try:
                await bridge._writer.wait_closed()
            except Exception:
                pass

    return unload_ok
