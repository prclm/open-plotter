# Home Assistant

## Option 1: MQTT discovery (recommended)

With MQTT enabled and `KUTTER_MQTT_HA_DISCOVERY=true`, Home Assistant auto-creates one device "Kutter Plotter" with:

| Entity | Type |
|---|---|
| Connected | binary sensor |
| Queue length, Active job, Speed, Pressure | sensors |
| Pause, Resume, Cancel | buttons |

Requirements: the MQTT integration in Home Assistant pointing at the same broker, discovery prefix `homeassistant` (default). Entities become unavailable when Kutraker stops (last will).

## Option 2: REST

```yaml
rest_command:
  plotter_pause:
    url: "http://kutter.local:8000/api/v1/jobs/pause"
    method: POST
    headers:
      X-API-Key: !secret kutter_api_key

sensor:
  - platform: rest
    name: Plotter queue
    resource: http://kutter.local:8000/api/v1/status
    headers:
      X-API-Key: !secret kutter_api_key
    value_template: "{{ value_json.queue_length }}"
    scan_interval: 10
```

## Option 3: webhooks

Register a Home Assistant webhook URL via `POST /api/v1/webhooks` for events such as `job.done` or `job.failed` and trigger automations (see [webhooks.md](webhooks.md)).
