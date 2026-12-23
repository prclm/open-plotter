# Manual feature testing

These scenarios complement automated tests. They describe what a person can
check, not evidence that a check was performed. Use synthetic data and a
dedicated test installation. Never point a simulated test at a production
plotter or broker.

## Selection, safety and evidence

- For a change, the author selects scenarios affected by the changed features
  and risks; the reviewer checks that selection. If no manual check is useful,
  explain why in the PR. Update scenarios when behavior changes.
- Before a release, the release owner selects the **Smoke** scenarios below,
  plus scenarios affected by the release. They record failures and checks not
  run. Hardware is conditional on availability, explicit approval and the
  hardware procedure below; unavailable hardware is **not run**, not passed.
- **No hardware** means a disconnected installation and no machine commands.
  **Simulated device** requires an isolated backend with a fake transport or
  equivalent controlled test double. The repository's backend tests include
  fake transports, but do not provide a packaged interactive browser
  simulator. If no suitable interactive simulation is available, mark those
  scenarios not run and cite automated evidence separately.
- Never automatically probe unknown commands or run a real cut in CI. A
  software stop is not a physical emergency stop; buffered commands may still
  execute after pause or cancel. Command progress is not confirmation of
  physical execution.

For each run, record the scenario ID, commit or release, date, tester, relevant
browser/OS or simulator and version, device/model/firmware if applicable,
result (**pass**, **fail**, **not run**, or **not available**), observed
outcome, and an issue or PR reference if needed. Record the reason for
unperformed checks. Keep logs free of credentials, private prompts, personal
data and sensitive device details; do not put such data in public reports.
Record automated test results separately. An example:

```text
Scenario: MAN-SVG-01
Version: <commit or release>  Date: <date>  Tester: <identifier>
Environment: <browser/OS and disconnected or simulator details>
Result: pass | fail | not run | not available
Observations / reason: <brief outcome>  Reference: <issue or PR, if any>
```

## Scenarios

### MAN-START-01 — startup and connection status

**Risk:** high. **Smoke:** yes. **Environment:** no hardware; configured test
server. **Automated relation:** `backend/tests/test_api_serial.py`.

1. Start the application using the documented deployment or development
   setup; open the UI and visit Dashboard, Files, Jobs and Settings.
2. With no device connected, check the device status and attempt to open Files
   and prepare an SVG preview. If an API key is configured, first try an
   incorrect key, then the correct one and reload.
3. Stop or disconnect the test backend while the UI is open; restore it.

**Expected:** Pages load while the server is available, the device is shown as
disconnected, protected requests reject an incorrect key, and a backend outage
is distinguishable from device disconnection. After reconnection the interface
recovers without claiming a device is connected.

### MAN-SVG-01 — file, preview and transforms

**Risk:** high. **Smoke:** yes. **Environment:** no hardware.
**Automated relation:** `backend/tests/test_svg.py` and
`backend/tests/test_chat_preview.py`.

1. Upload or paste a small asymmetric SVG with known dimensions, for example
   a rectangle with an off-center path. Select it in Files.
2. Apply scale, rotation, mirroring and offsets one at a time; compare preview
   orientation and displayed size with the expected geometry. Select or add
   a material narrower than the transformed design.
3. Paste an asymmetric SVG with nested `translate` and negative `scale`
   attributes and known millimetre dimensions; compare the preview's
   orientation and size with its expected geometry. Try an SVG with a CSS
   transform and verify it is rejected.
4. Try malformed SVG, then delete a disposable test file.

**Expected:** A valid file and transformed preview are displayed; changes
match the settings and an out-of-bounds design produces an understandable
error. Invalid input is rejected without adding a usable file; deleting a
test file removes it from the list. No device motion is involved.

### MAN-JOB-01 — queue and job lifecycle

**Risk:** high. **Smoke:** yes, if an interactive simulated device is
available. **Environment:** simulated device with controllable write delay.
**Automated relation:** `backend/tests/test_jobs.py`.

1. Connect the fake device, prepare a known SVG and submit a job. While it is
   running, add another job and observe Dashboard and Jobs.
2. Pause the active job, verify its progress stops, resume it, then cancel it.
   Remove a queued job and inspect history and status.
3. If a last job is available, use replot and verify a new job is listed;
   check that loading its source and settings is offered where applicable.

**Expected:** Queue, active state and history agree; pause, resume, cancel and
queued removal are reflected in the UI. Replot creates a distinct job rather
than silently altering history. Progress represents sent lines, not confirmed
physical completion. Use a slow enough fake transport to observe transitions.

### MAN-RECOVERY-01 — disconnect and restart

**Risk:** high. **Smoke:** yes, if an interactive simulated device is
available. **Environment:** simulated device that can inject read/write errors and
disposable persistent data.
**Automated relation:** `backend/tests/test_jobs.py` and
`backend/tests/test_api_serial.py`.

1. Start a slow simulated job; interrupt the fake connection and observe the
   UI and job history. Restore the connection without resubmitting the job.
2. With another simulated job running or queued, abruptly terminate the
   isolated backend process, restart it and reload the UI. Do not perform
   this exercise with a real device.
3. Disconnect and reconnect the browser's network or WebSocket, then compare
   the visible queue with the server's queue.

**Expected:** Failures or interruption are visible; jobs still recorded as
queued, running or paused after the abrupt termination are marked failed on
restart, and no new job is silently submitted. A graceful shutdown can instead
cancel an active job before restart.
After reconnection the queue refreshes rather than leaving a stale snapshot.
Do not infer physical position or completed cutting from these states.

### MAN-CONTROL-01 — manual controls and input

**Risk:** high. **Smoke:** no. **Environment:** no hardware for UI checks;
simulated device for command effects. **Automated relation:**
`backend/tests/test_api_serial.py`, `backend/tests/test_jobs.py` and
`frontend/tests/dashboard-controls.test.mjs`.

1. On the Manual Control page with the device disconnected, inspect the enabled
   states of jog, knife, home and pressure-test controls. Focus a text input and
   press arrow keys.
2. Connect a fake device, enter invalid jog step, speed and force values and
   attempt the corresponding actions. With a simulated active job, inspect
   which controls are disabled.
3. Using the fake transport's captured output, exercise one valid jog and
   compare it with the requested direction and step. Open Dashboard and confirm
   that manual controls are absent and arrow keys do not send jog commands.
   With a simulated active job, check that its pause/resume and stop actions
   remain available on Dashboard.

**Expected:** Disconnected/busy restrictions are visible where implemented,
typing in an input does not jog, invalid values produce understandable errors
and no invalid command, and the valid action sends the expected simulated
command. Client controls are not evidence of server-side authorization.

### MAN-UI-01 — accessibility and responsive layout

**Risk:** medium. **Smoke:** yes. **Environment:** no hardware; desktop
browser and narrow viewport. **Automated relation:** frontend typecheck and
component tests do not replace these manual checks.

1. Navigate primary pages, forms and dialogs using only keyboard; inspect
   visible focus, labels, ordering and error messages. Try browser zoom and a
   narrow mobile-sized viewport.
2. Inspect normal, disabled, warning and error states for legibility and
   contrast. Use a screen reader for the principal navigation and form flow
   when one is available.

**Expected:** Controls are reachable and identifiable, focus remains visible,
content and errors remain understandable, and essential actions do not require
horizontal scrolling or a pointer. Record any unavailable assistive-technology
check separately.

### MAN-THEME-01 — appearance and recovery

**Risk:** medium. **Smoke:** no. **Environment:** no hardware; disposable
browser storage and optionally a test server theme.
**Automated relation:** `frontend/tests/theme*.test.mjs` and
`backend/tests/test_themes.py`.

1. In Settings, preview theme overrides, leave without applying and return.
   Apply an override, reload, then reset it.
2. If a server theme is configured, select it, refresh the list and apply it.
   Test an invalid theme file in an isolated themes directory.

**Expected:** Unsaved preview is discarded; applied selection persists and
reset restores defaults. Valid server themes can be selected; invalid files
are not offered. Existing saved themes remain usable as documented. Do not
use a production theme directory.

### MAN-AI-01 — optional AI workflow

**Risk:** medium. **Smoke:** no. **Environment:** no hardware; disabled AI
or an isolated fake motif service and fake provider with synthetic prompts.
**Automated relation:** `backend/tests/test_motifs.py`,
`backend/tests/test_chat_preview.py` and `frontend/tests/shape-journey.test.mjs`.

1. Enter a synthetic idea on Dashboard and open ShapeBuddy. Check that the
   idea is carried over. With the service disabled, check its status and that
   reloading loses the in-memory idea without sending it.
2. With the fake service, create and refine a brief, approve its exact
   revision, and generate multiple candidates. Change the brief and confirm
   it requires a new approval while old results remain associated with their
   original revision. Switch between filled SVG and cut paths; inspect a shape
   with an interior cutout in both views. After questions and after generation,
   edit features, pose and style directly; approve the new revision without
   further questions and confirm prior generations keep their original brief.
   Select a material color and a custom
   color; confirm the design changes color but the SVG and cut paths do not.
   Expand findings to inspect the original image, mask and diagnostic image.
   Open the filled, cut-path and diagnostic views full-screen; zoom, scroll,
   drag in both directions with mouse and touch, scroll using arrow keys, reset
   to fit and close with Escape and keyboard. Verify the dialog reaches all
   edges of the browser viewport.
3. Reprocess one candidate, review its run and the real Open Plotter cut-path
   preview, then explicitly save one candidate with an edited name. Confirm
   no other candidate is saved and no job is created.
4. Simulate a lost response and reload. Confirm the saved request key is
   looked up, no provider request is repeated, unknown outcomes and
   cancellation requests are clear, and storage failure prevents a new
   request. Check the warning above the workflow and the collapsed request
   details at the bottom. Request deletion of a disposable session with an uncertain
   operation. Confirm it remains read-only and its deletion remains tracked,
   while another design can be started without repeating the old request.
   Reconcile the uncertain outcome only with independent provider evidence,
   then check the deletion outcome.
5. Leave without saving, then repeat and use the explicit save action. Test a
   provider error or unavailable provider where feasible.

**Expected:** Idea handoff, explicit approval, individual saving, view
switching, on-demand findings and recovery work without starting a job.
Cancellation is not presented as confirmed until the service confirms it.
No secret or private content is sent to a provider. The manual SVG workflow
remains available.

### MAN-MATERIAL-01 — material colors

**Risk:** low. **Smoke:** no. **Environment:** no hardware; a disposable test
database with an existing colorless material and a sample SVG.
**Automated relation:** `backend/tests/test_svg.py` and
`frontend/tests/shape-journey.test.mjs`.

1. In Settings, set, change and clear the existing material's color. Create
   another material with a color and reload.
2. Select the colored material in Files and inspect the cut-path preview with
   both light and dark colors.
3. In ShapeBuddy, select the material and then a custom color for a candidate.

**Expected:** Colors persist when saved, legacy materials remain valid without
a color, and preview paths remain visible. Color changes only the display, not
the SVG, conversion parameters, jobs or any device behavior.

### MAN-INTEGRATION-01 — notifications and API errors

**Risk:** medium. **Smoke:** no. **Environment:** simulated device and
isolated test broker/webhook receiver; no real machine commands.
**Automated relation:** `backend/tests/test_integrations.py`.

1. Configure a test webhook and, if used, an isolated MQTT broker. Run a
   simulated job and observe its status and completion or failure notification.
2. Make a protected API request without valid credentials; disconnect the
   test receiver and observe the documented delivery behavior.

**Expected:** Events correspond to simulated state, protected requests are
rejected when API-key protection is enabled, and delivery problems do not
justify assuming a cut completed. Do not test MQTT raw commands against a
real device or publish credentials in evidence.

### MAN-OPS-01 — backup and restore

**Risk:** high. **Smoke:** no. **Environment:** isolated deployment and
disposable data; no hardware. **Automated relation:** complements database
and restart coverage in `backend/tests/test_jobs.py`.

1. Create a test file and material, then back up the test data volume using
   [deployment guidance](deployment.md#data).
2. Restore the backup into a separate disposable installation and inspect the
   file, material and job history.

**Expected:** The isolated restore opens and the expected data is present;
it does not connect to a real device or automatically execute an old job.
Never overwrite the original installation while testing recovery.

## Real-hardware procedure

Hardware scenarios are optional when hardware is unavailable, but a release
must record that they were not run. Only a competent operator may perform them
after explicit approval for that session. Confirm the exact model and
configuration, a clear work area, suitable material, safe machine limits and
an accessible physical emergency stop. Stay with the machine. Stop the
exercise if behavior is unexpected. Never infer that a software stop can
remove buffered motion.

### MAN-HW-01 — supervised connection and known test job

**Risk:** high. **Smoke:** conditional on hardware availability and
approval. **Environment:** approved real device and known safe test design.
**Automated relation:** simulated driver and job tests cannot establish
physical behavior.

1. Confirm the correct device and serial settings using
   [hardware setup](hardware-setup.md); connect under supervision.
2. Review a small known design, dimensions, orientation, material and
   settings. Explicitly approve and start one test job.
3. Compare the observed result and size with the preview. Disconnect after
   completion. Record device and firmware and any discrepancies.

**Expected:** The device connects and the supervised result is consistent
with the approved preview within the operator's documented measurement
tolerance. Any discrepancy or uncertain completion is reported, not retried
automatically.

### MAN-HW-02 — supervised pause or cancel

**Risk:** high. **Smoke:** no. **Environment:** approved real device, known
test job, clear working area and physical emergency stop.
**Automated relation:** `backend/tests/test_jobs.py` verifies software behavior
with fakes, not device buffering.

1. Separately approve this exercise and explain that buffered motion can
   continue. Start a known safe test job.
2. Under supervision, request pause or cancel and observe the machine and UI;
   use the physical emergency stop if necessary.

**Expected:** The UI reports the requested software state and the operator
records actual observed device behavior, including any continued buffered
movement or uncertainty. Do not claim that pause or cancel is an emergency
stop or resume automatically after uncertainty.

## Planned features

Material colors (#19), outline cutting (#21), multiple copies (#22), live
preview (#23), SVG editing (#25), path optimization (#40), device profiles
(#41), MCP/n8n workflows (#42–#44, #46–#47) and the driver kit (#48) need
their own acceptance scenarios when implemented. Branding (#45) remains a
separate decision. These references do not imply those features exist today.
