
import logging
from datetime import datetime, timedelta

import homeassistant.helpers.config_validation as cv
import homeassistant.util.dt as dt_util
import requests
import voluptuous as vol
from google.transit import gtfs_realtime_pb2
from homeassistant.components.sensor import PLATFORM_SCHEMA
from homeassistant.const import ATTR_LATITUDE, ATTR_LONGITUDE, CONF_NAME
from homeassistant.helpers.entity import Entity
from homeassistant.util import Throttle

# NEW: coordinator imports
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, CoordinatorEntity

_LOGGER = logging.getLogger(__name__)

ATTR_STOP_ID = "Stop ID"
ATTR_ROUTE = "Route"
ATTR_DIRECTION_ID = "Direction ID"
ATTR_DUE_IN = "Due in"
ATTR_DUE_AT = "Due at"
ATTR_NEXT_UP = "Next Service"
ATTR_ICON = "Icon"
ATTR_SELECTED_ROUTE = "Selected Route"
ATTR_SELECTED_STOP = "Selected Stop"

CONF_API_KEY = "api_key"
CONF_X_API_KEY = "x_api_key"
CONF_API_KEY_HEADER_NAME = "api_key_header"
CONF_STOP_ID = "stopid"
CONF_ROUTE = "route"
CONF_DIRECTION_ID = "directionid"
CONF_DEPARTURES = "departures"
CONF_TRIP_UPDATE_URL = "trip_update_url"
CONF_VEHICLE_POSITION_URL = "vehicle_position_url"
CONF_ROUTE_DELIMITER = "route_delimiter"
CONF_ICON = "icon"
CONF_SERVICE_TYPE = "service_type"

DEFAULT_SERVICE = "Service"
DEFAULT_ICON = "mdi:bus"
DEFAULT_DIRECTION = "0"
DEFAULT_API_KEY_HEADER_NAME = 'Authorization'

MIN_TIME_BETWEEN_UPDATES = timedelta(seconds=60)
TIME_STR_FORMAT = "%H:%M"

PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend(
    {
        vol.Required(CONF_TRIP_UPDATE_URL): cv.string,
        vol.Optional(CONF_API_KEY): cv.string,
        vol.Optional(CONF_X_API_KEY): cv.string,
        vol.Optional(
            CONF_API_KEY_HEADER_NAME,
            default=DEFAULT_API_KEY_HEADER_NAME,  # type: ignore
        ): cv.string,
        vol.Optional(CONF_VEHICLE_POSITION_URL): cv.string,
        vol.Optional(CONF_ROUTE_DELIMITER): cv.string,
        vol.Optional(CONF_DEPARTURES): [
            {
                vol.Required(CONF_NAME): cv.string,
                # support either a single stop id or a list of stop ids
                vol.Required(CONF_STOP_ID): vol.Any(cv.string, [cv.string]),
                # support either a single route id or a list of route ids
                vol.Required(CONF_ROUTE): vol.Any(cv.string, [cv.string]),
                vol.Optional(
                    CONF_DIRECTION_ID,
                    default=DEFAULT_DIRECTION,  # type: ignore
                ): cv.string,
                vol.Optional(
                    CONF_ICON, default=DEFAULT_ICON  # type: ignore
                ): cv.string,
                vol.Optional(
                    CONF_SERVICE_TYPE, default=DEFAULT_SERVICE  # type: ignore
                ): cv.string,
            }
        ],
    }
)


def due_in_minutes(timestamp):
    """Get the remaining minutes from now until a given datetime object."""
    diff = timestamp - dt_util.now().replace(tzinfo=None)
    return int(diff.total_seconds() / 60)


def log_info(data: list, indent_level: int) -> None:
    indents = "   " * indent_level
    info_str = f"{indents}{': '.join(str(x) for x in data)}"
    _LOGGER.info(info_str)


def log_error(data: list, indent_level: int) -> None:
    indents = "   " * indent_level
    info_str = f"{indents}{': '.join(str(x) for x in data)}"
    _LOGGER.error(info_str)


def log_debug(data: list, indent_level: int) -> None:
    indents = "   " * indent_level
    info_str = f"{indents}{' '.join(str(x) for x in data)}"
    _LOGGER.debug(info_str)


def setup_platform(hass, config, add_devices, discovery_info=None):
    """Get the public transport sensor."""

    data = PublicTransportData(
        config.get(CONF_TRIP_UPDATE_URL),
        config.get(CONF_VEHICLE_POSITION_URL),
        config.get(CONF_ROUTE_DELIMITER),
        config.get(CONF_API_KEY),
        config.get(CONF_X_API_KEY),
        config.get(CONF_API_KEY_HEADER_NAME),
    )
    sensors = []
    for departure in config.get(CONF_DEPARTURES):
        sensors.append(
            PublicTransportSensor(
                # legacy path does not use coordinator
                coordinator=None,
                data=data,
                stop=departure.get(CONF_STOP_ID),
                route=departure.get(CONF_ROUTE),
                direction=departure.get(CONF_DIRECTION_ID),
                icon=departure.get(CONF_ICON),
                service_type=departure.get(CONF_SERVICE_TYPE),
                name=departure.get(CONF_NAME),
            )
        )

    add_devices(sensors)


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up sensors for a config entry (UI-managed).

    The config entry `data` contains connection info (trip/vehicle urls, headers)
    while `options` contains the list of `departures` that the user configured
    via the OptionsFlow.
    """
    data = entry.data
    options = entry.options

    trip_update_url = data.get(CONF_TRIP_UPDATE_URL)
    vehicle_position_url = data.get(CONF_VEHICLE_POSITION_URL)
    route_delimiter = data.get(CONF_ROUTE_DELIMITER)
    api_key = data.get(CONF_API_KEY)
    x_api_key = data.get(CONF_X_API_KEY)
    api_key_header = data.get(CONF_API_KEY_HEADER_NAME)

    shared = PublicTransportData(
        trip_update_url,
        vehicle_position_url,
        route_delimiter,
        api_key,
        x_api_key,
        api_key_header,
    )

    # Coordinator that refreshes PublicTransportData in the executor
    async def _async_fetch():
        await hass.async_add_executor_job(shared.update)
        return shared.info

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        name="gtfs_rt",
        update_method=_async_fetch,
        update_interval=MIN_TIME_BETWEEN_UPDATES,
    )

    await coordinator.async_config_entry_first_refresh()

    departures = options.get(CONF_DEPARTURES, [])
    # If options empty, allow initial data-based departures (legacy)
    if not departures and data.get(CONF_DEPARTURES):
        departures = data.get(CONF_DEPARTURES)

    sensors = []
    for departure in departures:
        sensors.append(
            PublicTransportSensor(
                coordinator=coordinator,
                data=shared,
                stop=departure.get(CONF_STOP_ID),
                route=departure.get(CONF_ROUTE),
                direction=departure.get(CONF_DIRECTION_ID, DEFAULT_DIRECTION),
                icon=departure.get(CONF_ICON, DEFAULT_ICON),
                service_type=departure.get(CONF_SERVICE_TYPE, DEFAULT_SERVICE),
                name=departure.get(CONF_NAME),
            )
        )

    async_add_entities(sensors, True)


def get_gtfs_feed_entities(url: str, headers, label: str):
    feed = gtfs_realtime_pb2.FeedMessage()  # type: ignore

    # TODO add timeout to requests call
    response = requests.get(url, headers=headers, timeout=20)
    if response.status_code == 200:
        log_info([f"Successfully updated {label}", response.status_code], 0)
    else:
        log_error(
            [
                f"Updating {label} got",
                response.status_code,
                response.content,
            ],
            0,
        )

    feed.ParseFromString(response.content)
    return feed.entity


class PublicTransportSensor(CoordinatorEntity, Entity):
    """Implementation of a public transport sensor."""

    def __init__(self, coordinator, data, stop, route, direction, icon, service_type, name):
        """Initialize the sensor."""
        # NEW: initialize coordinator if provided
        if coordinator is not None:
            super().__init__(coordinator)

        self.data = data
        self._name = name
        # normalize stop and route to lists for flexible config
        # Accept either a list or a comma-separated string for stops/routes
        if isinstance(stop, list):
            self._stops = stop
        elif isinstance(stop, str) and "," in stop:
            self._stops = [s.strip() for s in stop.split(",") if s.strip()]
        else:
            self._stops = [stop]

        if isinstance(route, list):
            self._routes = route
        elif isinstance(route, str) and "," in route:
            self._routes = [r.strip() for r in route.split(",") if r.strip()]
        else:
            self._routes = [route]

        # for backwards-compat and templates, expose the first values
        self._stop = self._stops[0]
        self._route = self._routes[0]
        self._direction = direction
        self._icon = icon
        self._service_type = service_type
        # REMOVED: self.update() to avoid blocking I/O in event loop

    @property
    def name(self):
        return self._name

    @property
    def unique_id(self):
        """Return a stable unique ID for this sensor.

        This ID is used by Home Assistant to uniquely identify entities in the UI.
        We generate it from the configured name and the configured routes/stops.
        """
        # simple slugify: keep alphanumerics and replace others with _
        def _slug(s: str) -> str:
            return "".join(c if c.isalnum() else "_" for c in str(s)).lower()

        # use name + joined routes + joined stops to form the id
        routes_part = "-".join(self._routes) if hasattr(self, "_routes") else self._route
        stops_part = "-".join(self._stops) if hasattr(self, "_stops") else self._stop
        raw = f"gtfs_rt_{self._name}_{routes_part}_{stops_part}"
        return _slug(raw)

    def _get_next_services(self):
        # Aggregate stop details across configured routes and stops.
        services = []
        for route in self._routes:
            # NEW: read from coordinator.data
            route_dict = (self.coordinator.data or {}).get(route, {}) if hasattr(self, "coordinator") else self.data.info.get(route, {})
            # if a specific direction configured use only that, else all directions
            directions = (
                [self._direction]
                if self._direction is not None
                else list(route_dict.keys())
            )
            for direction in directions:
                stops_map = route_dict.get(direction, {})
                for stop in self._stops:
                    stop_list = stops_map.get(stop, [])
                    services.extend(stop_list)

        # sort by arrival time
        services.sort(key=lambda s: s.arrival_time)
        return services

    @property
    def state(self):
        """Return the state of the sensor."""
        next_services = self._get_next_services()
        return (
            due_in_minutes(next_services[0].arrival_time)
            if len(next_services) > 0
            else "-"
        )

    @property
    def extra_state_attributes(self):
        """Return the state attributes."""
        next_services = self._get_next_services()
        ATTR_NEXT_UP = "Next " + self._service_type
        # show configured selections (all routes/stops) as comma-separated
        attrs = {
            ATTR_DUE_IN: self.state,
            ATTR_STOP_ID: ", ".join(self._stops),
            ATTR_ROUTE: ", ".join(self._routes),
            ATTR_DIRECTION_ID: self._direction,
        }
        if len(next_services) > 0:
            attrs[ATTR_DUE_AT] = (
                next_services[0].arrival_time.strftime(TIME_STR_FORMAT)
                if len(next_services) > 0
                else "-"
            )
            if next_services[0].position:
                attrs[ATTR_LATITUDE] = next_services[0].position.latitude
                attrs[ATTR_LONGITUDE] = next_services[0].position.longitude
            # expose which configured route/stop produced the selected next service
            try:
                attrs[ATTR_SELECTED_ROUTE] = next_services[0].route
                attrs[ATTR_SELECTED_STOP] = next_services[0].stop_id
            except Exception:
                pass
        if len(next_services) > 1:
            attrs[ATTR_NEXT_UP] = (
                next_services[1].arrival_time.strftime(TIME_STR_FORMAT)
                if len(next_services) > 1
                else "-"
            )
        return attrs

    @property
    def unit_of_measurement(self):
        """Return the unit this state is expressed in."""
        return "min"

    @property
    def icon(self):
        return self._icon

    @property
    def service_type(self):
        return self._service_type

    def update(self):
        """Get the latest data from opendata.ch and update the states."""
        # REMOVED network call: self.data.update()
        log_info(["Sensor Update:"], 0)
        log_info(["Name", self._name], 1)
        # Log the full configured selections as comma-separated lists
        log_info([ATTR_ROUTE, ", ".join(self._routes)], 1)
        log_info([ATTR_STOP_ID, ", ".join(self._stops)], 1)
        log_info([ATTR_DIRECTION_ID, self._direction], 1)
        log_info([ATTR_ICON, self._icon], 1)
        log_info(["Service Type", self._service_type], 1)
        log_info(["unit_of_measurement", self.unit_of_measurement], 1)
        log_info([ATTR_DUE_IN, self.state], 1)

        try:
            log_info(
                [ATTR_DUE_AT, self.extra_state_attributes[ATTR_DUE_AT]], 1
            )
        except KeyError:
            log_info([ATTR_DUE_AT, "not defined"], 1)

        try:
            log_info(
                [ATTR_LATITUDE, self.extra_state_attributes[ATTR_LATITUDE]], 1
            )
        except KeyError:
            log_info([ATTR_LATITUDE, "not defined"], 1)

        try:
            log_info(
                [ATTR_LONGITUDE, self.extra_state_attributes[ATTR_LONGITUDE]],
                1,
            )
        except KeyError:
            log_info([ATTR_LONGITUDE, "not defined"], 1)

        # Log which configured selection produced the earliest service
        try:
            log_info(
                [ATTR_SELECTED_ROUTE, self.extra_state_attributes[ATTR_SELECTED_ROUTE]],
                1,
            )
            log_info(
                [ATTR_SELECTED_STOP, self.extra_state_attributes[ATTR_SELECTED_STOP]],
                1,
            )
        except KeyError:
            log_info([ATTR_SELECTED_ROUTE, "not defined"], 1)
            log_info([ATTR_SELECTED_STOP, "not defined"], 1)

        try:
            log_info(
                [
                    f"Next {self._service_type}",
                    self.extra_state_attributes["Next " + self._service_type],
                ],
                1,
            )
        except KeyError:
            log_info(["Next " + self._service_type, "not defined"], 1)


class PublicTransportData(object):
    """The Class for handling the data retrieval."""

    def __init__(
        self,
        trip_update_url,
        vehicle_position_url="",
        route_delimiter=None,
        api_key=None,
        x_api_key=None,
        api_key_header=None,
    ):
        """Initialize the info object."""
        self._trip_update_url = trip_update_url
        self._vehicle_position_url = vehicle_position_url
        self._route_delimiter = route_delimiter
        if api_key is not None:
            self._headers = {api_key_header: api_key}
        elif x_api_key is not None:
            self._headers = {"x-api-key": x_api_key}
        else:
            self._headers = None
        self.info = {}

    @Throttle(MIN_TIME_BETWEEN_UPDATES)
    def update(self):
        log_info(["trip_update_url", self._trip_update_url], 0)
        log_info(["vehicle_position_url", self._vehicle_position_url], 0)
        log_info(["route_delimiter", self._route_delimiter], 0)
        log_info(["header", self._headers], 0)

        positions = (
            self._get_vehicle_positions()
            if self._vehicle_position_url
            else {}
        )
        self._update_route_statuses(positions)

    def _update_route_statuses(self, vehicle_positions):
        """Get the latest data."""

        class StopDetails:
            def __init__(self, arrival_time, position, route_id, stop_id):
                self.arrival_time = arrival_time
                self.position = position
                self.route = route_id
                self.stop_id = stop_id

        departure_times = {}

        feed_entities = get_gtfs_feed_entities(
            url=self._trip_update_url, headers=self._headers, label="trip data"
        )

        for entity in feed_entities:
            if entity.HasField("trip_update"):
                # If delimiter specified split the route ID in the gtfs rt feed
                log_debug(
                    [
                        "Received Trip ID",
                        entity.trip_update.trip.trip_id,
                        "Route ID:",
                        entity.trip_update.trip.route_id,
                        "direction ID",
                        entity.trip_update.trip.direction_id,
                        "Start Time:",
                        entity.trip_update.trip.start_time,
                        "Start Date:",
                        entity.trip_update.trip.start_date,
                    ],
                    1,
                )
                if self._route_delimiter is not None:
                    route_id_split = entity.trip_update.trip.route_id.split(
                        self._route_delimiter
                    )
                    if route_id_split[0] == self._route_delimiter:
                        route_id = entity.trip_update.trip.route_id
                    else:
                        route_id = route_id_split[0]
                    log_debug(
                        [
                            "Feed Route ID",
                            entity.trip_update.trip.route_id,
                            "changed to",
                            route_id,
                        ],
                        1,
                    )

                else:
                    route_id = entity.trip_update.trip.route_id

                if route_id not in departure_times:
                    departure_times[route_id] = {}

                if entity.trip_update.trip.direction_id is not None:
                    direction_id = str(entity.trip_update.trip.direction_id)
                else:
                    direction_id = DEFAULT_DIRECTION
                if direction_id not in departure_times[route_id]:
                    departure_times[route_id][direction_id] = {}

                for stop in entity.trip_update.stop_time_update:
                    stop_id = stop.stop_id
                    if not departure_times[route_id][direction_id].get(
                        stop_id
                    ):
                        departure_times[route_id][direction_id][stop_id] = []
                    # Use stop arrival time;
                    # fall back on departure time if not available
                    if stop.arrival.time == 0:
                        stop_time = stop.departure.time
                    else:
                        stop_time = stop.arrival.time
                    log_debug(
                        [
                            "Stop:",
                            stop_id,
                            "Stop Sequence:",
                            stop.stop_sequence,
                            "Stop Time:",
                            stop_time,
                        ],
                        2,
                    )
                    # Ignore arrival times in the past
                    if due_in_minutes(datetime.fromtimestamp(stop_time)) >= 0:
                        log_debug(
                            [
                                "Adding route ID",
                                route_id,
                                "trip ID",
                                entity.trip_update.trip.trip_id,
                                "direction ID",
                                entity.trip_update.trip.direction_id,
                                "stop ID",
                                stop_id,
                                "stop time",
                                stop_time,
                            ],
                            3,
                        )

                        details = StopDetails(
                            datetime.fromtimestamp(stop_time),
                            vehicle_positions.get(
                                entity.trip_update.trip.trip_id
                            ),
                            route_id,
                            stop_id,
                        )
                        departure_times[route_id][direction_id][
                            stop_id
                        ].append(details)

        # Sort by arrival time
        for route in departure_times:
            for direction in departure_times[route]:
                for stop in departure_times[route][direction]:
                    departure_times[route][direction][stop].sort(
                        key=lambda t: t.arrival_time
                    )

        self.info = departure_times

    def _get_vehicle_positions(self):
        positions = {}
        feed_entities = get_gtfs_feed_entities(
            url=self._vehicle_position_url,
            headers=self._headers,
            label="vehicle positions",
        )

        for entity in feed_entities:
            vehicle = entity.vehicle

            if not vehicle.trip.trip_id:
                # Vehicle is not in service
                continue
            log_debug(
                [
                    "Adding position for trip ID",
                    vehicle.trip.trip_id,
                    "position latitude",
                    vehicle.position.latitude,
                    "longitude",
                    vehicle.position.longitude,
                ],
                2,
            )

            positions[vehicle.trip.trip_id] = vehicle.position

        return positions
