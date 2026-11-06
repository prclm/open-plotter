# Project structure

```
/backend
  /kutter                 # controller (framework-free)
    events.py             # EventBus
    types.py              # Point/Polyline
    serial_manager.py     # transport + connection management
    hpgl_generator.py     # polylines (mm) -> HPGL
    svg_importer.py       # SVG -> polylines, transforms
    job_queue.py          # queue, pause/resume/cancel
    /drivers              # PlotterDriver ABC, HPGL driver, registry
  /kutraker               # API layer
    main.py               # FastAPI app, lifespan, wiring
    config.py             # settings (env KUTTER_*)
    db.py, schema.sql     # SQLite
    mqtt_bridge.py        # MQTT + Home Assistant discovery
    webhooks.py           # outgoing webhooks
    /routers              # serial, console, status, files, jobs, ...
  /tests
/frontend                 # Kutsail (Vue 3 + TS + Vite + Tailwind)
  /src/{pages,components,stores,api,composables}
/docker                   # Dockerfiles, nginx.conf
/docs                     # this documentation
docker-compose.yml
```

## Rules

- `kutter` never imports from `kutraker`.
- Routers contain no business logic; they call Kutter objects held in the app state.
- Every new feature ships with tests and documentation.
