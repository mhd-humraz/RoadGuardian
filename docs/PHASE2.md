# Phase 2 · Local operator review

This branch is an academic prototype. A candidate is a request for inspection. The operator may reject it, defer it or approve it for a classroom simulation. No route connects to a government service, sends notices or collects money.

## Practice without real footage

From the [prepared environment](../README.md) with FFmpeg and the dashboard built, run the following.

```bash
source .venv/bin/activate
python -m roadguardian.review_demo
```

1. Open <http://127.0.0.1:3001>. The banner says **Synthetic exercise**. A blue rectangle follows authored track #9 downward. The video, plate, track and box confidence are synthetic. This exercise tests software behavior and cannot measure detector accuracy.
2. Open **Violation review → Scan video**. Click two opposite corners around the red lamp at the top left. Next, click each end of the white horizontal stop line. For keyboard input, focus the video, use the arrow keys to move the marker, hold Shift for larger steps and press Enter to mark a point. Use **Undo** to replace a misplaced point.
3. Leave **Down** selected and choose **Start scan**. Expect one red-light candidate near frame 12, about 1.2 s. Slight placement changes can move the crossing to another frame. Repeating the scan on the same track should report a duplicate.
4. Open the event. The blurred overview shows the tracked position and stop line. **Inspect original in monitor** opens the source at the crossing. Use the left and right arrows to step on either side of it. Return to **Violation review** and reopen the event.
5. Try **Defer** with a note. The decision appears in review history. After checking the synthetic scene, enter the printed practice string `XX00ZZ0000`. This invented identifier is for this exercise only. If the model files are installed, **Read plate across frames** also exercises OCR. It may return no usable suggestion.
6. After checking both details, tick the verification box, choose **Approve**, then **Create simulated e-challan**. A local receipt with a `SIM-` identifier appears. Approval and creation are separate operations. Issued records are locked. Press Ctrl+C in the exercise terminal to discard practice data. Restart for a fresh exercise.

Practice mode uses a temporary media directory and SQLite database under `work/`. The normal dashboard on port 3000 has a separate persistent queue. Keep any CSV downloaded during practice clearly labelled as synthetic.

## Review authorized recordings

Run `python -m roadguardian.web`. Open <http://127.0.0.1:3000> and choose an authorized recording in **Video library**, or use **Import video**. Wait for tracking to finish. Pause the monitor at a clear frame, then open **Violation review**.

- **Scan video** reads the entire completed recording. Pick a helmet check, a red-light check, or both. For red-light checks select one visible signal, the matching stop line and the direction on screen. Geometry applies to this scan. Camera movement, adjacent lamps, reflections and signal arrows can invalidate it.
- **Flag vehicle** records a manual concern on the current frame. Choose the track ID and event type. Only use helmet flags for motorcycles. Manual flags are labelled separately from automated results.
- Search the queue by video, track ID, plate or simulation number. Filter by type and decision. Check the source vehicle and the surrounding frames before deciding. Defer cases with missing information or ambiguous IDs. Reject false positives.
- **Read plate across frames** is optional. It examines up to five nearby frames for that track. Check every suggestion against the original. Edit the field by hand or leave it empty when uncertain. A saved note and plate are part of history even if a later decision changes them. Approval currently accepts the common Indian state, district, letter series and four-digit number format. Other formats need further work.
- A zero-event scan is a valid outcome. The scan totals count rider observations across sampled frames. They cannot establish the number of unique riders or whether violations were missed.

## Local models

Install from the repository root in a Python 3.12 virtual environment. [Full setup including PyTorch and vehicle weights](../README.md#1-set-up-a-new-copy-on-debian-linux). To update an existing Phase 1 environment on this branch, stop the dashboard and run the following.

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt -c requirements-tested.txt
python -m pip install --no-deps --target .venv/ocr --upgrade easyocr==1.7.2
python -m pip check
python -m roadguardian.phase2_models
npm ci --prefix frontend
npm run build --prefix frontend
python -m unittest discover -s tests -v
python -m roadguardian.web
```

EasyOCR normally requests headless OpenCV, which can replace the desktop GUI. The project installs its other runtime packages in the environment and loads the isolated wheel from `.venv/ocr` using the desktop OpenCV already installed. The setup command verifies SHA-256 checksums in [phase2_models.py](../roadguardian/phase2_models.py). It refuses mismatched existing files. The models are excluded from Git. Setup requires internet access. Inference runs locally on CPU and EasyOCR downloads are disabled.

| Role | Source and limitations |
| --- | --- |
| Vehicles and people | [Ultralytics YOLOv8n](https://github.com/ultralytics/assets/releases/tag/v8.3.0) uses COCO labels. A second person pass associates at most one person with each tracked motorcycle. Check [Ultralytics terms](https://www.ultralytics.com/license). |
| Helmet classification | [2vhoc helmet-detection-traffic](https://huggingface.co/2vhoc/helmet-detection-traffic) stage 2 rider ONNX export. The trained model distinguishes helmet, no helmet and plate regions. Its repository lacks a clear separate licence. Confirm usage rights before use or redistribution. No weights are bundled here. |
| Plate localization | [Murd0ck YOLOv8n plate detector](https://huggingface.co/Murd0ck/LicensePlateDetector_YOLOv8n) by Murd0ck, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The unmodified export targets Ukrainian plates. Its ability to localize Indian and two-line plates remains unmeasured. |
| Text | [JaidedAI EasyOCR](https://github.com/JaidedAI/EasyOCR/releases/tag/v1.3), English generation 2 weights, recognition only. Input is an enlarged grayscale crop with locally enhanced contrast. |

## How the checks work

`scan.py` joins the original video to the Phase 1 log by frame index. `recognition.py` samples riders at roughly six frames per second. It uses the relative location of a person and motorcycle, then requires one plausible head detection with confidence at least 0.55. An unmatched or ambiguous head stays uncertain. `HelmetVotes` requires three consecutive no-helmet observations within 1.5 seconds.

`RedCrossings` checks the signal region in HSV colour space on every frame. It requires three consecutive red frames and a bottom-centre crossing of the finite line in the selected direction. A gap over eight frames or half a second invalidates the crossing. Unknown, amber and green reset the red state. Box jitter and ID switches can still cause errors.

OCR uses a minimum of two matching strings, a strict majority of usable readings and the supported plate format. A repeated OCR error can still pass. Editing the plate clears the verification checkbox.

## Local API and storage

Interactive request schemas are at <http://127.0.0.1:3000/docs>. All paths below follow `/api/review`. Frame indices start at zero. The UI sends the current event version to protect against stale decisions.

| Method and relative path | Purpose |
| --- | --- |
| GET root | List events with history, newest event first |
| POST `/scan/{name}` | Run the selected checks. Signal corners and line endpoints use normalized x and y coordinates from the upper left. |
| POST `/flag/{name}` | Submit a tracked frame, track ID and kind for manual review |
| GET `/{id}/preview` | Fetch the masked JPEG or receive HTTP 204 for metadata only |
| GET `/{id}/recording` | Verify the recording and tracking digests and return frame metadata for the player |
| POST `/{id}/ocr` | Return a transient suggestion and reading counts |
| POST `/{id}/decision` | Save status, version, plate and note. Approval also requires explicit verification. |
| POST `/{id}/challan` | Create or retrieve the single simulation attached to an approved event |

SQLAlchemy creates `evidence/review.sqlite3` on first use. `events` contains the recording and track digests, filename, track, frame, source time, kind, source, reason, score, optional masked image, status, plate, version and timestamps. The digest of the video bytes, track ID and kind form a unique key. Each event has many `decisions` through `event_id`. Decisions preserve status, plate, note and UTC time. The issue timestamp and event ID produce one stable local simulation per event.

**Privacy boundary** · The app downsamples the whole scene to 18 × 12 pixels, blurs it, then overlays the track position. This also obscures the subject, so the overview is for navigation. The operator uses the original authorized video for verification. Failed masking yields metadata only. No raw evidence frames or OCR crops are exported. Imported videos, notes, plate strings, CSV downloads and the SQLite file remain sensitive. Use a trusted single-user computer and keep the service on loopback. The database is unencrypted. Stop the server before removing private data. Removing the review database removes all local decisions and simulations. A controlled retention and deletion workflow remains future work.
