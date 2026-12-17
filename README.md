# RoadGuardian AI · Phase 4 in progress

**Intelligent Traffic Monitoring and Preventive Road Safety System**

RoadGuardian reads one local recording, finds motorcycles, cars, buses and trucks with YOLOv8, and uses ByteTrack to associate detections across frames. OpenCV reads the video and displays the preview. The app writes a track CSV and renders frames in memory.

**Phase 4** · [Accounts and local administration](docs/PHASE4.md). The main dashboard requires sign-in. Create the first administrator on your own machine. The disposable practice scenes remain available without real accounts.

**Phase 3** · [Safety analysis and classroom exercise](docs/PHASE3.md). View vehicle paths, compare rain and low-light processing, and inspect possible conflicts and ambulance delays. A measured road area and verified timing are required for physical estimates. Safety history is separate from violation review.

**Phase 2** · [Violation review and practice exercise](docs/PHASE2.md). The first review workflow flags possible helmet and red-light events, stores a masked preview, and lets an operator check a plate and make a decision. Simulations are strictly local. A Kerala evaluation is still needed.

Get this branch on a new machine with Git, then use the Debian instructions below.

```bash
git clone --branch phase-4 https://github.com/mhd-humraz/RoadGuardian.git
cd RoadGuardian
```

## Start here in the prepared workspace

Open a terminal in the same Debian desktop where the files are stored. Go to the project folder and select its Python environment.

```bash
cd /workspace/RoadGuardian
source .venv/bin/activate
python -m roadguardian.accounts  # First setup only
python -m roadguardian.web
```

Open <http://127.0.0.1:3000> in a browser on that computer. If the server already occupies port 3000, open the existing dashboard. Use **Ctrl+C** in the server terminal to stop it. For a second terminal, repeat the first two lines before running Python commands.

Sign in with the account you created. Use **Administration** to add traffic operators and assign cameras. The dashboard opens the first previously processed video. The prepared example uses an eight-second public-domain street scene from Bangkok. On a fresh setup, choose the clip in **Video library** to run tracking. During processing, you can pause, resume or stop after the current frame. The circular arrow beside a processed clip runs tracking again.

After tracking, choose **Violation review → Scan video → Start scan** for a helmet check. The Bangkok clip lacks a clear signal and stop line. For a repeatable red-light exercise with no real people, run `python -m roadguardian.review_demo` and open <http://127.0.0.1:3001>. [Step-by-step exercise](docs/PHASE2.md#practice-without-real-footage)

### Try safety analysis

Select **Safety analysis** after tracking. Bangkok has no measured survey. Inspect paths or try **Road conditions → Compare frames**. Leave the calibration fields empty unless you have measurements.

For a complete synthetic safety example, in another terminal run the following from the project folder after installing the dependencies and building the frontend.

```bash
source .venv/bin/activate
python -m roadguardian.safety_demo
```

Open <http://127.0.0.1:3002> and choose **Safety analysis → Calibrate and scan → Run safety scan**. The exercise supplies a synthetic survey, clock and ambulance. It does not require model weights. Use `python -m roadguardian.emergency` to install the optional paramedic-vehicle model for real recordings after reviewing the [model and limitations](docs/PHASE3.md#ambulance-awareness).

### Try the tracking demonstration

1. Choose **Traffic monitor**. After processing, the player opens paused a short way into the clip. For Bangkok this is frame 40 at about 1.33 s. The large white van may be classified as a truck. The label can fluctuate as the vehicle moves.
2. Press **Play**, then **Pause**. Step with **N**, **→** or **←**. Use **Stop** or **Q** to rewind. **Boxes** shows or hides the tracked regions. Each tag displays an ID and a percentage confidence score. The chart and table use the same frame, including frames with zero active tracks.
3. Click a vehicle class to filter the active tracks. Click it again to clear the filter. Open a box or a table row for a confidence chart and original pixel coordinates.
4. In **Track log**, search for `2` and click the row for frame 1. Look for the blue scooter on the left. The original run labelled it motorcycle, at 0.033333 s and 0.7406 confidence. The monitor rounds these values for display.
5. **Export CSV** downloads the full clip log, even if a filter is active. In the prepared workspace the CLI also generated `evidence/bangkok-001.csv`. The command below prints this scooter's rows.

```bash
awk -F, 'NR==1 || ($1=="bangkok-001" && $4==2)' evidence/bangkok-001.csv
```

**Import video** copies an authorized recording to the local `footage/` folder, then starts tracking. Use browser-compatible H.264 MP4 or VP9 WebM, up to 256 MB and 3,600 frames. The filename stem becomes the clip ID. Choose a short, unique name with ASCII letters, numbers, dots, hyphens or underscores, beginning with a letter or number. The importer changes spaces to hyphens. Use the CLI for longer clips, other codecs or arbitrary file paths.

### What runs where

- The React player, Tailwind styles, Lucide icons, Inter font and Recharts plots are built locally. Axios calls the FastAPI service on the same computer. In Codex Cloud, this means the Cloud computer. For private clips that must stay on a personal laptop, run the project on that laptop.
- `python -m roadguardian.web` listens on loopback. Use one server process. The dashboard keeps the original local input under `footage/` and caches tracking metadata under `evidence/monitor/`. The separate review database `evidence/review.sqlite3` can include masked images, plate numbers and operator notes in plain text. Keep it private. The separate safety history is in `evidence/safety.sqlite3` and can include camera IDs and recording names. The browser plays the source and draws boxes on top. To remove a recording, stop the app and remove that file and its associated metadata. Also remove any downloaded CSV copies you no longer need.
- One analysis runs at a time. A stopped web analysis discards incomplete results. An earlier completed result stays available for the same input, weights and configuration. The native CLI's **Q** key deliberately saves partial output.
- FastAPI's interactive route reference is available at `/docs` on the local service. The main endpoints are `GET /api/clips`, `POST /api/import?name=clip.mp4` with video bytes, `GET /api/job`, `POST /api/clips/{name}/{start|pause|resume|stop}` and `GET /api/clips/{name}/{video|result|csv}`. Braces show alternatives or the full filename.
- Counts are active track boxes per frame. A distinct-ID total counts tracker identities over the clip. A vehicle may receive several IDs during occlusion, and two boxes can overlap. Use the clip ID together with the track ID for a review.

## 1. Set up a new copy on Debian Linux

The project was tested on Debian 13 x86-64 with Python 3.12.14. Run these commands from the project folder. The connected checkout is `/workspace/RoadGuardian`. The previous CLI prototype is in `/workspace/RoadGuardian-AI`. The browser build used Node.js 24.22.3 and npm 11.19.1. Install Python 3.12 with venv, Node.js 24 with npm, curl and FFmpeg including FFprobe before setup.

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-cpu.txt
python -m pip install -r requirements.txt -c requirements-tested.txt
python -m pip install --no-deps --target .venv/ocr easyocr==1.7.2
python -m pip check
npm ci --prefix frontend
npm run build --prefix frontend
python -m unittest discover -s tests -v
mkdir -p weights
curl -fL https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt -o weights/yolov8n.pt
echo "f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36  weights/yolov8n.pt" | sha256sum -c -
python -m roadguardian.dataset --demo
python -m roadguardian.phase2_models
python -m roadguardian.accounts  # First setup only
python -m roadguardian.web
```

The EasyOCR wheel is installed separately to keep the desktop OpenCV controls available. Check [model terms and dataset limitations](docs/PHASE2.md#local-models) before downloading third-party weights. You can skip the weight and dataset downloads for `python -m roadguardian.review_demo` if you enter the practice plate by hand.

The checksum command should print `weights/yolov8n.pt: OK`. Verify that result before running the checkpoint. The demo setup downloads the public-domain original, checks SHA-256 and uses FFmpeg to extract its first eight seconds. [Bangkok recording by Staff Sgt. James Bunn](https://commons.wikimedia.org/wiki/File:Bangkok_Traffic_During_Enduring_Partners_26_(1009429).webm)

A virtual environment gives this project its own Python packages. `source` selects that environment for the current shell. If Python reports that `venv` or `ensurepip` is missing on a Debian-managed Python install, install `python3-venv` with your system package manager and retry. The pinned CPU PyTorch packages and the tested dependency snapshot are in the requirements files.

Use a desktop terminal for the OpenCV preview. In an SSH session or a shell with no X display, use `--headless`. CPU is the default. To try an NVIDIA GPU later, install the matching CUDA builds of PyTorch and torchvision in a separate environment using the PyTorch installer, verify that `torch.cuda.is_available()` returns `True`, and pass `--device cuda:0`. GPU is optional and was untested on this machine. [PyTorch installer](https://pytorch.org/get-started/locally/)

## 2. Run the demo with synthetic tracks

```bash
python -m roadguardian --fixture
python -m roadguardian --fixture --headless
```

Expect a dark synthetic canvas with a motorcycle box and a car box moving in opposite directions. Each label shows the track ID, class and confidence. Above the image, look for `SYNTHETIC FIXTURE`, the source video time, playing or paused state, `640x360`, `Source 12.00 FPS`, and a separate measured processing FPS. Click the window to give it keyboard focus. Press **Space** to pause or resume, **N** to advance one frame while paused, and **Q** or **Esc** to quit.

The headless command writes `evidence/synthetic-fixture.csv`, with 48 frames and 96 authored track rows. The fixture uses fixed IDs and fabricated confidence values. Its output demonstrates the preview and export paths. The ByteTrack unit test uses synthetic detections to exercise the actual association code.

## 3. Prepare three recording-level splits

```bash
python -m roadguardian.dataset --prepare-public
python -m roadguardian.dataset
```

The first command downloads missing public sources and verifies them. The second runs the verifier offline. Expected output includes one recording in each split. The Bangkok demonstration is kept outside all three. Each full source is stored once in its own split folder. [Source URLs, creators, licences, camera conditions, visibility and checksums](docs/public-recordings.csv)

| Split | Local source | Purpose |
| --- | --- | --- |
| Train | `data/train/chiang-mai.ogv` | Future learning after annotation |
| Validation | `data/validation/ljubljana.webm` | Future tuning and error analysis |
| Final test | `data/test/tirana.webm` | Held out for the final evaluation |

These are unlabelled starting materials. The checks verify provenance fields, hashes, split membership and first-frame decoding. They cannot infer that two independently encoded files are related. Always use one recording ID for every derivative of the same source. An evaluation for Kerala needs representative authorized recordings, annotations and enough independent examples of each class.

### Use your own recordings

- Use a stationary camera on property where you have permission to film, or obtain written permission from the footage owner or operator. For a Kerala pilot, ask a campus administrator or the group responsible for an existing roadside camera. A dataset with explicit reuse terms is another option. Record any restrictions and attribution. Start with a short daylight clip and keep copies on your machine.
- Keep original videos in `footage/`. An ordinary H.264 MP4 with constant frame rate is a practical first input. Copy `data/manifest.example.csv` to `data/manifest.csv` and replace the example row. Use a stable `clip_id` for each clip and one shared `recording_id` for every trim from the same original recording. Store permission references locally and use anonymous camera IDs.
- Assign whole recordings to `train`, `validation`, or `test`. Keep every trim and duplicate of an original recording in the same split, and reserve the final test recordings until tuning is complete. Use `unassigned` for a one-off smoke run. Record the label status and local label path when annotations exist.
- Preview the source in `--inspect` mode and record `yes`, `partial`, `no`, or `unknown` for riders, plates, signal and stop line. Step through several vehicle passes. Check whether a person on a motorcycle is distinguishable, whether a plate area has usable detail, whether the signal indication can be seen, and whether a stop line can be located. Record only visibility and obstructions in the manifest. Phase 1 tracking only finds vehicles. Phase 2 checks run on request in the web dashboard.

```bash
mkdir -p footage weights
cp -n data/manifest.example.csv data/manifest.csv
python -m roadguardian --video footage/junction-a.mp4 --inspect
```

For a new dataset, replace the template row with your recordings. Set `permission_status` to `authorized`, `licensed`, or `public-domain` as appropriate, and enter a reference. After assigning all three splits, run `python -m roadguardian.dataset --manifest data/manifest.csv`. The local demo entry by itself is intentionally unassigned.

The example assumes you placed your own authorized video at `footage/junction-a.mp4`. The above official YOLOv8n COCO checkpoint is the smallest YOLOv8 detection model and has the four required labels. The tested file's SHA-256 is `f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36`. Obtain `.pt` files from a source you trust. Review Ultralytics' licensing terms before distributing or deploying the project. [Ultralytics assets](https://github.com/ultralytics/assets/releases/tag/v8.3.0) · [Ultralytics licensing](https://www.ultralytics.com/license)

## 4. Track and export

```bash
python -m roadguardian --video footage/junction-a.mp4 --clip-id junction-a-001
python -m roadguardian --video footage/junction-a.mp4 --clip-id junction-a-001 \
  --headless --csv evidence/junction-a-001.csv
```

The Cloud workspace also contains the public-domain clip used for the Phase 1 review. Run `python -m roadguardian --video footage/bangkok-001.mp4 --clip-id bangkok-001` there to see tracked vehicles. The source and exact review interval are recorded in the progress notes.

Set `--clip-id` to the manifest ID. You can choose another local checkpoint with `--weights`. The defaults in `config.toml` use 640-pixel inference and retain weak detections for ByteTrack's second matching pass. The preview shows the original video resolution. Source FPS comes from video metadata. Measured processing FPS times decoding, detection and tracking. The first frame is decoded during input validation. The timer excludes model construction, CSV writing, display, playback delay and paused time. Decoder timestamps are used when they advance. The fallback increments time by one source-frame interval. For timing-sensitive work, check the decoder timestamps or use a verified constant-frame-rate copy.

### How the code fits together

```mermaid
flowchart LR
  input[Authorized local video] --> decode[OpenCV decoder]
  decode --> detector[YOLOv8 vehicle detections]
  detector --> tracker[ByteTrack identities]
  tracker --> frames[Timestamped frames and tracks]
  frames --> native[OpenCV preview]
  frames --> log[Track CSV]
  frames --> cache[Local tracking metadata]
  cache --> api[FastAPI on loopback]
  input --> api
  api --> web[React player and counts]
  api --> log
```

Start reading at `roadguardian/vision.py`. `Video` validates the input and yields images with their timestamps. `Model.update()` filters YOLO detections by the four class names and passes the boxes to ByteTrack. `tracking.py` shares this processing loop and timer between the CLI and web worker. The dashboard uses a separate clock for playback, so replay speed does not change the recorded measurements. Browser frame alignment uses source timestamps. For unreliable or variable timing, check the original and prefer constant-rate input.

The CSV contains one row per active track per frame. Frame indices start at 0. Timestamps are in seconds of source video. Confidence is the score for the associated detection. The four box coordinates are clipped to the source image and use pixels with the origin at the upper left. Use `(clip_id, track_id)` to group trajectories and `(clip_id, frame, track_id)` to identify a row. A frame with no active tracks contributes zero rows. A successful run replaces its output CSV, and quitting from the preview writes a partial CSV. Use a new output path if you want to keep an earlier run.

Review two vehicles in the preview and compare their IDs at entry, mid-pass and exit. Log the timestamps and any visible frame with a missing box or a new ID for the same vehicle. Count visible gaps and ID switches separately. Keep clips, permissions, manifests with real data, checkpoints and generated CSVs outside Git. Installation and initial checkpoint download require network access, while inference uses local files.

See [project progress](docs/PROGRESS.md) for the walkthrough outcome and viva practice.
