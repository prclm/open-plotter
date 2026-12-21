# Architecture review and quality priorities

This is a static review of the repository, documentation and open issues as
of 2026-12-21. It
is not a security audit or a claim of hardware verification. Priorities identify
proposed follow-up work; they do not imply that a safeguard already exists.
The [development guidelines](development.md) and
[manual scenarios](manual-testing.md) translate this review into everyday
practice.

## Existing foundations

Kutter, Kutraker and Kutsail have documented responsibilities
([architecture](architecture.md)). The injected job store and transport,
driver interface and event bus provide useful seams. Backend tests include fake
transports and job lifecycle cases; frontend tests cover chat, theme and service
worker behavior. The frontend queue store protects against stale refreshes and
refreshes after WebSocket reconnect
([store](../frontend/src/stores/plotter.ts)). Preserve these properties.

## Prioritized findings

### P0: A common boundary for machine-control policy

**Evidence.** Queued jobs, REST console and MQTT commands can write through
different paths ([queue](../backend/kutter/job_queue.py),
[console](../backend/kutraker/routers/console.py),
[MQTT commands](../backend/kutraker/commands.py)). The
[serial manager](../backend/kutter/serial_manager.py) locks individual writes,
not an entire cross-entry-point operation. The UI also sends raw commands.

**Risk and proposal.** Independently implemented checks can diverge, and
individual write serialization is not an operation-level authorization or
exclusion policy. Before adding more control integrations, design a shared
application/device-control boundary for state, permissions, concurrent
operations and explicitly governed raw-command access. Determine how REST,
MQTT, UI and later agents use it; do not rely on UI button state. Preserve
existing API behavior unless a separately reviewed safety change requires
otherwise. #44 owns the safety design; #46 depends on it. #42 is read-only.

**Acceptance for follow-up.** Tests cover each entry point, concurrent
requests, denied and unsupported operations, and errors; policy cannot be
bypassed via a different transport. Document any compatibility change.

### P0: Report uncertain execution and best-effort failures

**Evidence.** The queue's `_safe_pen_up` suppresses write errors
([job queue](../backend/kutter/job_queue.py)). Progress counts framed lines
sent, and the device can continue processing buffered commands after cancel
([job lifecycle](job-lifecycle.md)).

**Risk and proposal.** A reported software state does not establish physical
position, completed cutting or a successful pen lift. Investigate how to
surface failures, disconnection and uncertain outcomes without suggesting a
physical stop or silently retrying an operation. Coordinate semantics with
#44 and #46; retain the physical emergency stop requirement.

**Acceptance for follow-up.** Simulated write failures, disconnects, restart
and repeated requests yield understandable states and do not duplicate
movement automatically. Hardware limitations are explicitly documented.

### P1: Complete protocol and device boundaries

**Evidence.** `return_to_start` parses and emits HPGL in the
[generic job queue](../backend/kutter/job_queue.py); the
[base driver](../backend/kutter/drivers/base.py) supplies HPGL-like pen
commands. [Manual controls](../frontend/src/components/ManualControls.vue)
construct HPGL and assume 40 units/mm and fixed limits. The
[files router](../backend/kutraker/routers/files.py) also fixes speed and
force ranges.

**Risk and proposal.** A new driver alone does not isolate all protocol and
model assumptions. Move protocol-specific operations behind an appropriately
small driver/service contract and distinguish protocol behavior from validated
device profiles. Unknown capabilities must not imply support. Coordinate #41
and #48; preserve current HPGL/HELO behavior and existing configuration.

**Acceptance for follow-up.** A fake non-HPGL driver and multiple device
profiles exercise job execution, manual operations, units, unsupported
capabilities and validation without real hardware; existing HPGL regression
tests and documented behavior remain intact.

### P1: Shared conversion service, not router-to-router coupling

**Evidence.** The [jobs router](../backend/kutraker/routers/jobs.py) imports
conversion parameters and preparation from the
[files router](../backend/kutraker/routers/files.py), which combines HTTP
request access and errors with conversion preparation.

**Risk and proposal.** Future editors, previews and integrations can acquire
parallel conversion logic or HTTP-specific dependencies. Extract an
application-level conversion operation, leaving request validation and HTTP
error translation in adapters. Preview and job preparation should use the
same geometry and effective settings. This is a proposed refactor, not a
claim that existing preview and job results currently differ.

**Acceptance for follow-up.** Regression tests compare preview and job
preparation across transforms, material bounds, units, invalid input and
overcut. Coordinate #21–#23, #25 and #40.

### P1: Explicit contracts for API, events and state

**Evidence.** Frontend [API types](../frontend/src/api/types.ts) are maintained
separately from backend models and dictionary responses; the
[event bus](../backend/kutter/events.py) accepts string topics and dictionary
payloads and awaits subscribers sequentially. The queue store already guards
against stale refreshes.

**Risk and proposal.** Independent representations can drift; slow or failing
subscribers may affect publishers. Evaluate a single authoritative REST
schema with generated or checked client types, and separately define
versioning and schemas for WebSocket, MQTT and webhooks. Decide subscriber
failure and ordering semantics before changing them. Do not remove independent
validation at trust boundaries merely to eliminate duplicated code.

**Acceptance for follow-up.** Contract tests cover response/error shapes,
units and event payloads, ordering/reconnect and compatibility. Test
subscriber failure behavior before and after any change. Coordinate #42,
#43, #44 and #46.

### P1: Interactive testing without a physical plotter

**Evidence.** Backend tests use fake transports, but the
[manual test catalog](manual-testing.md#selection-safety-and-evidence)
identifies that no packaged interactive browser simulator is provided.
Scenarios requiring a connected device therefore cannot currently be performed
interactively without a separately configured test double or real hardware.

**Risk and proposal.** Missing hardware or an interactive fake can block
repeatable manual checks of jobs, reconnection and failure handling. Evaluate
an explicitly enabled, isolated simulator using a fake transport, with
controllable delay, disconnects and errors, and clear simulated-state
indicators. It must not discover, open or send commands to a real serial
device. This would make these UI flows repeatable without physical motion,
while remaining distinct from real-device verification.

**Acceptance for follow-up.** Document startup and reset of the simulator;
verify job and disconnect scenarios against it and test that simulator mode
cannot access real hardware. Record simulated and real-hardware results
separately.

### P2: Design openness and accessible themes

**Evidence.** [Theme variables](../frontend/src/theme.ts),
[Tailwind mapping](../frontend/tailwind.config.js) and
[shared classes](../frontend/src/style.css) offer a starting point. The
backend separately maintains a
[theme allowlist](../backend/kutraker/routers/themes.py); components also use
visual utility classes directly.

**Risk and proposal.** Independently maintained theme contracts can drift,
and visual decisions embedded in features are harder to replace. Introduce
semantic tokens and reusable accessible primitives incrementally, not a
premature brand or component library. Use a shared contract or compatibility
tests while retaining validation on both sides. Preserve existing server
theme files and saved browser selections.

**Acceptance for follow-up.** Existing themes still load and recover; contract
tests detect incompatible variable changes; manual checks cover contrast,
focus, keyboard and mobile layouts. #19 is a future feature, not existing
material-color support.

### P2: Repeatable quality gates and operational readiness

**Evidence.** Automated backend and frontend tests exist, but there is no
frontend test script or repository CI workflow. Existing
[frontend documentation](frontend.md) historically described automated
frontend tests as absent. The
[roadmap](roadmap.md) describes a historical stack of PRs.

**Risk and proposal.** Undocumented or inconsistent checks make regressions
and stale documentation easier. Document executable commands, add a
hardware-free CI gate as separately scoped work, and maintain focused tests
for integration boundaries and failure paths rather than adopting arbitrary
coverage targets. This would provide reproducible feedback on each change.
Update the roadmap and docs as features change. Check
backup/restore, migrations, observability without secrets, dependency
maintenance and licensing, performance with representative SVGs, supported
hardware claims, privacy and accessibility as part of release readiness.

**Acceptance for follow-up.** A clean environment can run the documented
checks; CI runs backend and frontend tests, typecheck and build without
hardware; release records distinguish automated, simulated and real-device
evidence. Review license and dependency implications for #40.

**Review-environment limitation.** Dedicated automated review and secret
scanning tools were unavailable during this review; that does not establish
their availability in other environments. Evaluate supported repository or CI
checks for both, and document their configuration and any gaps. These checks
would improve review consistency and help detect accidentally committed
credentials. A limited pattern check is not equivalent to a dedicated scan.

## Open issue alignment

| Issues | Review implications |
|---|---|
| #19 | Material color is planned; use semantic theme/preview contracts. |
| #21, #22, #23, #25 | Outline, placement, live preview and editing need shared geometry, state and clear manual acceptance scenarios. |
| #40 | Evaluate path optimization separately, including geometry fidelity, cutting order, dependency footprint and licenses. |
| #41, #48 | Coordinate device profiles with protocol-driver contracts and simulated conformance tests. |
| #42, #43 | Read-only MCP and n8n documentation need explicit API, authentication and event semantics; neither implies unattended cutting. |
| #44, #46 | Define safety and approval across all machine-control paths before approved agent execution. |
| #45 | Branding remains a separate decision; do not bake a future name or design into contracts. |
| #47 | Optional AI onboarding depends on #41 and #44; consent, uncertainty and supervised checks are essential. |

These are references to future work, not claims that the features exist.
