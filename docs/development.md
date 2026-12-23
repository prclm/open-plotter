# Development and AI coding guidelines

These guidelines apply to contributors and coding agents. The short
[repository instructions](../AGENTS.md) are the entry point; the
[architecture review](architecture-review.md) records current gaps and
proposed work. Proposed boundaries are not necessarily enforced by today's
implementation.

## Before changing behavior

- Read the affected code, existing tests and documentation, plus relevant open
  issues. Prefer existing abstractions to parallel implementations. Keep
  changes focused and call out assumptions and unverified behavior.
- Identify every entry point and consumer, including UI, REST, WebSocket, MQTT,
  webhooks and persisted jobs where applicable. Document whether a change is
  compatible and how existing data and integrations are affected.
- Keep Kutter independent of Kutraker. Place reusable domain behavior in a
  domain or application service; translate transport-specific input, output
  and errors at the boundary. Do not introduce layers without a concrete need.
- Make units, ranges, defaults, state transitions and ownership explicit. Avoid
  duplicating domain rules across adapters. When validation must exist on both
  sides of a trust boundary, test that their contracts remain compatible rather
  than removing necessary validation.

## Device control and safety

- Keep protocol syntax and device units in the driver boundary; expose
  device-specific limits and supported operations through validated
  capabilities and profiles as those mechanisms evolve. Do not treat unknown
  capabilities as supported.
- Consider direct console commands, queued jobs, manual controls and remote
  integrations together when changing machine-control rules. Client-side
  disabling alone is not a server-side safeguard.
- Describe what is known: a command sent is not confirmation of physical
  completion, and connection loss can leave execution uncertain. Surface
  failures of best-effort actions. Do not automatically retry potentially
  repeated movement or cutting.
- A software stop is not a physical emergency stop. Never send commands to a
  real device automatically as part of tests, CI or discovery. Obtain explicit
  approval and supervision for every real-hardware movement.

## Interfaces, state and errors

- Specify request and response shapes, validation, units, errors, state
  transitions and event payloads. Treat REST, WebSocket, MQTT, webhooks,
  persisted records and supported theme formats as compatibility boundaries.
  Add focused contract tests when either side changes.
- Preserve the queue store's stale-response protection and refresh on
  WebSocket reconnect. Consider ordering, duplicate events, stale data and
  partial failures for other asynchronous state flows as well.
- Handle expected errors at the appropriate boundary. Do not turn unexpected
  failures into successful responses or silently hide safety-relevant errors.
  Log useful context without credentials, sensitive prompts or personal data.
- For optional AI services, identify what leaves the installation, obtain
  appropriate consent and retain a manual path. Generated output is untrusted;
  it must not automatically execute machine commands.

## UI and design openness

- Use existing reusable components and theme variables where appropriate.
  Prefer semantic roles and tokens over new hard-coded visual assumptions.
  Do not predetermine a future brand or component library.
- Preserve theme-file validation and existing browser selections. When theme
  variables change, keep backend and frontend contracts aligned and test
  compatibility. Check readable contrast, focus visibility, labels, keyboard
  access and narrow screens, including error and disabled states.

## Verification

Add focused automated tests for behavior introduced or fixed, including
failure paths and compatibility at affected boundaries. Do not test a real
device automatically. Also select the relevant [manual test scenarios](manual-testing.md),
record what was actually checked and explicitly note unavailable checks.

Existing commands, from the repository root, after installing the project's
declared dependencies:

```sh
(cd backend && python -m pytest)
```

```sh
(cd frontend && node --test tests/*.test.mjs)
(cd frontend && npm run typecheck)
(cd frontend && npm run build)
```

Run these commands from the repository root. The Node test runner must support
TypeScript type stripping for the `.ts` imports used by these tests; use a
compatible Node version and installed frontend dependencies. There is
currently no frontend `test` package script or repository CI workflow. A
future CI gate should run backend tests, frontend tests, typecheck and build,
without connected hardware. Check available tooling before introducing a
workflow or new dependencies.

## Local ShapeBuddy development

`mise run install` installs the backend and frontend dependencies, clones the
[ShapeBuddy source repository](https://github.com/prclm/shape-journey) into
`../shape-journey` if absent, and builds its API image. An existing checkout
is used as-is and is not updated. Set `SHAPEBUDDY_SOURCE_DIR` to use another
checkout. `mise run shape-buddy-install` runs only the ShapeBuddy installation.

`mise run backend-dev` also runs `shape-buddy-run`, which builds the image if
necessary, starts the service with Docker Compose and waits for its health
endpoint. It configures the local backend to use ShapeBuddy at
`http://127.0.0.1:18001`, or the port in `SHAPEBUDDY_HOST_PORT`. Docker,
Compose, network access for the initial
checkout/build and the four `SHAPEBUDDY_AI_*` settings described in
[deployment.md](deployment.md#optional-shape-buddy-provider) are required.
Set the provider variables using Codespaces secrets or another secret manager;
`mise.toml` does not set them. A failed service start prevents the backend task from
starting; for backend development without ShapeBuddy, start uvicorn directly
without setting the motif provider.

The Compose profile publishes the unauthenticated service on loopback,
accessible to local users and processes. Do not expose the
service publicly. The configured AI provider must be reachable from the
container; actual refinement or generation requests can incur charges.
After changing provider settings, rerun `mise run shape-buddy-run` to
recreate the service if necessary. Stop it without deleting persisted data:

```sh
mise exec -- docker compose --profile shapebuddy stop shapebuddy
```

If another service owns the configured port, stop that service or select
another port before starting ShapeBuddy. Do not remove a volume if its
persisted sessions must be kept.
