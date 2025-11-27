
"""Config flow for GTFS-RT integration.

Two-step ConfigFlow:
  1) Collect connection settings
  2) Collect one-or-many Departures, then create the entry

OptionsFlow:
  - Add, edit, and delete Departures after setup
  - Uses a labeled selector that shows name + route/stop and returns a stable id

Reconfigure:
  - Edit required connection settings later via a reconfigure step
"""
from __future__ import annotations

from typing import Any
from uuid import uuid4

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers import entity_registry as er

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
                    "id": uuid4().hex,
                    "name": user_input["name"],
                    "route": user_input["route"],
                    "stopid": user_input["stopid"],
                    "directionid": user_input.get("directionid", "") or "0",
                    "icon": user_input.get("icon", "mdi:bus"),
                    "service_type": user_input.get("service_type", "Service"),
                }
            )
            if user_input.get("add_another"):
                return await self.async_step_departures()
            return self.async_create_entry(
                title=self._data.get("name", "GTFS-RT"),
                data=self._data,
                options={"departures": self._departures},
            )

        schema = vol.Schema(
            {
                vol.Required("name", description="Departure name (e.g., Park to City)"): str,
                vol.Required("route", description="Route ID(s), comma-separated for multiple"): str,
                vol.Required("stopid", description="Stop ID(s), comma-separated for multiple"): str,
                vol.Optional("directionid", default=""): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[selector.SelectOptionDict(value="", label="Default (0)"), selector.SelectOptionDict(value="0", label="Direction 0"), selector.SelectOptionDict(value="1", label="Direction 1")],
                        mode="dropdown",
                    )
                ),
                vol.Optional("icon", default="mdi:bus"): selector.IconSelector(),
                vol.Optional("service_type", default="Service", description="Service type (e.g., Train, Bus)"): str,
                vol.Optional("add_another", default=False): bool,
            }
        )
        return self.async_show_form(step_id="departures", data_schema=schema)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None):
        """Edit required configuration (URLs, API headers) after setup."""
        entry = None
        if hasattr(self, "_get_reconfigure_entry"):
            entry = self._get_reconfigure_entry()  # type: ignore[attr-defined]
        if entry is None and "entry_id" in self.context:
            entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])

        if entry is None:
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
    """Options flow to add, edit, and delete departures after setup."""

    def __init__(self) -> None:
        self._options: dict[str, Any] = {}
        self._data: dict[str, Any] = {}
        self._edit_id: str | None = None

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        """Main options menu: add or manage departures."""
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

        schema = vol.Schema(
            {
                vol.Required("action", default="add"): vol.In(["add", "manage"]),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)

    async def async_step_add(self, user_input: dict[str, Any] | None = None):
        """Add a single departure; repeat until the user finishes."""
        if user_input is not None:
            dep = {
                "id": uuid4().hex,
                "name": user_input["name"],
                "route": user_input["route"],
                "stopid": user_input["stopid"],
                "directionid": user_input.get("directionid", "") or "0",
                "icon": user_input.get("icon", "mdi:bus"),
                "service_type": user_input.get("service_type", "Service"),
            }
            self._options.setdefault("departures", []).append(dep)
            self.hass.config_entries.async_update_entry(self.config_entry, options=self._options)
            if user_input.get("add_another"):
                return await self.async_step_add()
            await self.hass.config_entries.async_reload(self.config_entry.entry_id)
            return await self.async_step_init()

        schema = vol.Schema(
            {
                vol.Required("name", description="Departure name (e.g., Park to City)"): str,
                vol.Required("route", description="Route ID(s), comma-separated for multiple"): str,
                vol.Required("stopid", description="Stop ID(s), comma-separated for multiple"): str,
                vol.Optional("directionid", default=""): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[selector.SelectOptionDict(value="", label="Default (0)"), selector.SelectOptionDict(value="0", label="Direction 0"), selector.SelectOptionDict(value="1", label="Direction 1")],
                        mode="dropdown",
                    )
                ),
                vol.Optional("icon", default="mdi:bus"): selector.IconSelector(),
                vol.Optional("service_type", default="Service", description="Service type (e.g., Train, Bus)"): str,
                vol.Optional("add_another", default=False): bool,
            }
        )
        return self.async_show_form(step_id="add", data_schema=schema)

    async def async_step_manage(self, user_input: dict[str, Any] | None = None):
        """List and allow deletion or editing of existing departures."""
        departures = self._options.get("departures", [])
        if not departures:
            return await self.async_step_init()

        if user_input is not None:
            action = user_input.get("action")
            dep_id = user_input.get("departure_id")

            if action == "back":
                return await self.async_step_init()

            if action == "delete" and isinstance(dep_id, str):
                # identify the removed departure dict
                removed = next((d for d in departures if d.get("id") == dep_id), None)
                self._options["departures"] = [d for d in departures if d.get("id") != dep_id]
                self.hass.config_entries.async_update_entry(self.config_entry, options=self._options)
                # remove associated entity from the entity registry (if present)
                if removed is not None:
                    def _slug(s: str) -> str:
                        return "".join(c if c.isalnum() else "_" for c in str(s)).lower()

                    # Mirror sensor's unique_id construction: split comma-separated lists
                    route_val = removed.get("route") or ""
                    stop_val = removed.get("stopid") or ""
                    if isinstance(route_val, str) and "," in route_val:
                        routes_part = "-".join([r.strip() for r in route_val.split(",") if r.strip()])
                    else:
                        routes_part = str(route_val)

                    if isinstance(stop_val, str) and "," in stop_val:
                        stops_part = "-".join([s.strip() for s in stop_val.split(",") if s.strip()])
                    else:
                        stops_part = str(stop_val)

                    raw = f"gtfs_rt_{removed.get('name')}_{routes_part}_{stops_part}"
                    unique_id = _slug(raw)
                    ent_reg = er.async_get(self.hass)
                    entity_id = ent_reg.async_get_entity_id("sensor", "gtfs_rt", unique_id)
                    if entity_id:
                        try:
                            ent_reg.async_remove(entity_id)
                        except Exception:
                            # best-effort removal; ignore errors
                            pass

                # reload so platform removes the entity and entity registry updates
                await self.hass.config_entries.async_reload(self.config_entry.entry_id)
                return await self.async_step_manage()

            if action == "edit" and isinstance(dep_id, str):
                self._edit_id = dep_id
                return await self.async_step_edit()

            return await self.async_step_manage()

        # Build labeled choices for selector
        choices = [
            selector.SelectOptionDict(
                value=dep["id"],
                label=f"{dep.get('name','')} [{dep.get('route','')}/{dep.get('stopid','')}]",
            )
            for dep in departures
        ]

        schema = vol.Schema(
            {
                vol.Required("action", default="edit"): vol.In(["edit", "delete", "back"]),
                vol.Required("departure_id"): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=choices, mode="dropdown")
                ),
            }
        )
        return self.async_show_form(step_id="manage", data_schema=schema)

    async def async_step_edit(self, user_input: dict[str, Any] | None = None):
        """Edit a specific departure selected in manage step."""
        departures = self._options.get("departures", [])
        if not isinstance(self._edit_id, str):
            return await self.async_step_manage()

        idx = next((i for i, d in enumerate(departures) if d.get("id") == self._edit_id), None)
        if idx is None:
            return await self.async_step_manage()

        current = departures[idx]

        if user_input is not None:
            # Remove old entity from registry before updating (to prevent orphaning)
            def _slug(s: str) -> str:
                return "".join(c if c.isalnum() else "_" for c in str(s)).lower()

            route_val = current.get("route") or ""
            stop_val = current.get("stopid") or ""
            if isinstance(route_val, str) and "," in route_val:
                routes_part = "-".join([r.strip() for r in route_val.split(",") if r.strip()])
            else:
                routes_part = str(route_val)
            if isinstance(stop_val, str) and "," in stop_val:
                stops_part = "-".join([s.strip() for s in stop_val.split(",") if s.strip()])
            else:
                stops_part = str(stop_val)

            old_unique_id = _slug(f"gtfs_rt_{current.get('name')}_{routes_part}_{stops_part}")
            ent_reg = er.async_get(self.hass)
            old_entity_id = ent_reg.async_get_entity_id("sensor", "gtfs_rt", old_unique_id)
            if old_entity_id:
                try:
                    ent_reg.async_remove(old_entity_id)
                except Exception:
                    pass

            departures[idx] = {
                "id": self._edit_id,
                "name": user_input["name"],
                "route": user_input["route"],
                "stopid": user_input["stopid"],
                "directionid": user_input.get("directionid", "") or "0",
                "icon": user_input.get("icon", "mdi:bus"),
                "service_type": user_input.get("service_type", "Service"),
            }
            self._options["departures"] = departures
            self.hass.config_entries.async_update_entry(self.config_entry, options=self._options)
            await self.hass.config_entries.async_reload(self.config_entry.entry_id)
            self._edit_id = None
            return await self.async_step_manage()

        direction_default = current.get("directionid", "0")
        if direction_default == "0":
            direction_default = ""

        schema = vol.Schema(
            {
                vol.Required("name", default=current.get("name", ""), description="Departure name"): str,
                vol.Required("route", default=current.get("route", ""), description="Route ID(s), comma-separated"): str,
                vol.Required("stopid", default=current.get("stopid", ""), description="Stop ID(s), comma-separated"): str,
                vol.Optional("directionid", default=direction_default): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[selector.SelectOptionDict(value="", label="Default (0)"), selector.SelectOptionDict(value="0", label="Direction 0"), selector.SelectOptionDict(value="1", label="Direction 1")],
                        mode="dropdown",
                    )
                ),
                vol.Optional("icon", default=current.get("icon", "mdi:bus")): selector.IconSelector(),
                vol.Optional("service_type", default=current.get("service_type", "Service"), description="Service type"): str,
            }
        )
        return self.async_show_form(step_id="edit", data_schema=schema)
