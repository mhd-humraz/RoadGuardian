# Phase 1 progress

## Phase 1 handover · Connected project

The connected repository is `/workspace/RoadGuardian`. It began with an empty work branch. The earlier prototype in `/workspace/RoadGuardian-AI` supplied the original detection and tracking code, tests and the licensed demonstration material. The original six tests passed before integrating the new work.

| Task | Work completed in this checkout |
| --- | --- |
| 1a · Inspect and set up | Verified Debian 13, Python 3.12.14, Node 24.22.3, npm 11.19.1, AMD EPYC CPU with a four-core quota and a 16 GiB memory limit. Created a separate virtual environment, installed the CPU build and recorded the Python and npm versions. |
| 1b · Prepare recordings | Verified three independent licensed videos, one for each split. Kept the Bangkok demo separate. Added an offline verifier, optional downloads and SHA-256 checks. |
| 1c · Detect, track and display | Added class counts to OpenCV and a local React player with frame stepping, playback speed, boxes, a class breakdown and per-track confidence history. |
| 1d · Export and verify | Added local import, a pauseable single-run worker, searchable track records, frame navigation and CSV download. Checked export parity against the original CLI. |
| 1e · Hand over | Updated the setup instructions, architecture flow, code walkthrough, limitations and five viva questions. Phase 2 awaits confirmation. |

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
