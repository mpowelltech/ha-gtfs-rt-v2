"""GTFS-RT integration entry points and config entry support.

This file implements minimal config entry support so the integration can be
configured via the UI and supports reloads/unloads per entry.
"""
from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

DOMAIN = "gtfs_rt"


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up the integration (YAML or config entries).

    We don't require any setup here; sensor platform will handle YAML setup
    via `setup_platform` and config entries via `async_setup_entry` below.
    """
    hass.data.setdefault(DOMAIN, {})
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a config entry - forward to the sensor platform."""
    # Ensure we have a dict to store per-entry data
    hass.data.setdefault(DOMAIN, {})
    # Forward setup to sensor platform which will create the entities.
    # Different Home Assistant versions expose either
    # `async_forward_entry_setup(entry, platform)` or
    # `async_forward_entry_setups(entry, [platforms])` — call whichever exists.
    if hasattr(hass.config_entries, "async_forward_entry_setup"):
        await hass.config_entries.async_forward_entry_setup(entry, "sensor")
    else:
        await hass.config_entries.async_forward_entry_setups(entry, ["sensor"])
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry by unloading the sensor platform."""
    # Unload may also be available as an unloads variation in some versions.
    if hasattr(hass.config_entries, "async_forward_entry_unload"):
        return await hass.config_entries.async_forward_entry_unload(entry, "sensor")
    if hasattr(hass.config_entries, "async_forward_entry_unloads"):
        return await hass.config_entries.async_forward_entry_unloads(entry, ["sensor"])
    return False
