# Phase 3 · Safety analysis

Safety checks help a student find moments worth watching. An alert cannot establish that a crash almost occurred, that a vehicle was on an emergency call or that another driver was at fault. The app cannot create an e-challan from a safety report.

## Run the classroom exercise

Start with the [Debian setup](../README.md#1-set-up-a-new-copy-on-debian-linux). You can skip all model and dataset downloads for this exercise. In a prepared clone, run these commands from the project root.

```bash
source .venv/bin/activate
ffmpeg -version
ffprobe -version
python -m unittest discover -s tests -v
npm run build --prefix frontend
python -m roadguardian.safety_demo
```

1. Open <http://127.0.0.1:3002>. The banner says **Synthetic exercise**. A six-second synthetic video shows six scripted vehicles including ambulance #7. All tracks, boxes, scores, measurements and timestamps in this exercise are authored.
2. Choose **Safety analysis → Calibrate and scan**. The four corners outline a 40 m by 24 m rectangle. The fifth point marks its centre. Keep the practice settings, then choose **Run safety scan**.
3. Expect three projected contacts, one short gap and one possible ambulance delay. The results describe the algorithm on these paths. They do not measure real-world performance.
4. Click a numbered circle to select a location. The number is the count of alerts in that image region. Repeated clicks cycle through them. Select a bar to inspect events at that part of the recording. **Paths** toggles vehicle trails. The colours match the monitor’s vehicle classes.
5. Select **Short crossing gap** and **Inspect frame 37**. Press the left and right arrows to inspect the two passes. Track #1 exited the central zone at 3.00 s. Track #2 entered at 3.65 s. The estimated gap is 0.65 s. Frame 37 is the first sampled frame inside the zone after that entry.
6. Return to **Safety analysis → Review settings → Experimental thresholds**. Change the PET limit from 1.5 to 0.5 seconds and scan again. The example now has four alerts. **Scan history** has one report because a repeat scan replaces the previous report for the same recording.
7. Open **Violation review** to confirm that no safety event was added. Ctrl+C stops the exercise and discards the temporary database and generated video.

## Using an authorized recording

Run `python -m roadguardian.web`, open <http://127.0.0.1:3000>, select a recording and complete tracking. Pause on a frame that shows the survey markers. The **Safety analysis** page can display image paths immediately. Each point is the bottom centre of a tracked box. Missing samples break the path. The location map groups alerts into a 12 by 8 image grid. A circle indicates where an alert was raised, which may differ from a projected contact point.

### Survey and timing

Use a fixed, undistorted camera, a flat road, permission to use the recording and an existing survey or measurements from an authorized team. Do not enter live traffic to measure a scene. Avoid guessed lane sizes or distances inferred from vehicle dimensions.

1. Identify a measured rectangular patch on the road and an independently marked physical centre point. The rectangle should cover the area of interest. Choose a centre at a crossing of interest for the PET calculation.
2. Click the top left, top right, bottom right and bottom left corners in that order, then the measured centre. Keyboard users can move the marker with arrows, hold Shift for larger steps and use Enter to place it. Use **Undo** for corrections.
3. Enter the physical width across the first edge and depth along the second edge, in metres. Give the camera a neutral location ID. Confirm the camera stayed fixed and the recording was captured at its original speed.
4. Choose the checks and limits. A changed camera position, crop or lens setting requires a new survey. Do not transfer calibration across recordings by filename alone.

OpenCV fits a homography, a perspective mapping from the image to the measured road plane. The app checks orientation, convexity, size and the centre residual. The centre tolerance is the smaller of 0.5 m and 4% of the short side. This consistency check cannot prove that the entered distances are correct. Use more surveyed points to measure local error before interpreting a real site.

FFprobe checks presentation timestamps against elapsed log times with 4 ms tolerance. Missing, repeated, non-finite and backwards timestamps, a frame count mismatch, fewer than six frames or a gap over 0.2 s block the scan. The check cannot reveal a source that was already sped up, slowed down or edited before import. The operator must confirm timing. The Bangkok demo lacks survey data. Leave it uncalibrated.

### Interpreting alerts

| Check | Rule and default |
| --- | --- |
| Time to collision (TTC) | A constant-velocity projection estimates when two ground reference points first reach the 2 m contact distance. Report a positive time within 1.5 s if both projections remain inside the survey. Braking and turning can invalidate a projection. |
| Post-encroachment time (PET) | Measure the positive gap from one vehicle leaving a 1 m radius circle at the survey centre to another entering it. The default limit is 1.5 s. Both visits must have observed entry and exit, with two or more samples inside. Linear interpolation estimates boundary times. Overlap has no positive gap. |
| Possible ambulance delay | A known or matched ambulance and the same vehicle ahead both move at most 1 m/s for at least 3 s. The lead vehicle must remain 2–12 m ahead and within 1.8 m sideways in the chosen road direction. Stops for a signal, parking and normal congestion can trigger the rule. |

Velocity uses a recent window of approximately 0.4 s with at least three observations spanning 0.25 s. A missing track frame or a jump above 45 m/s restarts the estimate. Only observations inside the polygon contribute. The first alert per pair and type is retained. Further episodes for that pair can be missed. ID switches, occlusion, pixel jitter, class changes and varying vehicle sizes remain significant uncertainties. The chosen point and contact distance approximate occupancy. They do not reconstruct vehicle footprints.

### Ambulance awareness

Choose **Use a known track** and supply the ID after checking the original vehicle. Alternatively, install the optional model while online.

```bash
source .venv/bin/activate
python -m roadguardian.emergency
```

The command checks the SHA-256 of a pinned [Manako emergency vehicle detector](https://huggingface.co/manako/Detect-emergency-vehicles-detection) export. The repository does not clearly state a separate model licence. Confirm permission for your intended use. No weights are distributed. The local ONNX model has a paramedic-vehicle class alongside police and fire classes. It is broader than an ambulance-only classifier and has no demonstrated Kerala performance.

Select **Detect paramedic vehicles locally**. The detector samples about four frames per second. A candidate needs a paramedic class score of at least 0.55 and at least 0.45 intersection over union with an existing non-motorcycle ByteTrack box on three samples within a second. The delay timer starts only after identification and motion checks. Check the original for identity, lane direction, traffic signals and context. Direction uses the surveyed rectangle’s axes. Down runs from the first edge to the opposite edge. The system cannot infer intent or emergency status.

### Rain and low light

Choose **Road conditions** on a real tracked clip. Select rain or low light and click **Compare frames**. The app compares up to eight uniformly spaced frame pairs using the same local YOLOv8 detector at 0.35 confidence. Rain mode applies median filtering and local contrast enhancement. Low light uses gamma brightening and local contrast enhancement. This side-by-side experiment preserves the original tracks and review records.

Counts summarize detection boxes across sampled frames. The same vehicle can contribute several times. A higher count can mean more false positives. The standalone `augment_training(image, split, seed)` function in `conditions.py` creates reproducible dim and rain variants in memory and rejects splits other than `train`. Keep the original labels with these geometry-preserving variants. No frames are exported. The existing data lacks Kerala ground truth for training or evaluation. Compare a future fine-tuned model with the baseline on matched labelled recordings, use validation data for threshold selection, and reserve the test recordings for final evaluation.

## API, history and privacy

The FastAPI schema is at <http://127.0.0.1:3000/docs>. The new endpoints use the same local access controls as the monitor.

| Endpoint | Purpose |
| --- | --- |
| `POST /api/safety/scan/{name}` | Verify calibration and source timing, run the selected checks and store a report. The five points use normalized image coordinates from the upper left. |
| `GET /api/safety/saved/{name}` | Reload a report only if both the source digest and the track digest match. |
| `GET /api/safety/history` | List latest reports for local recordings. Use the location filter and expand a row for its settings and events. |
| `POST /api/safety/compare/{name}?condition=rain` | Return paired box counts for `rain` or `low_light`. |

The SQLite file `evidence/safety.sqlite3` holds the latest report for each source digest, including local filename, location ID, thresholds, survey geometry, event metadata and track references. Scan order describes analysis time. It does not establish a change in traffic risk over calendar time. Clip length, traffic exposure, detection quality and settings can differ. The database has no plate fields, evidence images or enforcement links. Keep it private. It is unencrypted and deleting a video alone leaves its history intact. Stop the service before deleting the database if you intend to clear all safety history.

## Viva practice

1. **Why use a homography?** The same pixel distance can represent different road distances at different depths. A measured plane supplies a consistent coordinate system.
2. **What distinguishes TTC and PET?** TTC projects future contact using velocity. PET measures elapsed time between two observed uses of a zone.
3. **Why break tracks at gaps?** Interpolating a long absence can invent a crossing or a sustained delay.
4. **Why require multiple paramedic detections?** Repeated agreement with a tracked box reduces one-frame mistakes. A human still has to check identity.
5. **Why keep a separate safety database?** A risk estimate is a prompt to inspect the scene. The schema and API provide no path from it to an enforcement action.
