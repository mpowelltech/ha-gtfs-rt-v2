# Home Assistant GTFS Realtime (rt)

This project contains a new sensor that provides real-time departure data for
local transit systems that provide gtfs feeds.

It is based on the excellent work that has been done previously by @zacs and @phardy.  Originally inspired by a desire to make the existing code work with realtime data for trains and buses provided by Translink in Queensland, Australia (who have unique route ids for each route/calendar combination) this version also contains a number of other improvements.

## Installation (HACS) - Recommended
0. Have [HACS](https://hacs.xyz/) installed, this will allow you to easily update
1. Add `https://github.com/mark1foley/ha-gtfs-rt-v2` as a [custom repository](https://hacs.xyz/docs/faq/custom_repositories/) as Type: Integration
2. Click install under "GTFS Realtime", then restart your instance for the installation to take effect.

## Installation (Manual)
1. Download this repository as a ZIP (green button, top right) and unzip the archive
2. Copy `/custom_components/gtfs_rt` to your `<config_dir>/custom_components/` directory
   * You will need to create the `custom_components` folder if it does not exist
   * On Hassio the final location will be `/config/custom_components/gtfs_rt`
   * On Hassbian the final location will be `/home/homeassistant/.homeassistant/custom_components/gtfs_rt`

## Configuration

### Option 1: User Interface (Recommended)

1. Go to **Settings > Devices & Services > Integrations**
2. Click **Create Integration** and search for "GTFS Realtime"
3. Enter your GTFS-RT feed URLs and API credentials (if needed)
4. Add one or more departures (routes and stops you want to track)
5. Save and the integration will create sensors automatically

You can manage departures after setup by opening the integration's **Options** menu:
- **Add** new departures to track
- **Manage** to edit or delete existing departures

### Option 2: YAML Configuration (Legacy)

Add the following to your `configuration.yaml` file:

```yaml
# Example entry for Queensland, Australia
sensor:
  - platform: gtfs_rt
    trip_update_url: 'https://gtfsrt.api.translink.com.au/api/realtime/SEQ/TripUpdates'
    vehicle_position_url: 'https://gtfsrt.api.translink.com.au/api/realtime/SEQ/VehiclePositions'
    route_delimiter: '-'
    departures:
    - name: Ferny Grove Train
      route: BNFG
      stopid: 600196
      icon: mdi:train
      service_type: Train
    - name: Uni Qld Ferry
      route: NHAM
      stopid: 319665
      icon: mdi:ferry
      service_type: Ferry
    - name: Multiple Routes Bus
      # Multiple routes or stops: provide comma-separated values
      route: 107,108,109
      stopid: 4843
      icon: mdi:bus
      service_type: Bus
```

```yaml
# Example entry for Long Island Rail Road, New York
sensor:
  - platform: gtfs_rt
    trip_update_url: 'https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/lirr%2Fgtfs-lirr'
    vehicle_position_url: 'https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/lirr%2Fgtfs-lirr'
    x_api_key: <insert your API key here - see https://new.mta.info/developers>
    departures:
    - name: Bellmore Station to Penn Station
      route: '1'
      stopid: '16'
      directionid: '1'
      icon: mdi:train
      service_type: 'train'
```

Configuration variables:

- **trip_update_url** (*Required*): URL of the GTFS-RT trip updates feed. See the **Finding Feeds** section for details.
- **vehicle_position_url** (*Optional*): URL of the GTFS-RT vehicle positions feed for live map tracking.
- **api_key** (*Optional*): API key for services requiring authentication. Will be sent in the "Authorization" header (or custom header if specified).
- **x_api_key** (*Optional*): API key sent in the "x-api-key" header (legacy support).
- **api_key_header** (*Optional*): Custom header name for the API key (default: "Authorization").
- **route_delimiter** (*Optional*): Text to split on within the feed's route ID. Useful when providers embed calendar IDs in route IDs (e.g., "ROUTE-CALENDAR" → split on "-" to get "ROUTE").
- **departures** (*Required*): List of routes and stops to monitor.
  - **name** (*Required*): Human-readable name for the sensor (e.g., "Ferny Grove Train").
  - **route** (*Required*): Route ID from the GTFS feed. Accepts a single value or comma-separated list for aggregation.
  - **stopid** (*Required*): Stop ID from the GTFS feed. Accepts a single value or comma-separated list for aggregation.
  - **directionid** (*Optional*): Filter by direction ID from the GTFS feed (e.g., "0" for outbound, "1" for inbound). Defaults to all directions. Omit to show all directions.
  - **icon** (*Optional*): Material Design Icon for the sensor (default: "mdi:bus").
  - **service_type** (*Optional*): Label for the service type (e.g., "Train", "Bus"). Used in attributes like "Next Train" (default: "Service").

### Multi-Route and Multi-Stop Aggregation

When `route` or `stopid` contains multiple values (comma-separated in YAML, or configured in the UI), the sensor will:
1. Aggregate all matching departures across the specified routes and stops
2. Show the **earliest arrival time** as the state
3. Include attributes:
   - `Route` / `Stop ID`: all configured values (comma-separated)
   - `Selected Route` / `Selected Stop`: which specific route/stop produced the earliest arrival

This is useful for scenarios like:
- Multiple route variants serving the same stop (show earliest bus)
- Multiple platforms at a station (show earliest train regardless of platform)
- Flexible transfer options (show next option from any configured route/stop)

## Screenshot

![screenshot](GTFS-RT-V2.JPG)

## Finding Feeds

[The Mobility Database](https://database.mobilitydata.org/) is a good source for realtime
gtfs feeds. Though the database is currently lacking a web interface, you can filter the [csv](https://bit.ly/catalogs-csv) on gtfs-rt in the data_type column and then further by location in order to find gtfs-rt feeds near you.

GTFS providers should also publish a zip file containing static data, including route and stop information. The same CSV file should contain a link to the static ZIP file. For example [Translink SEQ ZIP](https://gtfsrt.api.translink.com.au/GTFS/SEQ_GTFS.zip).  The route and stop IDs you need to configure the realtime feed in Home Assistant configuration are provided in this file.

## Troubleshooting

As it can be time-consuming performing troubleshooting in Home Assistant, a test.py script is provided that is almost identical code but can be run in any python3 environment.  It uses an input yaml file that is in the same format as the configuration file used in Home Assistant, making it quick and easy to test many different GTFS-RT providers, routes and stop configurations (see test_translink.yaml for an example).  The output can optionally be redirected to a text file.

Usage:
```
test.py -f <yaml file> -d INFO|DEBUG { -l <outfile log file> }
```

Quick local setup (recommended)

```
cd custom_components/gtfs_rt
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install gtfs-realtime-bindings==1.0.0 pyyaml schema requests
python3 test.py -f test_translink.yaml -d DEBUG
```

## Reporting an Issue

1. Setup your logger to print debug messages for this component using:
```yaml
logger:
  default: info
  logs:
    custom_components.gtfs_rt: debug
```
2. Restart Home Assistant
3. Verify you're still having the issue
4. File an issue in this Github Repository containing your HA log (Developer section > Info > Load Full Home Assistant Log)
   * You can paste your log file at pastebin https://pastebin.com/ and submit a link.
   * Please include details about your setup (Pi, NUC, etc, docker?, HASSOS?)
   * The log file can also be found at `/<config_dir>/home-assistant.log`
