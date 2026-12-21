# Roadmap

| Step | Content | Issue |
|---|---|---|
| 0 | Architecture, structure, schema, docs | #1 |
| 1 | Driver abstraction + HPGL driver | #8 |
| 2 | Phase 1: serial, console, terminal, status | #2 |
| 3 | Phase 2: SVG import & conversion | #3 |
| 4 | Phase 3: job queue & history | #4 |
| 5 | Phase 4: MQTT, Home Assistant, webhooks, API key | #5 |
| 6 | Frontend (Kutsail) | #6 |
| 7 | Docker Compose | #7 |

This table records the original implementation phases, not the current PR
merge order. See the [architecture review](architecture-review.md) for
quality priorities and alignment with current open issues.

## Later

- More protocols (GPGL, CAMM-GL), device profiles
- Full blade-offset compensation
- Path optimisation (travel-time minimisation)
- UI authentication
