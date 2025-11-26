
"""GTFS-RT integration entry points and config entry support."""
from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

DOMAIN = "gtfs_rt"
PLATFORMS: list[str] = ["sensor"]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up the integration (top-level)."""
    hass.data.setdefault(DOMAIN, {})
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a config entry and forward to platforms."""
    hass.data.setdefault(DOMAIN, {})
    # Optional per-entry store for future use
    hass.data[DOMAIN].setdefault(entry.entry_id, {})

    # Reload this entry automatically when data/options change
    entry.async_on_unload(entry.add_update_listener(update_listener))

    # Forward setup to platforms
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry by unloading all platforms."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if unload_ok:
        # Clean per-entry storage
        entry_store = hass.data.get(DOMAIN, {})
        entry_store.pop(entry.entry_id, None)

    return unload_ok


async def update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle updates to entry data/options by reloading the entry."""
    await hass.config_entries.async_reload(entry.entry_id)
