
"""Config flow for GTFS-RT integration.

Implements:
- Two-step ConfigFlow: initial connection data, then one-or-many Departures before creating the entry.
- OptionsFlow: manage Departures after setup (add/edit/delete).
- Reconfigure step: edit required URLs and related connection settings after setup.
"""
from __future__ import annotations

from typing import Any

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

DOMAIN = "gtfs_rt"


class GTFSRTConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow for GTFS-RT."""

    VERSION = 1

    def __init__(self) -> None:
        # Temporary buffers used across steps before entry creation
        self._data: dict[str, Any] = {}
        self._departures: list[dict[str, Any]] = []

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        """Step 1: collect base connection settings."""
        if user_input is not None:
            # Store base data and proceed to Departures step
            self._data = {
                "name": user_input.get("name", "GTFS-RT"),
                CONF_TRIP_UPDATE_URL: user_input[CONF_TRIP_UPDATE_URL],
                CONF_VEHICLE_POSITION_URL: user_input.get(CONF_VEHICLE_POSITION_URL, ""),
                CONF_API_KEY: user_input.get(CONF_API_KEY, ""),
                CONF_X_API_KEY: user_input.get(CONF_X_API_KEY, ""),
                CONF_API_KEY_HEADER_NAME: user_input.get(CONF_API_KEY_HEADER_NAME, "Authorization"),
                CONF_ROUTE_DELIMITER: user_input.get(CONF_ROUTE_DELIMITER, ""),
            }
            return await self.async_step_departures()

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

    async def async_step_departures(self, user_input: dict[str, Any] | None = None):
        """Step 2: allow adding one-or-many departure entries before creating the entry."""
        if user_input is not None:
            self._departures.append(
                {
                    "name": user_input["name"],
                    "route": user_input["route"],
                    "stopid": user_input["stopid"],
                    "directionid": user_input.get("directionid", "0"),
                    "icon": user_input.get("icon", "mdi:bus"),
                    "service_type": user_input.get("service_type", "Service"),
                }
            )
            if user_input.get("add_another"):
                # Show another departures form
                return await self.async_step_departures()

            # Finalize entry creation with data and initial options
            return self.async_create_entry(
                title=self._data.get("name", "GTFS-RT"),
                data=self._data,
                options={"departures": self._departures},
            )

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
        return self.async_show_form(step_id="departures", data_schema=schema)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None):
        """Edit required configuration (URLs, API headers) after setup."""
        # Try to get the entry via helper when available, else fall back to context
        entry = None
        if hasattr(self, "_get_reconfigure_entry"):
            entry = self._get_reconfigure_entry()  # type: ignore[attr-defined]
        if entry is None and "entry_id" in self.context:
            entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])

        if entry is None:
            # Abort if we cannot resolve the entry being reconfigured
            return self.async_abort(reason="reconfigure_entry_not_found")

        current = dict(entry.data)
        if user_input is not None:
            data_updates = {
                "name": user_input.get("name", current.get("name", "GTFS-RT")),
                CONF_TRIP_UPDATE_URL: user_input[CONF_TRIP_UPDATE_URL],
                CONF_VEHICLE_POSITION_URL: user_input.get(CONF_VEHICLE_POSITION_URL, ""),
                CONF_API_KEY: user_input.get(CONF_API_KEY, ""),
                CONF_X_API_KEY: user_input.get(CONF_X_API_KEY, ""),
                CONF_API_KEY_HEADER_NAME: user_input.get(CONF_API_KEY_HEADER_NAME, "Authorization"),
                CONF_ROUTE_DELIMITER: user_input.get(CONF_ROUTE_DELIMITER, ""),
            }

            # Persist and reload
            self.hass.config_entries.async_update_entry(
                entry,
                data=data_updates,
                title=data_updates.get("name") or entry.title,
            )
            await self.hass.config_entries.async_reload(entry.entry_id)
            return self.async_abort(reason="reconfigure_successful")

        schema = vol.Schema(
            {
                vol.Optional("name", default=current.get("name", "GTFS-RT")): str,
                vol.Required(CONF_TRIP_UPDATE_URL, default=current.get(CONF_TRIP_UPDATE_URL, "")): str,
                vol.Optional(
                    CONF_VEHICLE_POSITION_URL, default=current.get(CONF_VEHICLE_POSITION_URL, "")
                ): str,
                vol.Optional(CONF_API_KEY, default=current.get(CONF_API_KEY, "")): str,
                vol.Optional(CONF_X_API_KEY, default=current.get(CONF_X_API_KEY, "")): str,
                vol.Optional(
                    CONF_API_KEY_HEADER_NAME, default=current.get(CONF_API_KEY_HEADER_NAME, "Authorization")
                ): str,
                vol.Optional(CONF_ROUTE_DELIMITER, default=current.get(CONF_ROUTE_DELIMITER, "")): str,
            }
        )
        return self.async_show_form(step_id="reconfigure", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Expose options flow. Do not set self.config_entry manually."""
        return GTFSRTOptionsFlowHandler()


class GTFSRTOptionsFlowHandler(config_entries.OptionsFlow):
    """Options flow to add/edit/delete departures after setup."""

    def __init__(self) -> None:
        # Will be populated in init step from self.config_entry
        self._options: dict[str, Any] = {}
        self._data: dict[str, Any] = {}

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        """Main options menu: add/manage departures."""
        # Load current state on entry into the flow
        self._options = dict(self.config_entry.options)
        self._data = dict(self.config_entry.data)

        if user_input is not None:
            action = user_input.get("action")
            if action == "add":
                return await self.async_step_add()
            if action == "manage":
                return await self.async_step_manage()
            # Finish with no change
            return self.async_create_entry(title="done", data=self._options)

        departure_count = len(self._options.get("departures", []))
        schema = vol.Schema(
            {
                vol.Optional("action", default=""): vol.In(["", "add", "manage"]),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)

    async def async_step_manage(self, user_input: dict[str, Any] | None = None):
        """List and allow deletion or editing of existing departures."""
        departures = self._options.get("departures", [])
        if not departures:
            return await self.async_step_init()

        if user_input is not None:
            action = user_input.get("action")
            index = user_input.get("index")
            if action == "back":
                return await self.async_step_init()
            if action == "delete":
                if isinstance(index, int) and 0 <= index < len(departures):
                    departures.pop(index)
                    self._options["departures"] = departures
                    # Persist immediately
                    await self.hass.config_entries.async_update_entry(
                        self.config_entry, options=self._options
                    )
                return await self.async_step_manage()
            if action == "edit":
                if isinstance(index, int) and 0 <= index < len(departures):
                    return await self.async_step_edit(index)
                return await self.async_step_manage()

        choices = {i: dep.get("name", f"Departure {i}") for i, dep in enumerate(departures)}
        indices = list(choices.keys())
        schema = vol.Schema(
            {
                vol.Required("action", default="edit"): vol.In(["edit", "delete", "back"]),
                vol.Required("index", default=indices[0]): vol.In(indices),
            }
        )
        return self.async_show_form(step_id="manage", data_schema=schema)

    async def async_step_edit(self, index: int, user_input: dict[str, Any] | None = None):
        """Edit a specific departure by index."""
        departures = self._options.get("departures", [])
        if index is None or index < 0 or index >= len(departures):
            return await self.async_step_manage()

        current = departures[index]
        if user_input is not None:
            departures[index] = {
                "name": user_input["name"],
                "route": user_input["route"],
                "stopid": user_input["stopid"],
                "directionid": user_input.get("directionid", "0"),
                "icon": user_input.get("icon", "mdi:bus"),
                "service_type": user_input.get("service_type", "Service"),
            }
            self._options["departures"] = departures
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

    async def async_step_add(self, user_input: dict[str, Any] | None = None):
        """Add a single departure; repeat until the user finishes."""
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
            await self.hass.config_entries.async_update_entry(
                self.config_entry, options=self._options
            )
            if user_input.get("add_another"):
                return await self.async_step_add()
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
