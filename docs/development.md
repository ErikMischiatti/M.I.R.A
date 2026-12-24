# Development

How to set up, run, validate, and change M.I.R.A. from source. The system
design is in [architecture.md](architecture.md); runtime options are in
[configuration.md](configuration.md). Contributor and agent rules for the
codebase are in [`mira/AGENTS.md`](../mira/AGENTS.md).

**Contents:** [Environment](#environment) · [Running](#running) ·
[Repository layout](#repository-layout) · [Validation](#validation) ·
[Tests](#tests) · [Dependencies](#dependencies) · [Conventions](#conventions)

## Environment

Supported: Python 3.12 on Linux (the only combination CI validates;
`requires-python` is `>=3.12,<3.13`). Qt needs the EGL runtime; on Ubuntu,
`sudo apt-get install libegl1 libpulse0` if PySide6 fails to load.

```bash
git clone https://github.com/ErikMischiatti/M.I.R.A.git M.I.R.A.
cd M.I.R.A.
python3.12 -m venv venv
venv/bin/python -m pip install --requirement requirements.txt
```

`requirements.txt` installs the package in editable mode with the `dev` extra,
constrained to the exact versions in `constraints.txt`. The editable install is
what makes `import mira` independent of the working directory: without it the
package resolves only when the repository root happens to be on `sys.path`
(true for `python -m ...` run from the root, false for the `pytest` console
script or any other directory).

Editable mode keeps source edits live. Reinstall after dependency or packaging
metadata changes, or after moving the repository; a source-only `git pull`
needs no reinstall.

Camera capture and person detection are optional and not part of that install
or of CI. To develop or try them, add the `camera` extra (OpenCV and numpy);
`constraints.txt` records the tested versions:

```bash
venv/bin/python -m pip install --constraint constraints.txt --editable ".[dev,camera]"
```

Local voice activation (wake word, Silero speech detection) is the optional
`voice` extra, also outside CI; its models are separate downloads
([configuration.md](configuration.md#voice-engine-and-models)). Tests never
need it: they use fake engines, and the few that exercise the real models
skip when they are not installed.

```bash
venv/bin/python -m pip install --constraint constraints.txt --editable ".[dev,voice]"
```

For a runtime-only editable install within the supported ranges, without the
tested lock or pytest:

```bash
venv/bin/python -m pip install --editable .
```

## Running

```bash
venv/bin/python -m mira.main                          # rule-based engine
MIRA_INTENT_ENGINE=llm venv/bin/python -m mira.main   # local Ollama engine
```

### Launcher

`bin/mira` runs the application with the repository's `venv` from any working
directory, and prints setup instructions if `venv` is missing. Link it onto
`PATH` once:

```bash
ln -s "$PWD/bin/mira" ~/.local/bin/mira
mira
MIRA_INTENT_ENGINE=llm mira
```

The launcher resolves the repository through the symlink, so source-only pulls
need no launcher update; moving or renaming the repository requires recreating
the symlink. It preserves the caller's working directory, which the desktop
actions use for the `current` alias and relative paths (see
[configuration.md](configuration.md#desktop-actions)).

### Notch launchers

`mira` and `mira-notch` are two ways into one M.I.R.A. runtime per user.
The first one started becomes the runtime; a later one asks it to show its
surface and exits immediately (`[mira] connected to the running M.I.R.A.
(pid …)`), so starting `mira-notch` while `mira` runs adds the notch to it,
and the other way round. `mira-tune` is the standalone tuning tool and is
not part of that runtime. All use the same `venv` and symlink resolution:

| Command | Script | Runs |
|---|---|---|
| `mira` | `bin/mira` | `python -m mira.main`: show the main window (starting the runtime if needed). Closing the window ends the runtime unless a notch is open. |
| `mira-notch` | `bin/mira-notch` | `python -m mira.main --notch`: show the notch (starting the runtime if needed), with the saved configuration and real task, device and connectivity notices; double-click opens the main window, closing it leaves the notch running. Quit from the notch's own controls (right click) or Ctrl+C. |
| `mira-tune` | `bin/mira-tune` | `python -m mira.ui.notch --tune`: a standalone notch (no application behind it) with its tuning window, which changes it live, previews notices and eye cues, and can Save, Reload and Reset defaults. Closing the window quits. |

In a running M.I.R.A., `M` (in its windows, outside text fields) or
`Ctrl+Alt+M` (anywhere) toggles listening: the notch opens and shows the
microphone's real waveform. With wake-word activation chosen in the
settings, saying the wake phrase does the same. A finished utterance is
logged as `[listening] off: utterance ready (duration, samples, source)`;
nothing transcribes it yet. Automated tests never open a microphone; they
use fake capture backends.

`python -m mira.ui.notch --notch-only` still shows the standalone notch
without the tuning window, for development; it has no application and so no
real notices.

```bash
ln -s "$PWD/bin/mira-notch" ~/.local/bin/mira-notch
ln -s "$PWD/bin/mira-tune" ~/.local/bin/mira-tune
mira-tune --config /tmp/notch-experiment.json   # any other configuration file
```

The configuration file and its rules are in
[configuration.md](configuration.md#notch).

The runtime's lock and socket live in `$XDG_RUNTIME_DIR/mira` (else a
private `/tmp/mira-<uid>`); a crash needs no cleanup. Tests point
`XDG_RUNTIME_DIR` at a fresh directory each (`tests/conftest.py`), so they
never reach a MIRA you are running.

The system notices need, at run time: the kernel's
uevent netlink socket (USB), `pw-dump` from PipeWire (audio devices) and
NetworkManager on the system bus (connectivity). Each is optional. Tests use
fakes for all of them and never need a device, an audio server, a bus or an
X server.

## Repository layout

```text
mira/
├── domain/       # technology-independent vocabulary, scheduler/camera/detector ports, presence, micro-motions, playback
├── domain/       # technology-independent vocabulary, scheduler/camera/audio ports, micro-motions, playback, voice synthesis
├── memory/       # session retention
├── messaging/    # synchronous event bus
├── actions/      # contracts, execution policy, registry, executor, handlers
├── cognition/    # rule and optional local-LLM inference, response building
├── core/         # turn, activity, interaction, and behavior orchestration; camera capture, human perception
├── adapters/     # Qt scheduler, OpenCV camera and OpenCV person-detector implementations
├── core/         # turn, activity, interaction, and behavior orchestration; camera capture; voice policy
├── adapters/     # Qt scheduler, OpenCV camera and Qt audio output implementations
├── application/  # construction and wiring
├── ui/           # Qt window, chat panel, debug drawer, face/ rendering
├── config/       # packaged expression profiles
├── sounds/       # packaged UI sounds (rendered by scripts/generate_sounds.py)
└── main.py       # process entry point
bin/mira          # launcher script; bin/mira-notch (ambient notch), bin/mira-tune (tuning)
scripts/          # architecture checkers; generate_sounds.py renders mira/sounds/
bin/mira          # launcher script
scripts/          # architecture checkers; voice_demo.py (standalone voice demo)
tests/            # pytest suite
docs/             # technical documentation
```

Each package's allowed dependencies are in
[architecture.md](architecture.md#2-layer-map).

## Validation

Run the full baseline before submitting a change:

```bash
venv/bin/python -m compileall mira
venv/bin/python scripts/check_layering.py
venv/bin/python scripts/check_state_authority.py
QT_QPA_PLATFORM=offscreen venv/bin/python -m pytest
venv/bin/python -m pip check
git diff --check
```

CI (`.github/workflows/ci.yml`) runs the first four on Ubuntu 24.04 with
Python 3.12 after installing through `requirements.txt`. No linter or type
checker is configured.

`QT_QPA_PLATFORM=offscreen` lets Qt tests run without a display. UI changes
still need a manual check: startup, chat submission, face state changes, debug
drawer open/close without resizing the window, and stable eye proportions when
resizing. LLM changes need rule mode, LLM mode, and a forced timeout
(`MIRA_OLLAMA_TIMEOUT_S=1` with Ollama stopped) checked for a clean fallback
and a responsive UI.

## Tests

`pyproject.toml` sets `testpaths = ["tests"]`, so `pytest` collects the same
suite from any directory. `tests/conftest.py` clears `MIRA_*` environment
variables for every test, so a developer's shell settings cannot leak in.

Tests are grouped by boundary rather than by file:

| Area | Examples |
|---|---|
| Architecture rules | `test_layering.py`, `test_activity_state_authority.py`, `test_memory_messaging_boundaries.py` |
| Composition and lifecycle | `test_application_composition.py`, `test_runtime_lifecycle.py`, `test_runtime_paths.py` |
| Scheduling | `test_scheduler.py`, `test_scheduler_contracts.py`, `test_qt_scheduler_adapter.py`, `test_brain_async_contract.py` |
| Cognition | `test_rule_intent_engine.py`, `test_llm_intent_engine.py`, `test_session_context_builder.py`, `test_response_builder.py` |
| Actions | `test_action_executor.py`, `test_action_execution_policy.py`, `test_action_contract_consistency.py`, `test_desktop_actions.py` |
| Embodiment | `test_embodiment_*.py`, `test_micro_motion*.py`, `test_face_*.py`, `test_expression_store.py` |
| Camera | `test_camera_*.py`, `test_opencv_camera.py` |
| System events and notices | `test_system_event_adapters.py`, `test_notice_producers.py`, `test_usb_device_notices.py` |
| Device information | `test_device_info_service.py`, `test_adb_provider.py`, `test_device_info_providers.py`, `test_device_info_notch.py` |
| Notice priority | `test_notice_priority.py`, `test_notice_priority_notch.py` |
| Countdown timer | `test_countdown_timer.py`, `test_notch_timer.py`, `test_timer_sound.py` |
| Unified notch | `test_notch_unified.py` (the twelve integration scenarios, the timer as a band owner) |
| Human perception | `test_perception_*.py`, `test_human_perception.py`, `test_presence_stabilizer.py`, `test_opencv_person_detector.py` |
| Voice | `test_vocal_synthesis.py`, `test_voice_controller.py`, `test_qt_audio_adapter.py` |
| Memory and messaging | `test_memory_contracts.py`, `test_messaging_contracts.py` |

Shared test doubles live in `tests/doubles.py` (covered by
`test_shared_fixtures.py`); `tests/layering_harness.py` supports the checker
tests. `ManualScheduler` from `mira.domain.scheduler` drives full turns
deterministically without a Qt event loop. No test contacts a real Ollama
server, and no test opens a webcam or needs OpenCV: `tests/camera_doubles.py`
provides a scripted `CameraSource`, and the adapter tests replace
`cv2.VideoCapture` with a fake. Likewise `tests/perception_doubles.py` provides
a scripted `PersonDetector`, the detector adapter tests replace OpenCV with a
fake backend, and the few tests that exercise real OpenCV skip when it is
absent. No test downloads a model. The camera and perception lifecycle tests
use real threads, synchronized on events rather than sleeps, and should be
run repeatedly after threading changes:

```bash
for i in $(seq 25); do QT_QPA_PLATFORM=offscreen venv/bin/python -m pytest -q -p no:cacheprovider \
  tests/test_camera_capture.py tests/test_human_perception.py | tail -1; done | sort | uniq -c
```

No test needs speakers: the voice tests use a recording `AudioOutput`, and the
Qt audio adapter tests play only silence and accept a machine without a sound
card. After voice changes, listen to `scripts/voice_demo.py` and start the app
with `MIRA_VOICE=1`: a greeting at start, one short reaction per response, no
overlap when sending messages quickly, and a clean exit.

A physical camera needs a manual check after camera changes: the app starts
with `MIRA_CAMERA=1`, the debug drawer reports `active` with a sane size,
quitting releases the device (another application can open it afterwards), and
an invalid `MIRA_CAMERA_DEVICE` or a camera held by another application reports
`unavailable` while the rest of the app keeps working.

USB device notices need a manual check after changes to the USB source,
the producers or the notch's notice path. The tests use a fake kernel
(`tests/usb_doubles.py`: a sysfs tree and a socket pair), so only a real
plug proves the kernel side. Quit any running MIRA first — a second launch
only forwards to the running runtime, whose environment is the one that
counts — then start it with the USB debug log, keeping only MIRA's own
device and notice lines:

```bash
MIRA_DEVICE_MONITOR_DEBUG=1 venv/bin/python -m mira.main --notch 2>&1 \
  | grep --line-buffered -E '^\[(devices|notices)\]' | tee usb-check.log
```

Ctrl+C quits through the orderly shutdown. Expected timings: an arrival
shows about 0.8 s after the device is ready, an unplug about 2.5 s after it
happens, and a notice stays `notice_duration_ms` (4 s by default).

| # | Scenario | Do | Expect |
|---|---|---|---|
| 1 | Android smartphone | Plug in an unlocked phone; select *File transfer* | One expansion: phone symbol, "<name> connected", a brief smile; one `[devices] connected …: smartphone` line. After 4 s the notch is as before. Unplug: "<name> disconnected", same symbol, no smile. |
| 2 | USB storage | Plug in a USB stick, wait, unplug | Storage symbol, "<name> connected"; later "<name> disconnected". No disconnect from mounting or the file manager opening. |
| 3 | Rapid reconnect | Unplug and replug the phone in the same port within about 2 s; then do it 5 times in a row | Nothing at all, or — if a replug took longer than 2.5 s — a disconnect then a connect, never a burst. `[devices]` shows every remove and add. |
| 4 | USB mode switching | With the phone connected, switch *File transfer* → *PTP* → *USB tethering/No data transfer* → *File transfer*, a few seconds apart; with developer options, toggle *USB debugging* | Nothing for switches between phone modes. From *No data transfer* (shown as an unknown USB device, named) to *File transfer*: once, "<name> connected" with the phone symbol. Note the time between `disconnected` and `connected` lines; above 2.5 s the switch shows as a disconnect and a connect. |
| 5 | Connected during startup | (a) Leave the phone plugged in and start MIRA; (b) plug it in while MIRA is starting | (a) A `present at start …` line and no notice; unplugging later announces it. (b) Either the same as (a), or one arrival if it was still configuring (`configuring at start …`). Never two. |
| 6 | Unplugged during the notch animation | Plug in, and unplug while the notch is still expanding or showing "connected" | About 2.5 s after the unplug the content becomes "<name> disconnected" (or, within the first 0.8 s, nothing at all is shown); the notch collapses 4 s later. No stuck expansion, no error. |
| 7 | Monitoring disabled | Start with `MIRA_DEVICE_MONITOR=0` | `[notices] USB device monitoring disabled`; plugging shows nothing. |

Without hardware, mira-tune's *Phone connected*, *Phone disconnected* and
*Storage connected* previews go through the same presenter and eye path.

**Notice priority, without hardware (mira-tune).** *Previews → Device
scenario* plays scripted sequences on the real presenter and eyes, on real
time (default notice duration 4 s; replaying a scenario cancels the one
running). Expected, by eye:

| Scenario | Expect |
|---|---|
| Connect, then info | "Google Pixel 8 connected" with the phone symbol and one brief smile; after ~1 s the same notice becomes "Pixel 8" + "84% · Charging" (reading in a quieter tone), no second smile, and stays its full time again. |
| Battery after expiry | The arrival shows and closes; ~1 s after the notch is compact again it reopens once with "Pixel 8" + "84% · Charging", without a smile. |
| Connect, then unplug | The arrival shows; after 1.5 s it is replaced by "Google Pixel 8 disconnected", no cue; it closes 4 s later. No stale "connected" afterwards. |
| Device while listening | The eyes and notch go to listening at once; the phone (at 0.8 s) and its information (at 2 s) do **not** appear and the eyes do not smile; when listening ends (at 4.5 s) the notch stays open without a collapse and shows "Pixel 8" + "84% · Charging" with one smile. |
| Two devices | The phone shows; the stick, 0.3 s later, waits; after the phone's 4 s the stick follows, the notch open throughout, one smile each. |
| Long name | "Samsung Galaxy S24 …" — the name shortened, then "57% · Discharging" whole; nothing overlaps the symbol or leaves the notch. |

Also check: an error preview (*Task failed*) during *Listening* (Activity
row) takes the band and shows the cross eyes; *Idle* afterwards brings back
anything that waited; *Thinking* holds notices back like *Listening*. Right
click to open the controls, then play *Connect, then info*: nothing shows
under the controls, and the phone appears when they close (use one, right
click again, or move the pointer away for 1.5 s). Hover alone changes
nothing. With the controls open, *Task failed* closes them and shows the
error with the cross eyes. A long *Listening* (half a minute) followed by
*Idle* still brings back a device that connected at its start.

**Shutdown.** Start `mira`, then from another terminal `kill -TERM <pid>`:
the log ends like Ctrl+C (no traceback), the process exits with status 0,
`$XDG_RUNTIME_DIR/mira/runtime.sock` is gone and `pgrep -x pw-dump` shows
no orphan. With an adb phone connected, stopping MIRA right after plugging
it in returns at once rather than after adb's timeout.

**Device information (optional, M2).** The providers are tested with
scripted `adb` and `upower` output and a fake sysfs (`tests/adb_doubles.py`,
`tests/usb_doubles.py`); a real phone needs a manual check. Start MIRA with
the debug log as above; the `[devices] adb: …` / `[devices] upower: …`
lines say what each provider read or why it read nothing. Nothing here is
required: without it MIRA shows the connection notice only.

*Android, battery through adb.* Needs, on the computer, `adb`
(`sudo apt install adb`; MIRA never installs it) and permission to the
phone's USB device (Ubuntu's `adb` package ships the udev rules; otherwise
adb lists the phone with "no permissions"); on the phone, *Developer
options → USB debugging* on, and the computer authorized ("Allow USB
debugging?" → Allow).

1. Without USB debugging: the phone offers no debug interface, MIRA runs
   no command and shows only "<name> connected".
2. With debugging but not yet authorized: "<name> connected", and the log
   says the phone has not authorized this computer. Tap *Allow* within
   about a minute: the notch shows "<model> — Battery N% — <state>".
   After a minute without *Allow*, MIRA stops asking until the next plug.
3. Verify the reading against the phone itself (status bar, or Settings →
   Battery) and against adb directly:
   `adb shell dumpsys battery | grep -E '^ +(level|scale|status|present|AC powered|USB powered):'`
   (status 2 charging, 3 discharging, 4 not charging, 5 full). Use
   `adb devices` without `-l` and do not share its output: the first
   column is the serial.
4. Charging and discharging: with `MIRA_DEVICE_INFO_REFRESH_S=30`, watch
   the state change. On most phones a laptop port charges ("Charging");
   *Settings → Battery → Charging optimization / limit to 80 %* or a full
   battery gives "Not charging" or "Full". A change of charging state is
   shown on its own; a percentage that only moves is not.
5. Two Android phones at once: each gets its own reading, matched by port.

*iPhone, battery through UPower.* Needs nothing beyond Ubuntu's own
`upower` and `usbmuxd`; the iPhone unlocked and trusting this computer
("Trust This Computer?" → Trust, then the passcode). Check what UPower
itself reads, without serials:
`upower --dump | grep -A12 '^ *phone$' | grep -E 'phone|present|state|percentage'`.
MIRA's notice should match it. Untrusted: UPower lists no phone and MIRA
shows only the connection.

*USB storage capacity.* Plug in a stick: "<name> connected", then
"<name> — <size>" once the disk appears (about a second). Compare with
`lsblk -d -o NAME,SIZE,TRAN | grep usb` (which shows sizes in binary units:
"58.6G" for a "64 GB" stick).

**Diagnostics without serial numbers.** MIRA's `[devices]` lines carry the
port, category, name, vendor:product id and interface classes, never a
serial. The kernel's own messages are serial-free too — use `--kernel`, not
`--udev`, whose events add `ID_SERIAL` from udev's database:

```bash
udevadm monitor --kernel --property --subsystem-match=usb | tee usb-uevents.log
```

What MIRA reads from sysfs for every connected device, without `serial`
(do not use `lsusb -v`, which prints it):

```bash
for d in /sys/bus/usb/devices/*; do
  n=${d##*/}; case $n in *:*|usb*) continue;; esac
  printf '%s %s:%s cfg=%s "%s" "%s" |' "$n" "$(cat $d/idVendor)" "$(cat $d/idProduct)" \
    "$(cat $d/bConfigurationValue)" "$(cat $d/manufacturer 2>/dev/null)" "$(cat $d/product 2>/dev/null)"
  for i in $d/$n:*; do
    printf ' %s/%s/%s(%s)' $(cat $i/bInterfaceClass $i/bInterfaceSubClass $i/bInterfaceProtocol) \
      "$(cat $i/interface 2>/dev/null)"
  done; echo
done
```

Product strings are the device's own and may name its owner (a phone
renamed "Anna's Pixel"); check a log before sharing it.

## Integration lineage

The unified notch is `integration/notch-unified`: the notch foundation, the
device line and the countdown timer, joined by one merge.

```text
origin/main b192ae7
└─ main 5be4131 (+17, local)          micro-motions, camera
   └─ feat/notch-embodiment-ui 48d1ac6 (+55)   notch, runtime, audio, voice activation
      ├─ M1  0bec659  USB detection and stabilization
      │  └─ M2  84ec4d5  device information providers
      │     └─ M3  2f3d1a3  notice priority, name + detail
      │        └─ M4  5940ec4  band floor, thinking in the turn   (fix/notch-notice-floor)
      │           └─ M4.1 e5c8dda  expiration, critical vs band, SIGTERM, cancellation
      │                            (fix/notch-integration-hardening)
      └─ feat/notch-timer 88f6b1b, 102e832   countdown timer
                     ╲
                      merge → integration/notch-unified
```

`validate/m3-timer-integration` and `validate/m41-integration-candidate`
were rehearsals of this merge with an uncommitted copy of the timer; they
are evidence, not part of the lineage. The merge commit lists every
conflict and how it was resolved; `tests/test_notch_unified.py` pins the
semantic part (the timer's panels as content-band owners).

## Acceptance testing of the unified notch

Quit any running MIRA first (a second launch only forwards to it). From
the repository root, with the environment from [Environment](#environment):

```bash
MIRA_DEVICE_MONITOR_DEBUG=1 venv/bin/python -m mira.main --notch 2>&1 \
  | grep --line-buffered -E '^\[(devices|notices|mira)\]' | tee notch-acceptance.log
```

`mira-tune` (`bin/mira-tune`) opens the same notch with the tuning window
and its *Device scenario* previews, for checks that need no hardware.

| Area | Check | Expect |
|---|---|---|
| Timer | Right click → *Timer*; choose 1 min with − / presets; *Start* | The panel closes on start; hovering shows the time left counting down |
| Timer | Let it finish | The notch expands with "Timer done!" and *OK*, the eyes hold a smile, one chime; *OK* collapses it |
| Timer | Pause, resume, reset from the panel | The readout follows; reset returns to choosing |
| USB | Plug in a USB stick | One notice, storage symbol, "<name> connected", then "<name> <size>"; a brief smile once |
| USB | Unplug it | "<name> disconnected" about 2.5 s later, no smile |
| USB + timer | Plug it in while "Timer done!" shows | Nothing until *OK*; then the stick's notice, greeted once |
| Device information | iPhone (below) | "iPhone" + "N% · <state>" matching the phone |
| Voice | Ctrl+Alt+M (or the configured key), speak, stop | The waveform shows; a device plugged in meanwhile appears only after listening ends |
| Errors | mira-tune *Task failed* while "Timer done!" shows, and while the controls are open | The error shows with cross eyes; "Timer done!" returns after it; the controls are closed by it |
| Eyes | Throughout | A smile when a device notice appears (not when it waits), none for a departure or for battery updates; cross eyes for errors |
| Shutdown | `kill -TERM <pid>` (or Ctrl+C, or *Quit*) | Exit status 0, no traceback, `$XDG_RUNTIME_DIR/mira/runtime.sock` gone, no `pw-dump` left (`pgrep -x pw-dump`) |
| Shutdown | Quit right after plugging in an adb phone, or while a timer runs | Returns at once |

**iPhone battery (UPower).** Unlock the iPhone, connect it, accept "Trust
This Computer?" and enter the passcode. Within a few seconds the notch
shows "iPhone" and "N% · Charging" (or Full/Not charging). Compare with
what UPower itself reads, without serial numbers:
`upower --dump | grep -A12 '^ *phone$' | grep -E 'phone|present|state|percentage'`.
Untrusted, UPower lists no phone and only the connection notice appears;
the debug log says so (`[devices] upower: …`).

Offscreen rendering (`QT_QPA_PLATFORM=offscreen`) checks layout and state,
not how the desktop composites the notch; only a live run does that.
Person detection needs a person, so it is checked by hand after detector or
perception changes. Run `MIRA_CAMERA=1 MIRA_PERSON_DETECTION=1` with the debug
drawer open and check:

- **Nobody in view:** "nobody present".
- **Sitting down, facing the camera:** "1 person present" within about a
  second.
- **Moving left, centre and right:** the detection's centre follows. The
  image is not mirrored: x grows toward the image's right, which is the
  user's own left when they face the camera.
- **Leaving:** presence clears within about 1.5 s.
- **A missing `MIRA_PERSON_DETECTION_MODEL` file:** reports `unavailable`,
  and chat keeps working.

## Dependencies

`pyproject.toml` is the single source of direct runtime and development
compatibility ranges. `constraints.txt` records the exact resolution tested on
Python 3.12/Linux; `requirements.txt` only applies it and requests the `dev`
extra. This pins Python package versions on the validated platform; it does not
pin pip or the build backend, or promise identical packages elsewhere.

Dependency upgrades are intentional changes:

1. Change a range in `pyproject.toml` only when support policy changes.
2. In a fresh Python 3.12 environment, resolve without the old constraints:
   `python -m pip install --editable ".[dev]"`.
3. Capture the new set with `python -m pip freeze --exclude-editable` and
   replace the pinned entries in `constraints.txt`, keeping its header.
4. Review direct and transitive version changes.
5. Recreate a clean environment through `requirements.txt` and run the full
   [validation](#validation) baseline before committing.

## Conventions

- Keep changes focused and add tests for changed behavior.
- Respect the layer map; never add an exception to either checker.
- Keep Qt out of every layer except `ui`, `adapters`, and `mira/main.py`.
- Keep long-running work off the UI thread; worker code must not cause side
  effects (see [architecture.md](architecture.md#4-interaction-flow)).
- Register every action with an explicit contract.
- Do not change `mira/config/expression_profiles.json` unintentionally.

## Branch workflow

Use `main` for the verified baseline, `feat/<name>` and `fix/<name>` for
short lived development, `exp/<name>` for experiments, and `integration/<name>`
for temporary reconciliation. No permanent develop branch is needed.
Consult [consolidation.md](consolidation.md) before deleting historical branches.

### Linux notch placement

The first of `mira` and `mira-notch` to acquire the runtime chooses Qt's
platform before creating QApplication. Later requests reuse that process.
The standalone tuner uses the same policy. An existing `QT_QPA_PLATFORM`
(including `offscreen`) wins. Native X11 keeps Qt's default.

On native Linux, `XDG_SESSION_TYPE=wayland` (or `WAYLAND_DISPLAY` when the
session type is unset) plus a nonempty `DISPLAY` selects Qt's ordered
`xcb;wayland` list. Qt tries the X display, normally XWayland, and can fall
back to Wayland if xcb cannot initialize. Without an X display Qt keeps
its default. At least one usable graphical backend is required. Forcing
`xcb` alone disables fallback and may abort startup if unavailable.

Ordinary Wayland top-level windows cannot require absolute desktop
coordinates. A compositor may centre the notch despite a correct monitor
choice and move request. XWayland permits X11 position requests, but window
manager rules, output names and fractional scaling can differ. Check the
actual result on your compositor before relying on it.

Quit the shared runtime first. Run these individually in a desktop terminal,
using Ctrl+C and waiting for exit between launches. A forwarded request
doesn't test a new backend. Skip explicit backends unavailable in your session.

```bash
env | grep -E '^(XDG_SESSION_TYPE|XDG_CURRENT_DESKTOP|DISPLAY|WAYLAND_DISPLAY|QT_QPA_PLATFORM)='
command -v Xwayland
ldd venv/lib/python3.12/site-packages/PySide6/Qt/plugins/platforms/libqxcb.so
QT_QPA_PLATFORM=wayland ./bin/mira-notch
QT_QPA_PLATFORM=xcb ./bin/mira-notch
env -u QT_QPA_PLATFORM ./bin/mira-notch
env -u QT_QPA_PLATFORM ./bin/mira-tune --notch-only
```

Check the reported Qt platform. Repeat the last command with each explicit
backend to compare logical screen geometry, device pixel ratio, primary
and selected screens, preference fallback and requested window bounds.
Compare those bounds with visible placement. The requested rectangle
includes the expanded state even when compact. Use full screen geometry,
including its origin, without multiplying by the device pixel ratio.
Do not adjust saved offsets to compensate for compositor placement.

On Ubuntu, the X path requires an active X server (typically the `xwayland`
package under Wayland) and Qt xcb runtime libraries. Check for missing
libraries with the command above. Common packages include `libxcb-cursor0`,
`libxcb-icccm4` and `libxcb-keysyms1`. A connection failure alone does
not establish that a library is missing.

### WSLg desktop limitations

On WSLg, all three launchers prefer Qt's `xcb` backend when `DISPLAY` is
available and `QT_QPA_PLATFORM` is unset. This allows the notch to request
absolute screen positioning. An explicit platform choice is always preserved.
Install the X11 runtime libraries if Qt cannot load xcb: on Ubuntu,
`sudo apt install libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1`.
Restart the running MIRA runtime after changing its backend; later launchers
reuse that runtime and cannot change its platform.

The existing all-workspace adapter targets Linux X11/EWMH window managers.
It does not pin the WSLg host window to every Windows virtual desktop.
Wayland positioning and Windows desktop membership are controlled by the host
compositor. A successful EWMH request is not proof of Windows desktop pinning.
Qt screen metrics under WSLg may also differ from Windows monitor/DPI metrics;
native host monitor integration remains separate work.

### Native Windows (Python 3.12)

For Windows monitor coordinates, DPI scaling and virtual desktops, run MIRA
with Windows Python rather than through the WSLg remote-window bridge. The
cognitive graph, memory, actions policy and Qt surfaces are shared with Linux;
only runtime/desktop adapters differ. There is no second application state.

From PowerShell in a Windows checkout (or a writable WSL UNC checkout):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c constraints.txt -e ".[dev,windows]"
.\.venv\Scripts\mira-notch.exe
.\.venv\Scripts\mira.exe
.\.venv\Scripts\mira-tune.exe
```

The package supplies these commands on both operating systems. `bin/mira.cmd`,
`bin/mira-notch.cmd` and `bin/mira-tune.cmd` also use `.venv\Scripts\python.exe`
from any caller directory. The Unix `bin/mira*` launchers remain unchanged.
Native Windows uses `%LOCALAPPDATA%\MIRA\runtime` for its election lock and a
short per-user named pipe with Qt's `UserAccessOption`; no TCP port is opened.
The client waits are bounded. Preferences use `%APPDATA%\mira`, honoring the
existing explicit configuration path override.

Qt 6 owns high-DPI conversion. Notch dimensions remain logical pixels, not a
fixed fraction of a particular monitor: applying another Windows scale would
double-scale the UI. Screen choice, origin, resolution and logical DPI changes
recompute its bounds; saved monitor preferences still take precedence.

The optional Windows extra supplies `pyvda` for pinning only the notch HWND
across Windows virtual desktops after the shell has registered its view. It
never pins the whole Python application, switches desktops or moves unrelated
windows. This relies on Windows shell COM interfaces that can change with OS
updates. Failure is reported once and does not prevent startup; Task View's
"Show this window on all desktops" remains a manual fallback. WSLg does not use
this native adapter: its visible HWND belongs to the Windows WSLg bridge, not
the Linux process. macOS workspace pinning is not yet implemented.

Explorer and Windows allowlisted application commands are selected natively;
Linux commands keep their existing behavior. Browser executable aliases require
that browser to be on PATH. Linux USB/PipeWire/NetworkManager producers and the
Linux global listening shortcut are not advertised as native Windows features;
in-window listening remains available. Native system notifications and platform
known-folder redirects still need dedicated adapters; unavailable commands fail
safely. Voice models and camera packages remain optional.

The Windows CI job runs native named-pipe/election integration tests and portable
cognitive/domain contracts on Python 3.12; Linux retains the full regression
suite. Visible Windows acceptance must include primary/secondary monitors,
mixed DPI, monitor unplug/replug and virtual-desktop changes. Offscreen success
alone does not establish those behaviors.

A local `.windows-runtime/` directory, if present, is an ignored isolated
embedded CPython validation runtime, not a system Python installation or a
committed distributable. The `.cmd` launchers can also use it. A distributable
Windows build should bundle reviewed, versioned dependencies separately.

Local portability validation (2026-11-25): full Linux regression 2321 passed;
native Windows CPython 3.12.10 contract suite 121 passed, with an additional
26-test native startup/IPC/Qt scheduler run passing. The real Windows backend
reported a 1536x864 logical primary screen at DPR 1.25, a top-centered notch,
both windows exposed, and successful per-window desktop pinning. Mixed-DPI
multi-monitor hardware changes still need manual acceptance. The added Windows
CI job has not been executed on GitHub until these changes are published.
The embedded validation runtime was used directly. Its pip installation probe
stalled in build isolation/network checks and was cancelled; the successfully
built editable wheel was activated locally afterward. Native imports, all three
command entrypoint definitions and native dependency consistency then passed.
Normal Windows venv installation remains a CI acceptance item. The supplied
.cmd launcher was verified joining the running native notch and opening the main
window without creating a second runtime.

### Launching from Ubuntu on a Windows host

The Unix launchers now use `MIRA_DESKTOP_RUNTIME=auto` by default. Under WSL,
when `.venv/Scripts/python.exe` or the local `.windows-runtime/python.exe`
exists, `mira`, `mira-notch` and `mira-tune` select native Windows automatically.
Their terminal output identifies the selected runtime. This avoids silently
reopening the Linux/WSLg notch after validating the native Windows placement.
Without an installed native environment, auto mode reports its Linux fallback.

Use `MIRA_DESKTOP_RUNTIME=linux mira-notch` to explicitly test Linux/WSLg,
or `MIRA_DESKTOP_RUNTIME=windows mira-notch` to require the native runtime
and fail clearly if it is unavailable. Linux desktops outside WSL keep the
original launcher behavior. Named-pipe and Unix runtime identities remain
separate; selecting native Windows does not transfer an already running Linux
instance to Windows. Close an older Linux instance before changing runtime.

The bridge passes arguments as quoted PowerShell literals, converts `--config`
and `MIRA_NOTCH_CONFIG` paths with `wslpath`, and forwards explicit `MIRA_*`
configuration. It preserves the caller's working directory. Linux Qt plugin
choices are replaced by the Windows platform; explicit headless test choices
are retained. It never changes saved notch margins or geometry to compensate
for WSLg decoration offsets.

### Startup performance on WSL-hosted checkouts

A native Windows interpreter reading Python modules and Qt DLLs through
`\\wsl.localhost\...` pays cross-filesystem I/O costs on every process start.
The WSL bridge now builds a versioned user-local program cache under
`%LOCALAPPDATA%\MIRA\startup\<checkout-key>`. Its first launch (or a dependency
change) copies the native environment once; source changes update a much smaller
application bundle. Later launches use WSL interoperability directly, avoiding a
new PowerShell process. An incomplete cache is never executed: deployment uses
an exclusive update lock, staging directories and completion markers. Cache setup
failure reports a warning and retains the original native source launch path.

Only program files are cached. Profiles and resources retain their original
`__file__` locations, so expression-profile Save, project-path actions, caller
working directory and explicit configuration paths keep their previous behavior.
Runtime identity and preferences remain in their existing per-user locations.
A small import adapter reads mirrored Python code/bytecode locally while keeping
source filenames for resource lookup and tracebacks. Dependency metadata and
source content invalidate versions automatically. Temporary bundles/manifests in
`.mira-launch-cache/` are ignored by Git and contain no launcher settings.
Old versions are retained rather than removed while a runtime might use them.
This is a development-launch cache, not a standalone distributable: original
resource files must still be accessible.

Set `MIRA_STARTUP_CACHE=0` to bypass caching for diagnostics. Local Windows
checkouts/interpreters already on a native drive keep their original path.
`mira.main` also defers GUI graph/device imports until it wins primary-runtime
election, so `--help` and forwarding to an existing runtime avoid that work on
both Windows and Linux. Native console/.cmd launches directly against a WSL UNC
checkout do not use the WSL bridge cache; use the WSL shell launchers for that
checkout or install the project on a local Windows drive.

Measurements on the development PC (2026-11-25, not a guarantee for other PCs):
WSL-to-Windows `--help` fell from 6–10 s to about 0.4 s for main/notch and 1.7 s
for tune. Linux main/notch `--help` fell from about 0.5 s to 0.1 s; tune remained
about 0.5 s. Isolated native GUI measurements reached visible main/notch windows
in about 3–4 s with a warm program cache versus about 22 s from the UNC source;
tune took about 2–2.4 s cached versus about 11 s from source. The first cache
preparation is excluded from warm figures. Tests used isolated preferences,
closed only their own windows and did not execute real desktop actions.
