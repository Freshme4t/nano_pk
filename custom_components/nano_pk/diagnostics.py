"""Diagnostics for bug reports, without credentials, names, addresses and numbers of the installation."""

HIDDEN = ("resource", "name", "email", "user", "password", "url", "link", "serial", "address", "phone", "location", "token")


def _clean(value):
    if isinstance(value, dict):
        return {k: "**hidden**" if any(h in str(k).lower() for h in HIDDEN) and not isinstance(v, (dict, list)) else _clean(v)
                for k, v in value.items()}
    if isinstance(value, list):
        return [_clean(v) for v in value]
    return value


async def async_get_config_entry_diagnostics(hass, entry):
    bridge = hass.data[entry.domain][entry.entry_id]
    result = {
        "message_format": str(entry.data.get("msgformat"))[:20],
        "parameter_set": entry.data.get("parameters"),
        "local_connection": bridge.is_connected,
        "portal": None,
    }
    cloud = bridge.cloud
    if cloud:
        result["portal"] = {
            "online": cloud.online,
            "last_update_success": cloud.last_update_success,
            "parameter_error": cloud.parameter_error,
            "widgets": [{"type": w.type, "parameters": _clean(w.parameters), "actions": list(w.actions)} for w in cloud.data or []],
            "parameters": [_clean(r) for r in cloud.parameters.values() if r.get("type") not in ("PASSWORD", "STRING")],
        }
    return result
