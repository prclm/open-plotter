# Frontend (Kutsail)

Vue 3 + TypeScript + Vite + TailwindCSS, with Pinia (state) and Vue Router. Talks only to the Kutraker API ([api/overview.md](api/overview.md)).

## Development

```
cd frontend
npm install
npm run dev          # http://localhost:5173, proxies /api and /ws to http://localhost:8000
npm run typecheck
npm run build        # outputs frontend/dist
```

Set `KUTTER_BACKEND=http://host:port` to proxy to another backend. If the backend uses an API key, enter it under Settings (stored in `localStorage`).

## Component structure

```
src/
  main.ts, App.vue           # app shell: nav, backend status, error banner
  router.ts                  # 5 routes
  api/
    client.ts                # typed fetch wrapper (adds X-API-Key), one method per endpoint
    types.ts                 # TypeScript mirrors of the API models
  stores/
    plotter.ts               # status, queue, history, terminal lines; applies WebSocket events
  composables/
    useWebSocket.ts          # auto-reconnecting /ws client
  pages/
    DashboardPage.vue        # widgets + pause/resume/cancel
    JobsPage.vue             # queue, history, replot
    FilesPage.vue            # upload or paste SVG, preview, transform, plot
    ManualControlPage.vue    # connection, terminal, command presets
    SettingsPage.vue         # API key, materials, webhooks
  components/
    DashboardWidget.vue      StatusBadge.vue     ProgressBar.vue
    ConnectionPanel.vue      TerminalView.vue    CommandInput.vue
    JobTable.vue             SvgPreview.vue      TransformForm.vue
```

## Pages and widgets

| Page | Content |
|---|---|
| Dashboard | Plotter connected/disconnected, current speed, current pressure, active job (with progress), last job, queue length |
| Jobs | Active/queued jobs (remove queued), history, replot last, pause/resume/cancel |
| Files | SVG upload or pasted code, live preview on a material-width backdrop, scale/rotate/mirror/offset/speed/force/overcut/material, plot |
| Manual Control | Port selection, connect/disconnect, HPGL terminal (TX blue, RX green), raw command input with history (up/down), presets |
| Settings | API key, material profiles, webhooks |

## Data flow

1. On start the store fetches `/status` and the queue, then opens `/ws`.
2. `state.changed` replaces the status; `terminal.*` append to the (500-line) terminal buffer; `job.*` refetch the queue (`job.progress` only updates the active job in place).
3. Pages call `api.*` methods; the resulting changes arrive via WebSocket.

## Installing and using on mobile

Serve Kutsail through HTTPS on a reachable host. On iPhone, open it in Safari,
tap Share, then Add to Home Screen. On Windows, open it in Edge or Chrome and
use the browser's install app option. Menu wording and installation support
depend on the browser and operating system.

The app and plotter control require a connection to the server. An open app
shows a warning when the device reports that it is offline and separately
shows backend connection status. The service worker does not cache the app,
API responses, or plotter data; a fresh launch requires the server.

## Not yet covered

Automated frontend tests and i18n.
