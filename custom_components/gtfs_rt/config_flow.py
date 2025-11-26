"""Config flow for GTFS-RT integration.

This implements a minimal ConfigFlow that collects feed endpoints and provides
an OptionsFlow to add/edit `departures` entries from the UI. The OptionsFlow
uses an iterative "add another" pattern to let users add multiple departures.
"""
from __future__ import annotations

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback

from .sensor import (
    CONF_TRIP_UPDATE_URL,
    CONF_VEHICLE_POSITION_URL,
    CONF_API_KEY,
    CONF_X_API_KEY,
    CONF_API_KEY_HEADER_NAME,
    CONF_ROUTE_DELIMITER,
)

from typing import Any

DOMAIN = "gtfs_rt"


class GTFSRTConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict | None = None):
        """Handle the initial step from the user."""
        if user_input is not None:
            # Create the entry with connection info; departures are managed via options
            data = {
                CONF_TRIP_UPDATE_URL: user_input[CONF_TRIP_UPDATE_URL],
                CONF_VEHICLE_POSITION_URL: user_input.get(CONF_VEHICLE_POSITION_URL, ""),
                CONF_API_KEY: user_input.get(CONF_API_KEY),
                CONF_X_API_KEY: user_input.get(CONF_X_API_KEY),
                CONF_API_KEY_HEADER_NAME: user_input.get(CONF_API_KEY_HEADER_NAME),
                CONF_ROUTE_DELIMITER: user_input.get(CONF_ROUTE_DELIMITER),
            }
            return self.async_create_entry(title="GTFS-RT", data=data)

        schema = vol.Schema(
            {
                vol.Required(CONF_TRIP_UPDATE_URL): str,
                vol.Optional(CONF_VEHICLE_POSITION_URL, default=""): str,
                vol.Optional(CONF_API_KEY, default=""): str,
                vol.Optional(CONF_X_API_KEY, default=""): str,
                vol.Optional(CONF_API_KEY_HEADER_NAME, default="Authorization"): str,
                vol.Optional(CONF_ROUTE_DELIMITER, default=""): str,
            }
        )

        return self.async_show_form(step_id="user", data_schema=schema)


class GTFSRTOptionsFlowHandler(config_entries.OptionsFlow):
    def __init__(self, config_entry):
        self.config_entry = config_entry
        # use mutable copy of existing options
        self._options = dict(config_entry.options)

    async def async_step_init(self, user_input: dict | None = None):
        """Manage options - present current departures and option to add."""
        # If no user_input, present simple menu: add a departure or finish
        if user_input is not None:
            if user_input.get("action") == "add":
                return await self.async_step_add()
            return self.async_create_entry(title="done", data=self._options)

        schema = vol.Schema({vol.Optional("action", default=""): vol.In(["", "add"])})
        return self.async_show_form(step_id="init", data_schema=schema, description_placeholders={
            "count": len(self._options.get("departures", []))
        })

    async def async_step_add(self, user_input: dict | None = None):
        """Add a single departure entry; repeat until user finishes."""
        if user_input is not None:
            dep = {
                "name": user_input["name"],
                "route": user_input["route"],
                "stopid": user_input["stopid"],
                "directionid": user_input.get("directionid", "0"),
                "icon": user_input.get("icon", "mdi:bus"),
                "service_type": user_input.get("service_type", "Service"),
            }
            self._options.setdefault("departures", []).append(dep)
            if user_input.get("add_another"):
                return await self.async_step_add()
            return self.async_create_entry(title="finished", data=self._options)

        schema = vol.Schema(
            {
                vol.Required("name"): str,
                vol.Required("route"): str,
                vol.Required("stopid"): str,
                vol.Optional("directionid", default="0"): str,
                vol.Optional("icon", default="mdi:bus"): str,
                vol.Optional("service_type", default="Service"): str,
                vol.Optional("add_another", default=False): bool,
            }
        )
        return self.async_show_form(step_id="add", data_schema=schema)


@callback
def async_get_options_flow(entry):
    return GTFSRTOptionsFlowHandler(entry)
