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
  router.ts                  # routes and main navigation
  api/
    client.ts                # typed fetch wrapper (adds X-API-Key), one method per endpoint
    types.ts                 # TypeScript mirrors of the API models
  stores/
    plotter.ts               # status, queue, history, terminal lines; applies WebSocket events
  composables/
    useWebSocket.ts          # auto-reconnecting /ws client
  pages/
    DashboardPage.vue        # widgets, job controls, motif idea input
    ShapeJourneyPage.vue     # Shape Buddy preview and previous AI design chat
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
| Dashboard | Plotter status and jobs, active job controls, motif idea input |
| Shape Buddy | UI preview with an optional illustrative example; the service is not connected. The previous locally persisted AI design chat remains accessible separately. |
| Jobs | Active/queued jobs (remove queued), history, replot last, pause/resume/cancel |
| Files | SVG upload or pasted code, live preview on a material-width backdrop, scale/rotate/mirror/offset/speed/force/overcut/material, plot |
| Manual Control | Port selection, connect/disconnect, HPGL terminal (TX blue, RX green), raw command input with history (up/down), presets |
| Settings | Appearance, API key, material profiles, webhooks |

## Appearance

Under Settings, choose a server theme and optionally enter hex colors for
individual application variables. Blank overrides use the selected theme
value, then the built-in default. Preview changes the current page without
saving; leaving Settings or reloading discards an unapplied preview. Apply
stores the selection and overrides in this browser only. Reset to default
removes the saved selection and overrides. Refresh themes fetches the latest
server list; apply again to use updated values from a server theme.

The browser stores a validated snapshot of an applied theme, so it remains
usable if the server is unreachable or the theme is removed. Invalid stored
data falls back to the built-in theme. If storage is unavailable, the page
reports that it cannot apply or reset a saved theme. If a color combination
makes the interface unreadable, reload to cancel a preview. To recover from
an applied theme, remove `kutsail.theme.v1` from this site's local storage
using browser developer tools or clear the site's storage, then reload.
Clearing all site storage also removes other browser-local data.
Server theme format and the variable allowlist are documented in
[deployment.md](deployment.md#server-themes).

The optional AI theme chat under Appearance generates color drafts using the
same configured provider as the previous AI design chat. Preview a response to see it
over the selected theme and current overrides; accept the preview explicitly to
save it as local overrides. Discarding the preview, leaving Settings, or
reloading restores the previously applied theme. Clear chat removes the
separately stored local conversation without changing an accepted theme.
Messages are sent to the configured provider, so do not include sensitive data.
Server themes are never overwritten.

The Shape Buddy interface is a preview, not a connected Shape Journey service.
An idea entered on Dashboard is held in memory and passed to the Shape Buddy
page without being included in the URL or sent to a provider. It is lost on
reload. The optional example uses placeholder drawings and findings; selecting
an example's save form or editing its suggested name does not save a file or
start a job.
The previous AI design chat and its local history remain available on the Shape
Buddy page; its existing preview and explicit save behavior is unchanged.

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

## Testing and remaining work

Frontend tests and validation commands are listed in
[development.md](development.md#verification). They complement, rather than
replace, the [manual scenarios](manual-testing.md). Internationalization is
not yet covered.
