# MQTT integration

Enable with environment variables (see `backend/kutraker/config.py`):

| Variable | Default | Description |
|---|---|---|
| `KUTTER_MQTT_ENABLED` | `false` | Start the bridge |
| `KUTTER_MQTT_HOST` / `KUTTER_MQTT_PORT` | `localhost` / `1883` | Broker |
| `KUTTER_MQTT_USERNAME` / `KUTTER_MQTT_PASSWORD` | unset | Broker credentials |
| `KUTTER_MQTT_PREFIX` | `kutter` | Topic prefix |
| `KUTTER_MQTT_HA_DISCOVERY` | `true` | Publish Home Assistant discovery |

The bridge is a plain EventBus subscriber (`kutraker/mqtt_bridge.py`); Kutter does not know it exists. TLS is not configured yet; use a trusted network or a TLS-terminating broker proxy.

## Topics (prefix `kutter`)

| Topic | Direction | Content |
|---|---|---|
| `kutter/availability` | out, retained | `online` / `offline` (last will) |
| `kutter/state` | out, retained | status snapshot (JSON) |
| `kutter/event/<a>/<b>` | out | event payload, e.g. `kutter/event/job/done` |
| `kutter/cmd/pause` | in | pause the active job |
| `kutter/cmd/resume` | in | resume |
| `kutter/cmd/cancel` | in | cancel |
| `kutter/cmd/replot` | in | enqueue last job again |
| `kutter/cmd/send` | in | `{"command": "IN;"}` raw commands |

Terminal traffic (`terminal.*`) is not published to MQTT.

## State payload

```json
{"connected": true, "port": "/dev/ttyUSB0", "baudrate": 9600, "speed": 30, "force": 200,
 "active_job": null, "last_job": "Sticker", "queue_length": 0, "last_error": null}
```
