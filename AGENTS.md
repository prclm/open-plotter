# Repository instructions

- Write repository content in English. Read the relevant code, documentation and
  linked issues before changing behavior.
- Keep Kutter independent of Kutraker. Put domain behavior behind shared
  services or driver interfaces, not in transport-specific adapters or UI code.
- Treat REST, WebSocket, MQTT, webhooks, driver capabilities and persisted data
  as contracts. Preserve compatibility or explicitly document and test changes.
- Keep protocol commands and device-specific units and limits out of generic
  code. Unknown capabilities must not imply support.
- Machine movement requires particular care: never automatically probe or
  operate real hardware. Do not equate a software stop or sent commands with a
  physical emergency stop or confirmed machine execution.
- Make errors and uncertain outcomes visible. Do not silently retry operations
  that might move a machine or repeat a cut.
- Document every blocker encountered in the task handoff or relevant PR/issue,
  including its impact, a potential solution and the expected benefit.
  Distinguish environment-specific limits from repository defects, and do not
  include secrets or sensitive data.
- Add focused automated tests and update documentation for behavior changes.
  Identify relevant [manual scenarios](docs/manual-testing.md); distinguish
  simulated, real-hardware and unperformed checks in reports.
- Preserve existing themes and accessibility while using semantic UI concepts;
  do not impose an unapproved design system.
- Follow [development guidelines](docs/development.md) and consult the
  [architecture review](docs/architecture-review.md) for known boundaries.

# Development environment

- Backend runs on http://localhost:8000, frontend on http://localhost:5173
- Use `mise run backend-dev` and `mise run frontend-dev` to start dev servers
- AI configuration is in `mise.toml` with hardcoded values for development (use codespace secrets)
- Data directory is `backend/data/` (gitignored)
- Browser access is allowed for UI testing - pages can be shared via Ctrl+Shift+A
