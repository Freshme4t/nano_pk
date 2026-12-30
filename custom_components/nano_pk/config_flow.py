# Modified 2026 by Freshme4t, see NOTICE
"""Config flow for Hargassner Nano-PK integration."""
import asyncio
import logging
import xml.etree.ElementTree as xml
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType

from .const import (
    DOMAIN,
    CONF_HOST,
    CONF_FORMAT,
    CONF_NAME,
    CONF_PARAMS,
    CONF_PARAMS_STANDARD,
    CONF_PARAMS_FULL,
    CONF_PARAMS_NANO2,
    CONF_LANG,
    CONF_LANG_EN,
    CONF_LANG_DE,
    CONF_LANG_FR,
    CONF_UNIQUE_ID,
    BRIDGE_TIMEOUT,
    TELNET_PORT,
    PELLET_KWH_PER_KG,
    CONF_HEAT_VALUE,
    CONF_EFFICIENCY,
    DEFAULT_EFFICIENCY,
    CONF_CLOUD_EMAIL,
    CONF_CLOUD_PASSWORD,
    CONF_CLOUD_INSTALLATION,
)
from .cloud import CloudAuthError, CloudClient, CloudError
from .hargassner import HargassnerMessageTemplates

_LOGGER = logging.getLogger(__name__)

TEMPLATES = list(HargassnerMessageTemplates.DICT.keys())

FORMAT_OPTIONS = TEMPLATES + ["custom"]


class NanoPKConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Hargassner Nano-PK."""

    VERSION = 1

    def __init__(self):
        """Initialize the config flow."""
        super().__init__()
        self._user_input = None
        self._reconfigure_entry = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return NanoPKOptionsFlow()

    async def async_step_user(
        self, user_input: dict | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        errors = {}

        if user_input is not None:
            try:
                async with asyncio.timeout(BRIDGE_TIMEOUT):
                    _, writer = await asyncio.open_connection(
                        user_input[CONF_HOST], TELNET_PORT
                    )
                writer.close()
                try:
                    await writer.wait_closed()
                except Exception:
                    pass
            except (OSError, asyncio.TimeoutError):
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(user_input[CONF_UNIQUE_ID])
                self._abort_if_unique_id_configured()
                if user_input[CONF_FORMAT] == "custom":
                    self._user_input = user_input
                    return await self.async_step_custom_xml()
                return self.async_create_entry(
                    title=user_input[CONF_NAME],
                    data=user_input,
                )

        data_schema = vol.Schema(
            {
                vol.Required(CONF_HOST): str,
                vol.Required(CONF_FORMAT, default="NANO_V14R"): vol.In(FORMAT_OPTIONS),
                vol.Optional(CONF_NAME, default="Hargassner"): str,
                vol.Optional(CONF_UNIQUE_ID, default="1"): str,
                vol.Optional(CONF_PARAMS, default=CONF_PARAMS_NANO2): vol.In(
                    [CONF_PARAMS_STANDARD, CONF_PARAMS_FULL, CONF_PARAMS_NANO2]
                ),
                vol.Optional(CONF_LANG, default=CONF_LANG_DE): vol.In(
                    [CONF_LANG_EN, CONF_LANG_DE, CONF_LANG_FR]
                ),
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=data_schema,
            errors=errors,
        )

    async def async_step_custom_xml(self, user_input=None):
        """Handle custom XML message format input."""
        errors = {}

        if user_input is not None:
            custom_xml = user_input.get("custom_xml", "").strip()
            if not custom_xml.startswith("<DAQPRJ>"):
                errors["custom_xml"] = "invalid_xml"
            else:
                try:
                    xml.fromstring(custom_xml)
                except xml.ParseError:
                    errors["custom_xml"] = "invalid_xml"

            if not errors:
                if self._reconfigure_entry is not None:
                    new_data = {
                        **self._reconfigure_entry.data,
                        **self._user_input,
                        CONF_FORMAT: custom_xml,
                    }
                    return self.async_update_reload_and_abort(
                        self._reconfigure_entry, data=new_data
                    )
                full_input = {**self._user_input, CONF_FORMAT: custom_xml}
                return self.async_create_entry(
                    title=full_input[CONF_NAME],
                    data=full_input,
                )

        # Pre-fill with current custom XML when reconfiguring
        default_xml = ""
        if self._reconfigure_entry is not None:
            current = self._reconfigure_entry.data.get(CONF_FORMAT, "")
            if current not in TEMPLATES:
                default_xml = current

        data_schema = vol.Schema(
            {
                vol.Required("custom_xml", default=default_xml): str,
            }
        )

        return self.async_show_form(
            step_id="custom_xml",
            data_schema=data_schema,
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input=None):
        """Handle reconfiguration of an existing entry."""
        errors = {}
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])

        if user_input is not None:
            try:
                async with asyncio.timeout(BRIDGE_TIMEOUT):
                    _, writer = await asyncio.open_connection(
                        user_input[CONF_HOST], TELNET_PORT
                    )
                writer.close()
                try:
                    await writer.wait_closed()
                except Exception:
                    pass
            except (OSError, asyncio.TimeoutError):
                errors["base"] = "cannot_connect"
            else:
                if user_input[CONF_FORMAT] == "custom":
                    self._reconfigure_entry = entry
                    self._user_input = user_input
                    return await self.async_step_custom_xml()
                new_data = {**entry.data, **user_input}
                return self.async_update_reload_and_abort(entry, data=new_data)

        current_format = entry.data.get(CONF_FORMAT, "")
        format_default = current_format if current_format in FORMAT_OPTIONS else "custom"

        data_schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=entry.data[CONF_HOST]): str,
                vol.Required(CONF_FORMAT, default=format_default): vol.In(FORMAT_OPTIONS),
                vol.Optional(CONF_NAME, default=entry.data.get(CONF_NAME, "Hargassner")): str,
                vol.Optional(CONF_PARAMS, default=entry.data.get(CONF_PARAMS, CONF_PARAMS_STANDARD)): vol.In(
                    [CONF_PARAMS_STANDARD, CONF_PARAMS_FULL, CONF_PARAMS_NANO2]
                ),
                vol.Optional(CONF_LANG, default=entry.data.get(CONF_LANG, CONF_LANG_EN)): vol.In(
                    [CONF_LANG_EN, CONF_LANG_DE, CONF_LANG_FR]
                ),
            }
        )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=data_schema,
            errors=errors,
        )

    async def async_step_import(self, import_config: dict) -> FlowResult:
        """Handle import from YAML configuration."""
        await self.async_set_unique_id(import_config.get(CONF_UNIQUE_ID, "1"))
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=import_config.get(CONF_NAME, "Hargassner"),
            data=import_config,
        )


class NanoPKOptionsFlow(config_entries.OptionsFlowWithReload):
    """Energy calculation and optional control through the Hargassner portal."""

    def __init__(self):
        self._options = {}
        self._installations = {}

    async def async_step_init(self, user_input=None):
        errors = {}
        old = self.config_entry.options

        if user_input is not None:
            self._options = {
                CONF_HEAT_VALUE: user_input[CONF_HEAT_VALUE],
                CONF_EFFICIENCY: user_input[CONF_EFFICIENCY],
            }
            email = user_input.get(CONF_CLOUD_EMAIL, "").strip()
            if not email:  # control switched off, forget the credentials
                return self.async_create_entry(data=self._options)

            password = user_input.get(CONF_CLOUD_PASSWORD, "")
            if not password and email == old.get(CONF_CLOUD_EMAIL):
                password = old.get(CONF_CLOUD_PASSWORD, "")
            self._options.update({CONF_CLOUD_EMAIL: email, CONF_CLOUD_PASSWORD: password})

            if not password:
                errors["base"] = "password_missing"
            elif not user_input.get(CONF_CLOUD_PASSWORD) and old.get(CONF_CLOUD_INSTALLATION):
                # Credentials unchanged: also works while the portal is down
                self._options[CONF_CLOUD_INSTALLATION] = old[CONF_CLOUD_INSTALLATION]
                return self.async_create_entry(data=self._options)
            else:
                try:
                    client = CloudClient(async_get_clientsession(self.hass), email, password)
                    self._installations = await client.installations()
                except CloudAuthError:
                    errors["base"] = "cloud_auth"
                except CloudError as err:
                    _LOGGER.warning("Hargassner portal: %s", err)
                    errors["base"] = "cloud_connect"
                else:
                    if len(self._installations) == 1:
                        return await self.async_step_installation(
                            {CONF_CLOUD_INSTALLATION: next(iter(self._installations))})
                    if self._installations:
                        return await self.async_step_installation()
                    errors["base"] = "cloud_no_heater"

        shown = {**old, **(user_input or {})}
        return self.async_show_form(
            step_id="init",
            errors=errors,
            data_schema=vol.Schema({
                vol.Required(CONF_HEAT_VALUE, default=shown.get(CONF_HEAT_VALUE, PELLET_KWH_PER_KG)):
                    vol.All(vol.Coerce(float), vol.Range(min=3, max=6)),
                vol.Required(CONF_EFFICIENCY, default=shown.get(CONF_EFFICIENCY, DEFAULT_EFFICIENCY)):
                    vol.All(vol.Coerce(float), vol.Range(min=50, max=110)),
                vol.Optional(CONF_CLOUD_EMAIL, description={"suggested_value": shown.get(CONF_CLOUD_EMAIL, "")}): str,
                vol.Optional(CONF_CLOUD_PASSWORD): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
            }),
        )

    async def async_step_installation(self, user_input=None):
        """Choose the heater if the account has more than one."""
        if user_input is not None:
            return self.async_create_entry(data={**self._options, **user_input})
        return self.async_show_form(
            step_id="installation",
            data_schema=vol.Schema({vol.Required(CONF_CLOUD_INSTALLATION): vol.In(self._installations)}),
        )
