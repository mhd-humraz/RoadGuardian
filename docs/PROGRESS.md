# RoadGuardian AI progress

## Phase 4 · Authentication and administration started

Base commit `6ac7844` includes the Phase 3 merge. [Setup, roles, controls and limitations](PHASE4.md)

| Work | Implementation |
| --- | --- |
| 4a · Accounts | `roadguardian/accounts.py` and `web.py` add terminal enrolment, salted scrypt hashing, expiring server sessions, failed sign-in limits, server-side role checks and logout. |
| 4b · Admin and operator UI | `frontend/src/Accounts.jsx`, `accounts.css` and `main.jsx` add sign-in, database-backed totals, account controls, camera assignments and system settings. `Calibration.jsx` and `Safety.jsx` use camera defaults. |
| 4c · Privacy | `review.py` applies optional masked preview expiry on access. `review_demo.py` and `safety_demo.py` use isolated practice mode. No retention interval was enabled for existing evidence. |
| 4d · Integration | `tests/test_accounts.py` adds account and permission tests. `test_monitor.py`, `test_review.py` and `test_safety.py` exercise the protected API with temporary accounts. Added retention coverage. Updated `README.md` and project documentation. |

The CPU suite passed 43 tests, including anonymous access denial, session expiry and replay after logout, repeated login failures, account disablement, camera assignments, settings, validation errors and preview expiry. Vite and Ruff passed. Headless Chromium tested admin sign-in, operator creation, camera defaults, operator review access, direct admin API denial and logout. Sign-in and admin layout checks covered widths from 320 to 1,366 px. The tests used disposable credentials. The real first administrator is unclaimed.

Remaining work includes operator attribution on historical decisions, account recovery, broader retention policies, security and performance review, and evaluation on labelled authorized recordings. Detection precision and recall, OCR exact-match rates and real-world false-positive rates remain unmeasured. Final academic deliverables are still pending.

## Phase 3 · First safety analysis workflow

Branched from `43130d2`, the merge of Phase 2 into `main`. The clean starting checkout passed all 27 earlier tests. The earlier CLI prototype and footage were retained. [Phase 3 setup, worked example, API and model](PHASE3.md)

| Task | Implemented and checked |
| --- | --- |
| 3a · Near misses | `roadguardian/safety.py` validates the survey, cross-checks source timing and screens ground-plane trajectories for projected contact and a short observed crossing gap. `frontend/src/Calibration.jsx` and `ScanOptions.jsx` support camera points and thresholds. |
| 3b · Emergency vehicles | `roadguardian/emergency.py` checks a local ONNX export and matches paramedic-vehicle detections to tracked vehicles. `safety.py` checks sustained delay behind a slow lead vehicle. A manually identified track is also supported. |
| 3c · Adaptive detection | `roadguardian/conditions.py` compares paired YOLOv8 inputs, with rain or low-light preprocessing. The in-memory augmentation function rejects non-training splits. No model was fine-tuned. |
| 3d · Analytics and privacy | `roadguardian/safety_api.py` and `web.py` provide analysis and an independent SQLite history. `frontend/src/main.jsx`, `Safety.jsx` and `safety.css` add track paths, alert locations, video-time bars, frame navigation, a location filter and per-recording trends. |
| 3e · Practice and verification | `roadguardian/safety_demo.py` supplies the temporary practice scene. `review_demo.py` isolates the older exercise’s safety history too. `tests/test_safety.py`, `README.md`, `docs/PHASE3.md` and this file cover checks and handover. |

### Observed results

- All 37 tests passed on CPU. Ten new checks cover analytic contact time, calibration failure, PET, temporal gaps, clock mismatch, augmentation isolation, direction and delay thresholds, repeated detector agreement, API rejection, deduplication and separation from reviews. The production frontend build and Ruff checks on changed Python files passed.
- Chromium exercised map selection, paths, filters, linking back to a frame, changing a threshold and rescanning, location history, both weather comparisons and disabled calibration controls. Layout checks covered widths from 320 to 1,366 pixels. The Phase 2 classroom red-light scan, review and simulation also passed again.
- The synthetic safety scene produced three projected contacts, a 0.65 s PET alert and a 3.0 s sustained delay at the default settings. Lowering the PET limit to 0.5 s removed that alert. One report remained after rescanning. No safety alert appeared in the violation queue. This checks the rules on scripted trajectories.
- The Bangkok demo’s 240 presentation timestamps matched its log. Without measured geometry no physical estimates were produced. The local paramedic model found no repeated matches. This clip does not test positive ambulance detection.
- Eight Bangkok frames produced 39 original detection boxes, 42 with rain preprocessing and 40 with low-light preprocessing. The difference cannot establish accuracy. One training frame from Chiang Mai produced distinct rain and dim variants in memory at the original dimensions. The final test split was left untouched.

### Remaining Phase 3 work

Collect authorized, surveyed Kerala junction recordings with trustworthy source timing, annotated trajectories, ambulance passes, rain, darkness and mixed traffic. Validate the ground mapping against additional surveyed points. Measure localization error and event-level precision and recall by condition. Evaluate true delay events against ordinary queues. Confirm model usage rights before any wider use. Fine-tuning and a held-out baseline comparison need suitable labels. Phase 4 started separately after the merge.

## Phase 2 · First working review workflow

Phase 1 is preserved at `c0d4ecf`. The `phase-2` branch adds local candidate detection and review. Phase 2 remains in progress pending evaluation with representative recordings. [Beginner walkthrough, model sources, API and storage](PHASE2.md)

### Implementation and files

| Task | Current implementation |
| --- | --- |
| 2a · Helmets | `roadguardian/recognition.py` pairs a person with a motorcycle. `roadguardian/rules.py` requires three consecutive no-helmet samples for that track. It preserves an uncertain outcome when evidence is insufficient. |
| 2b · Red lights | `roadguardian/scan.py` and `rules.py` use the selected signal area, a finite stop line, travel direction, the vehicle box and video time. `frontend/src/ScanOptions.jsx` supports clicking or keyboard placement. |
| 2c · Plates | `roadguardian/phase2_models.py` verifies downloads. `recognition.py` uses a YOLOv8 plate model, grayscale contrast enhancement and EasyOCR. The operator can correct suggestions. `requirements.txt` and `requirements-tested.txt` record dependencies. EasyOCR 1.7.2 is installed separately to preserve desktop OpenCV. |
| 2d · Privacy | `masked_preview` in `rules.py` reduces and blurs the whole scene including faces and plates. The source recording stays separate. A failed mask stores metadata only. |
| 2e · API and persistence | `roadguardian/review.py` defines events and decision history in SQLite with SQLAlchemy. `roadguardian/web.py` registers the FastAPI routes. Version checks protect against stale decisions. An issued simulation is locked. |
| 2f · Operator workflow | `frontend/src/Review.jsx`, `review.css`, `main.jsx`, `Player.jsx` and `common.jsx` integrate the queue, search, filters, manual flags, plate edits, source inspection, review history and simulated e-challans. |
| 2g · Reproducible checks | `tests/test_review.py`, `roadguardian/review_demo.py`, `README.md`, `docs/PHASE2.md` and this progress log cover verification and the isolated classroom exercise. |

### Run and verify

```bash
cd /workspace/RoadGuardian
source .venv/bin/activate
python -m pip check
python -m unittest discover -s tests -v
npm run build --prefix frontend
python -m roadguardian.web
```

The normal dashboard opens on `http://127.0.0.1:3000`. Choose **Violation review** after tracking a clip. For the isolated exercise, open another terminal, activate the same environment, run `python -m roadguardian.review_demo` and visit `http://127.0.0.1:3001`. [First-time setup](../README.md#1-set-up-a-new-copy-on-debian-linux)

| Verification | Observed result in this workspace |
| --- | --- |
| Python and frontend | All 27 tests passed, including 16 Phase 1 cases and 11 Phase 2 cases. The production build, Python package check and Ruff checks for the new Python modules passed. |
| Original workflow | Chromium checks passed for playback, frame stepping, track lookup, import, retry, processing controls, empty frames and CSV parity. The OpenCV desktop fixture completed 48 synthetic frames and 96 rows under a virtual display. |
| Bangkok, public demo | The 240-frame scan produced 39 helmet observations, 29 uncertain and zero no-helmet observations, with zero helmet events. These are correlated samples from the same recording. No clear stop line or signal was visible. |
| Bangkok plate smoke check | Around frame 40, track 3 yielded five localized regions and zero accepted text readings. No plate was inferred or saved. |
| Synthetic crossing | The classroom clip produced one crossing on track 9 near frame 12 at 1.2 s with the line centred at half height. Red-light checks used generated footage only. Tested reversed motion, amber or unknown state, a gap, a crossing outside the segment and repeat suppression. |
| OCR failure analysis | Five reads of the invented plate in the practice clip agreed on the wrong string. Added a format guard and a regression test. The revised UI withheld the suggestion. Limiting PyTorch CPU threads brought the full practice read below the initial 30-second browser timeout. A valid-looking wrong result remains possible. |
| Review and privacy | Temporary databases exercised manual and automatic events, repeat scans, identical renamed media, source replacement, masked previews, metadata fallback, editable plate, history, review decisions, approval gate and single simulation. The Chromium check also covered the queue and dialog across 320–1366 px widths. |

### Why use a recording hash?

ByteTrack starts IDs over for each recording. SQLite enforces one event per video digest, track ID and event type. Renaming the video or rescanning it cannot create a second copy. The same ID in a different video can still produce an event. An ID switch can duplicate a physical vehicle, and two separate incidents of the same kind on one track would be merged.

### Limits and next work within Phase 2

- Obtain authorized, annotated Kerala recordings with clear signals, stop lines, riders and plates. Include day, night, occlusions and two-line plates. Keep recordings separated across splits. Leave the final split untouched until tuning is frozen.
- Validate association, passengers, no-helmet positives, red crossings and exact plate matches. Examine false positives and false negatives. No accuracy, precision or recall estimate is available. The Bangkok demonstration and generated exercise cannot provide that evidence.
- Confirm model licensing and suitability before wider use. The current detector supports one rider per motorcycle, basic traffic-light colours and a subset of Indian registration formats. The review service is for one trusted local operator. It has no authentication, encryption or automatic deletion.
- The operator must check the original. Simulations carry no legal effect. No official service is integrated. Phase 3 began on a separate branch after the Phase 2 merge.

### Five viva questions

1. **Why can a rider be uncertain?** `classify` needs an associated person and one plausible head detection. Missing information can mean occlusion.
2. **How does the system avoid repeated alerts?** `HelmetVotes` and `RedCrossings` remember already reported track IDs. The database also has a unique key across repeated scans.
3. **Why select a stop line and a direction?** `RedCrossings` checks movement across the selected road segment in the intended direction. Traffic beside it should be ignored.
4. **Why check OCR manually after several matching frames?** The same blur or crop can produce the same mistake repeatedly. The practice clip exposed this failure.
5. **What prevents automatic fines?** `decide` requires an explicit confirmation and a supported registration to approve. `simulate` checks approval and creates only a local simulation.

## Phase 1 handover · Connected project

The connected repository is `/workspace/RoadGuardian`. It began with an empty work branch. The earlier prototype in `/workspace/RoadGuardian-AI` supplied the original detection and tracking code, tests and the licensed demonstration material. The original six tests passed before integrating the new work.

| Task | Work completed in this checkout |
| --- | --- |
| 1a · Inspect and set up | Verified Debian 13, Python 3.12.14, Node 24.22.3, npm 11.19.1, AMD EPYC CPU with a four-core quota and a 16 GiB memory limit. Created a separate virtual environment, installed the CPU build and recorded the Python and npm versions. |
| 1b · Prepare recordings | Verified three independent licensed videos, one for each split. Kept the Bangkok demo separate. Added an offline verifier, optional downloads and SHA-256 checks. |
| 1c · Detect, track and display | Added class counts to OpenCV and a local React player with frame stepping, playback speed, boxes, a class breakdown and per-track confidence history. |
| 1d · Export and verify | Added local import, a pauseable single-run worker, searchable track records, frame navigation and CSV download. Checked export parity against the original CLI. |
| 1e · Hand over | Updated the setup instructions, architecture flow, code walkthrough, limitations and five viva questions. Phase 2 started after the Phase 1 handover. |

### Start, test and expected output

```bash
cd /workspace/RoadGuardian
source .venv/bin/activate
python -m unittest discover -s tests -v
python -m roadguardian.dataset
python -m roadguardian --video footage/bangkok-001.mp4 --clip-id bangkok-001 --headless
python -m roadguardian.web
```

Open `http://127.0.0.1:3000` in the same desktop. The prepared monitor begins at frame 40 (1.333 s) with seven active boxes in the tested run. The observed labels were two cars, four motorcycles and one truck. These are model outputs. The white van, for example, changed labels as it moved. Choose a row for its history. The track log opens the selected frame. [Installation and full demo](../README.md)

### Verification in the current checkout

| Check | Observed result |
| --- | --- |
| Dependencies | Python package consistency check passed. Vite production build passed. Corrected the Inter font import and moved Recharts into its own bundle. |
| Automated tests | 16 passed. The original six cover decoding, timing, controls, actual ByteTrack ID reset and fixture CSV. Ten additions cover recording splits, missing permissions, duplicate content, unsafe filenames or origins, bad imports, range reads, pause/resume/stop, concurrent starts, model failure and retry, empty frames, cache invalidation and preservation of the previous CSV after interruption. |
| Real input on CPU | 240 frames at 1920×1080 and 30 source FPS. The final headless run measured 16.93 processing FPS and produced 1,262 rows and 74 distinct IDs. Tracking fragmentation makes the distinct ID count unsuitable as a physical vehicle total. |
| Cross-check | The downloaded dashboard export matched the original CLI file byte for byte. The updated CLI also produced the same SHA-256, `3325b5393e8431deece82d7615c005df018f600d19f765f9cfe76567a22274c3`. Re-downloading and converting the public demo produced an identical MP4 in this environment. |
| Browser | Headless Chromium exercised play, speed, pause, next and previous frame, stop, expand, boxes, drill-down, class filter, exact ID search, pagination, jump from log, CSV download, guide, library, failed import, valid import, processing controls, retry and re-analysis. No page exceptions. Checked viewport widths of 320, 360, 390, 420, 600, 768, 853, 1024, 1100, 1440 and 1920 px. |
| Synthetic checks | OpenCV on a virtual display completed 48 frames and exported 96 authored rows. A generated video test pattern exercised browser import and the empty-track state. These checks only cover software behavior. |
| Data | Checksums, permission references, recording IDs, duplicate-content safeguards and opening frames passed. One unlabelled recording per split. Training source is Chiang Mai, validation source Ljubljana and held-out test source Tirana. The test split was checked for integrity and input visibility only. |
| Local storage | Verified Git exclusions for media, model checkpoints, filled manifests, local results, secrets, package directories and build files. The service stores original imports locally and records tracking metadata without saving separate images. |

### Files added or extended

| Files | Role |
| --- | --- |
| `roadguardian/tracking.py`, `roadguardian/__main__.py`, `roadguardian/display.py` | Shared model configuration, processing clock, per-frame class totals and safe CLI CSV publication |
| `roadguardian/monitor.py`, `roadguardian/web.py` | Local analysis state, cache, API, input validation, web playback source and CSV export |
| `roadguardian/dataset.py`, `docs/public-recordings.csv` | Reproducible setup, licensing, file hashes and recording split validation |
| `frontend/package.json`, `frontend/package-lock.json`, `frontend/index.html`, `frontend/vite.config.js` | React application, frozen dependency graph and build |
| `frontend/src/main.jsx`, `Player.jsx`, `Tracks.jsx`, `common.jsx`, `style.css` | Navigation, local library, video controls, chart, log, details and responsive styles |
| `tests/test_monitor.py`, `tests/test_phase1.py` | New integration and data checks plus the original regression suite |
| `README.md`, `docs/PROGRESS.md`, `.gitignore`, `requirements.txt`, `requirements-tested.txt` | Runbook, test history, exclusions and Python dependency versions |

The original `core.py`, `fixture.py`, `vision.py`, package initializer, CPU installation file, configuration and manifest template are included alongside these changes.

### Readiness

The tracking demonstration is ready for review. The demo shows a real gap and ID duplication on a van. No measured precision, recall or Kerala-specific accuracy is available. Collect and label independent authorized Kerala recordings before drawing local conclusions. Optional CUDA has no hardware test here. The next phase requires confirmation and separate task-specific data and weights, including helmet and plate localization models.

## Original CLI milestone · Tasks 1a–1e

| Task | Result |
| --- | --- |
| 1a · Inspect and set up | Created a new project at `/workspace/RoadGuardian-AI`. The workspace contained no project or supplied media. Created the Python virtual environment, installed CPU dependencies, recorded the tested versions and initialized a local Git repository. |
| 1b · Prepare video and test data | Added local file input, a visibility review mode and a recording-level manifest. Downloaded the official YOLOv8n weights. Created a synthetic track fixture and obtained a publicly licensed traffic sample for a software smoke test. |
| 1c · Detect, track and display | Wired OpenCV decoding to YOLOv8 and ByteTrack. The preview draws class, confidence, ID and box, and reports time, resolution, source FPS and processing FPS. Added pause, resume, step and quit. |
| 1d · Export and verify | Added the CSV output, fixture and automated checks. Ran the CPU model against generated and real video inputs. |
| 1e · Hand over | Documented setup, run and test commands, the expected screen, the clip findings and three viva questions. Stopped at Phase 1. |

## Original environment and checks

- Debian GNU/Linux 13.7 x86-64, Python 3.12.14, AMD EPYC 7763, five visible logical CPUs with a four-CPU quota, 16 GiB memory limit and approximately 30 GiB free workspace storage at inspection. No NVIDIA GPU was exposed.
- Installed PyTorch 2.8.0+cpu, torchvision 0.23.0+cpu, Ultralytics 8.3.235, OpenCV 4.12.0.88, NumPy 2.2.6 and lap 0.5.12. `python -m pip check` passed. `requirements-tested.txt` records the other tested package versions.
- `python -m unittest discover -s tests -v` passed all six checks. They cover missing and corrupt video, fallback timestamp order, decoding and timestamps on a generated clip, actual ByteTrack state reset with synthetic detections, synthetic CSV schema and ordering, and keyboard controls using mocked key events.
- The fixture run wrote 96 rows for 48 synthetic frames with IDs 1 and 2. A separate generated H.264 test pattern ran through OpenCV, the official checkpoint and ByteTrack on CPU for all 12 frames and produced a header-only CSV. These tests measure software behavior.
- Repeated the generated-video run with a Python audit hook that blocked socket connections and DNS lookups. The run succeeded with zero such attempts.
- A native OpenCV test on a virtual X display exercised Space, N and Q. The window stayed open past the fixture's nominal four-second duration while paused, then resumed and quit with a partial CSV of 12 rows.
- Fixed the initial tracker test to feed the same sliceable Ultralytics `Boxes` type used by the detector. Created the local Ultralytics configuration directory before imports so runtime settings stay under `work/`.
- `git check-ignore` confirmed that the virtual environment, checkpoint, footage, generated CSV, filled manifest and `.env` are ignored.

## Two-vehicle review

Used the first eight seconds of *Bangkok Traffic During Enduring Partners 26*, a stationary roadside shot by U.S. Army National Guard Staff Sgt. James Bunn, marked public domain. Converted the excerpt to a local H.264 MP4 and logged it as `bangkok-001` in the ignored `data/manifest.csv`, with recording ID `dvids-1009429` and split `unassigned`. [Wikimedia Commons source and permission](https://commons.wikimedia.org/wiki/File:Bangkok_Traffic_During_Enduring_Partners_26_(1009429).webm) · [Original DVIDS release](https://www.dvidshub.net/video/1009429)

```bash
python -m roadguardian --video footage/bangkok-001.mp4 --inspect
python -m roadguardian --video footage/bangkok-001.mp4 --clip-id bangkok-001 --headless
```

The 1920×1080 video had a source rate of 30.00 FPS. The detector and tracker processed 240 frames at 17.44 FPS on CPU in the final headless run and wrote 1,262 rows across the four allowed output classes. The CSV check confirmed nondecreasing timestamps, unique row keys and boxes within the source image. The counts describe one software smoke test.

| What was checked | Observation |
| --- | --- |
| Source visibility | Riders were distinguishable. Plate regions were only intermittently visible. A traffic signal and a distinct stop line could not be identified in this shot. |
| Blue scooter, moving out at the left edge | ID 2 was continuous across frames 0–33 (0.00–1.10 s). The box dropped as the scooter exited, with part of the scooter still visible at the edge in frame 34 (1.13 s). No ID switch was observed for this scooter. |
| Lead white van, moving from right to left | ID 3 had 11 one-frame gaps between frames 0 and 223 (0.00–7.43 s). At frame 150 (5.00 s), YOLO still had a candidate box on the van while the tracker output had a gap. ID 194 also appeared on the van near the exit and continued through frame 228 (7.60 s), overlapping ID 3 on frames 222–223. The class changed between car, truck and bus during the pass. |

## Limitations and next steps

- The review used one short Bangkok shot with no ground-truth labels. An authorized Kerala clip and recording-level annotations are still needed to check local vehicle mix, missed detections and ID switches under local conditions. Use a view with a visible signal and stop line for those visibility checks.
- Optional CUDA remains untested. This phase produces vehicle tracks only. Rider, plate, signal and stop-line entries in the manifest describe manual checks of the input view.

## Original CLI files

| Files | Purpose |
| --- | --- |
| `README.md`, `docs/PROGRESS.md` | Beginner setup, usage, verification and viva notes |
| `.gitignore`, `config.toml` | Local-only data paths and CPU detector/tracker defaults |
| `requirements-cpu.txt`, `requirements.txt`, `requirements-tested.txt` | CPU PyTorch install, direct dependencies and tested snapshot |
| `data/manifest.example.csv` | Shareable manifest template |
| `roadguardian/__init__.py`, `roadguardian/__main__.py` | Package and command-line runner |
| `roadguardian/core.py`, `roadguardian/fixture.py` | Timestamp and CSV contracts, synthetic tracks |
| `roadguardian/vision.py`, `roadguardian/display.py` | Video decoding, model and tracker, preview and controls |
| `tests/test_phase1.py` | Automated Phase 1 checks |

## Design choice

The runner creates a fresh `VehicleTracker` for each clip and updates it on every decoded frame, even when YOLO finds no vehicles. ByteTrack needs those updates to age tracks during gaps, and fresh state prevents a vehicle in one recording inheriting an ID from another. The CSV carries both `clip_id` and `track_id` so later analysis can join the right rows when IDs repeat across clips.

## Viva

1. **What does ByteTrack add to YOLOv8?** YOLOv8 returns boxes, class scores and labels for an individual frame. `VehicleTracker.update()` associates boxes across frames and returns track IDs.
2. **Why does the overlay show two FPS values?** `Video` reads source FPS from metadata. `measure_frames()` measures processing throughput. Source FPS describes the recording, while processing FPS depends on the computer and model.
3. **What happens when a decoder repeats a timestamp?** `VideoClock.read()` advances by one source-frame interval to keep times ordered. The timestamp still describes source time, so pausing the preview adds nothing to it.
4. **Why can 74 IDs represent fewer than 74 vehicles?** A tracker can lose a vehicle and assign another ID when it reappears. The white van also had overlapping tracks. The chart counts current boxes, and the log keeps each ID for review.
5. **Why keep each recording in one split?** Adjacent frames can be nearly identical. If similar frames appear in training and testing, the model can look better than it will on a new road. `dataset.validate()` checks both the recording ID and the file hash.
