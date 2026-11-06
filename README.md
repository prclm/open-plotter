# open-plotter

Self-hosted web interface for HPGL cutting plotters (target hardware: HELO HSP-720 via CH341 USB-serial adapter, 9600 8N1). Inspired by Klipper / Moonraker / Mainsail:

| Schicht | Name | Rolle | Vorbild |
|---|---|---|---|
| Controller | **Kutter** | Drivers, serial, jobs | Klipper |
| API | **Kutraker** | REST + WebSocket + MQTT + webhooks | Moonraker |
| UI | **Kutsail** | Vue 3 frontend | Mainsail |

Documentation: [docs/index.md](docs/index.md) · Plan: [docs/roadmap.md](docs/roadmap.md)

## Quick start

```
cp .env.example .env
docker compose up -d --build   # UI at http://localhost:8080
```

See [docs/deployment.md](docs/deployment.md) and [docs/hardware-setup.md](docs/hardware-setup.md).
