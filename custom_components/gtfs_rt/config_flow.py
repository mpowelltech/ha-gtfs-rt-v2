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
                "name": user_input.get("name", "GTFS-RT"),
                CONF_TRIP_UPDATE_URL: user_input[CONF_TRIP_UPDATE_URL],
                CONF_VEHICLE_POSITION_URL: user_input.get(CONF_VEHICLE_POSITION_URL, ""),
                CONF_API_KEY: user_input.get(CONF_API_KEY),
                CONF_X_API_KEY: user_input.get(CONF_X_API_KEY),
                CONF_API_KEY_HEADER_NAME: user_input.get(CONF_API_KEY_HEADER_NAME),
                CONF_ROUTE_DELIMITER: user_input.get(CONF_ROUTE_DELIMITER),
            }
            return self.async_create_entry(title=user_input.get("name", "GTFS-RT"), data=data)

        schema = vol.Schema(
            {
                vol.Optional("name", default="GTFS-RT"): str,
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
        # use mutable copy of existing options and data
        self._options = dict(config_entry.options)
        self._data = dict(config_entry.data)

    async def async_step_init(self, user_input: dict | None = None):
        """Main options menu: edit URLs, add/manage departures."""
        if user_input is not None:
            action = user_input.get("action")
            if action == "edit_urls":
                return await self.async_step_edit_urls()
            elif action == "add":
                return await self.async_step_add()
            elif action == "manage":
                return await self.async_step_manage()
            # Save and finish
            return self.async_create_entry(title="done", data=self._options)

        schema = vol.Schema({
            vol.Optional("action", default=""): vol.In(["", "edit_urls", "add", "manage"])
        })
        departure_count = len(self._options.get("departures", []))
        desc = f"({departure_count} departure(s) configured)"
        return self.async_show_form(
            step_id="init",
            data_schema=schema,
            description_placeholders={"status": desc}
        )

    async def async_step_edit_urls(self, user_input: dict | None = None):
        """Edit the feed URLs and connection settings."""
        if user_input is not None:
            self._data.update({
                "name": user_input.get("name", self._data.get("name", "GTFS-RT")),
                CONF_TRIP_UPDATE_URL: user_input[CONF_TRIP_UPDATE_URL],
                CONF_VEHICLE_POSITION_URL: user_input.get(CONF_VEHICLE_POSITION_URL, ""),
                CONF_API_KEY: user_input.get(CONF_API_KEY),
                CONF_X_API_KEY: user_input.get(CONF_X_API_KEY),
                CONF_API_KEY_HEADER_NAME: user_input.get(CONF_API_KEY_HEADER_NAME),
                CONF_ROUTE_DELIMITER: user_input.get(CONF_ROUTE_DELIMITER),
            })
            # Persist updated entry data (so URLs and name are editable)
            await self.hass.config_entries.async_update_entry(
                self.config_entry,
                data=self._data,
                title=self._data.get("name", self._data.get(CONF_TRIP_UPDATE_URL, "GTFS-RT")),
            )
            # Return to main menu
            return await self.async_step_init()

        schema = vol.Schema(
            {
                vol.Optional("name", default=self._data.get("name", "GTFS-RT")): str,
                vol.Required(CONF_TRIP_UPDATE_URL, default=self._data.get(CONF_TRIP_UPDATE_URL)): str,
                vol.Optional(CONF_VEHICLE_POSITION_URL, default=self._data.get(CONF_VEHICLE_POSITION_URL, "")): str,
                vol.Optional(CONF_API_KEY, default=self._data.get(CONF_API_KEY, "")): str,
                vol.Optional(CONF_X_API_KEY, default=self._data.get(CONF_X_API_KEY, "")): str,
                vol.Optional(CONF_API_KEY_HEADER_NAME, default=self._data.get(CONF_API_KEY_HEADER_NAME, "Authorization")): str,
                vol.Optional(CONF_ROUTE_DELIMITER, default=self._data.get(CONF_ROUTE_DELIMITER, "")): str,
            }
        )
        return self.async_show_form(step_id="edit_urls", data_schema=schema)

    async def async_step_manage(self, user_input: dict | None = None):
        """List and allow deletion of existing departures."""
        departures = self._options.get("departures", [])
        if not departures:
            # No departures to manage, return to init
            return await self.async_step_init()
        if user_input is not None:
            # Manage action selection: edit / delete / back
            action = user_input.get("action")
            index = user_input.get("index")
            if action == "back":
                return await self.async_step_init()
            if action == "delete":
                if isinstance(index, int) and 0 <= index < len(departures):
                    departures.pop(index)
                    self._options["departures"] = departures
                    # persist options immediately
                    await self.hass.config_entries.async_update_entry(
                        self.config_entry, options=self._options
                    )
                return await self.async_step_manage()
            if action == "edit":
                if isinstance(index, int) and 0 <= index < len(departures):
                    return await self.async_step_edit(index)
                return await self.async_step_manage()

        # Build a list of departure descriptions and allow selection
        choices = {i: dep.get("name", f"Departure {i}") for i, dep in enumerate(departures)}
        indices = list(choices.keys())
        schema = vol.Schema({
            vol.Required("action", default="edit"): vol.In(["edit", "delete", "back"]),
            vol.Required("index", default=indices[0]): vol.In(indices),
        })
        return self.async_show_form(
            step_id="manage",
            data_schema=schema,
            description_placeholders={"list": "\n".join(f"{i}: {v}" for i, v in choices.items())},
        )

    async def async_step_edit(self, index: int, user_input: dict | None = None):
        """Edit a specific departure by index."""
        departures = self._options.get("departures", [])
        if index is None or index < 0 or index >= len(departures):
            return await self.async_step_manage()

        current = departures[index]
        if user_input is not None:
            # update the selected departure
            departures[index] = {
                "name": user_input["name"],
                "route": user_input["route"],
                "stopid": user_input["stopid"],
                "directionid": user_input.get("directionid", "0"),
                "icon": user_input.get("icon", "mdi:bus"),
                "service_type": user_input.get("service_type", "Service"),
            }
            self._options["departures"] = departures
            # persist options immediately
            await self.hass.config_entries.async_update_entry(
                self.config_entry, options=self._options
            )
            return await self.async_step_manage()

        schema = vol.Schema(
            {
                vol.Required("name", default=current.get("name", "")): str,
                vol.Required("route", default=current.get("route", "")): str,
                vol.Required("stopid", default=current.get("stopid", "")): str,
                vol.Optional("directionid", default=current.get("directionid", "0")): str,
                vol.Optional("icon", default=current.get("icon", "mdi:bus")): str,
                vol.Optional("service_type", default=current.get("service_type", "Service")): str,
            }
        )
        return self.async_show_form(step_id="edit", data_schema=schema)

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
            # persist options immediately
            await self.hass.config_entries.async_update_entry(
                self.config_entry, options=self._options
            )
            if user_input.get("add_another"):
                return await self.async_step_add()
            # Return to main menu instead of finishing
            return await self.async_step_init()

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
