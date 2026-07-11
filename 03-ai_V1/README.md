# Eshara AI Service

FastAPI service for the AI module of Eshara. It provides Arabic text normalization, dictionary-based sign planning, clip-based avatar MP4 generation, speech/audio-to-avatar conversion, and offline sign-video recognition.

## What This Service Does

- Converts Arabic text into normalized Arabic tokens.
- Converts normalized Arabic into a sign gloss plan using `data/dictionary.json`.
- Generates an avatar video by stitching prepared sign clips.
- Supports multiple avatar rendering modes: `real`, `skeleton`, `clean_real`, and `avatar`.
- Recognizes uploaded isolated sign videos with Egyptian and KArSL recognition profiles.

This is a practical demo-friendly service. Avatar output is clip-based video composition, not a true generated 3D avatar.

## Project Structure

```text
app/
  api/routes/        FastAPI route handlers
  models/            Pydantic request and response schemas
  services/          Normalizer, planner, avatar, STT, and recognition logic
data/
  dictionary.json    Arabic phrase/token to gloss dictionary
  clips/             Real-person MP4 clips for avatar generation
  clean_clips/       Cleaned real-person clips generated from data/clips
  avatar_clips/      Skeleton-rendered clips generated from data/clips
  avatar_motions/    MediaPipe motion JSON assets generated from data/clips
  sign_dataset/      Egyptian sign dataset, one folder per isolated sign class
  processed/         KArSL dataset indexes and extracted keypoint .npy files
models/              Generated sign classifier/model files
outputs/             Generated avatar jobs and temporary media
scripts/             Utility scripts for local demos and training
tests/               Pytest tests
```

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Speech-to-avatar endpoints use `faster-whisper` locally. Speech-video processing also requires `ffmpeg`.

Optional environment variables:

```powershell
$env:ESHARA_STT_MODEL_SIZE = "base"
$env:ESHARA_FFMPEG_PATH = "C:\path\to\ffmpeg.exe"
$env:ESHARA_AVATAR_CROSSFADE_SECONDS = "0.15"
$env:ESHARA_AVATAR_CLEAN_DEBUG_OVERLAY = "true"
```

## Run

```bash
uvicorn app.main:app --reload
```

Open:

```text
http://127.0.0.1:8000/docs
http://127.0.0.1:8000/demo/camera
```

## Avatar Rendering Modes

`render_mode` is optional and defaults to `real`.

- `real`: uses the existing `clip_path` workflow and real-person MP4 clips in `data/clips/`.
- `skeleton`: uses `avatar_clip_path` when available, falling back to `clip_path`.
- `clean_real`: uses `clean_clip_path` when available, falling back to `clip_path`.
- `avatar`: uses `avatar_motion_path` motion JSON assets when available, then falls back to `clean_clip_path`, then `clip_path`.

The default remains `real`, so existing API calls keep using the original real clip pipeline.
`avatar` mode is MediaPipe Motion Avatar Rendering. It is not CWASA, HamNoSys, or SiGML rendering.

## Endpoints

### `GET /health`

Returns service status.

### `POST /text/normalize`

```json
{
  "text": "إِنَّ السَّلَامَ عليكم!"
}
```

### `POST /sign-plan`

```json
{
  "text": "السلام عليكم أنا أريد ماء"
}
```

Response includes normalized text, gloss sequence, dictionary matches, missing tokens, and strategy name.

### `POST /avatar/generate`

```json
{
  "job_id": "demo_001",
  "gloss_sequence": ["I", "WANT", "GO", "SCHOOL"],
  "render_mode": "real"
}
```

If clips are missing, the service returns `missing_clips`. If all clips exist, it normalizes clips to 1280x720, 30 fps, `yuv420p`, removes audio, stitches them with MoviePy, and creates `outputs/{job_id}/avatar.mp4`.

Generate basic demo clips:

```bash
python scripts/create_demo_clips.py
```

Test real mode:

```bash
curl.exe -X POST "http://127.0.0.1:8000/avatar/generate" -H "Content-Type: application/json" -d '{"job_id":"demo_001","gloss_sequence":["I","WANT","GO","SCHOOL"]}'
```

Test skeleton mode after generating skeleton clips:

```bash
curl.exe -X POST "http://127.0.0.1:8000/avatar/generate" -H "Content-Type: application/json" -d '{"job_id":"demo_skeleton_001","gloss_sequence":["I","WANT","GO","SCHOOL"],"render_mode":"skeleton"}'
```

Test clean-real mode after generating clean clips:

```bash
curl.exe -X POST "http://127.0.0.1:8000/avatar/generate" -H "Content-Type: application/json" -d '{"job_id":"demo_clean_001","gloss_sequence":["I","WANT","GO","SCHOOL"],"render_mode":"clean_real"}'
```

Test avatar mode after generating motion assets:

```bash
curl.exe -X POST "http://127.0.0.1:8000/avatar/generate" -H "Content-Type: application/json" -d '{"job_id":"demo_avatar_001","gloss_sequence":["I","WANT","GO","SCHOOL"],"render_mode":"avatar"}'
```

### `POST /convert/text-to-avatar`

Runs normalize text, sign planning, and avatar generation in one call.

```json
{
  "job_id": "demo_text_001",
  "text": "انا اريد الذهاب الى المدرسة",
  "render_mode": "real"
}
```

Use `render_mode="skeleton"` after generating skeleton clips, `render_mode="clean_real"` after generating clean clips, or `render_mode="avatar"` after generating motion assets.

### `POST /convert/audio-to-avatar`

Transcribes Arabic audio, then reuses the text-to-avatar pipeline.

Request type: `multipart/form-data`

Fields:

- `file`: audio file
- `language`: optional, defaults to `ar`
- `render_mode`: optional, `real`, `skeleton`, `clean_real`, or `avatar`; defaults to `real`

Supported audio formats:

```text
.m4a, .mp3, .ogg, .wav, .webm
```

Example:

```bash
curl.exe -X POST "http://127.0.0.1:8000/convert/audio-to-avatar" -F "file=@sample_arabic.wav" -F "language=ar" -F "render_mode=clean_real"
```

### `POST /convert/speech-video-to-avatar`

Extracts Arabic speech audio from a video with `ffmpeg`, transcribes it, then reuses the text-to-avatar pipeline.

Request type: `multipart/form-data`

Fields:

- `file`: speech video file
- `language`: optional, defaults to `ar`
- `render_mode`: optional, `real`, `skeleton`, `clean_real`, or `avatar`; defaults to `real`

Supported video formats:

```text
.mp4, .mov
```

## Rendering Clip Generation

### Real Clips

Real clips live in:

```text
data/clips/
```

Build real clips from the Egyptian dataset and class map:

```bash
python scripts/build_avatar_clips_from_dataset.py
python scripts/build_dictionary_from_class_map.py
```

### MediaPipe Motion Avatar Rendering

MediaPipe Motion Avatar Rendering bootstraps avatar-style motion assets from existing MP4 sign clips. The pipeline is:

```text
Existing MP4 sign clips
→ MediaPipe Holistic landmark extraction
→ normalized motion description JSON
→ avatar motion asset library
→ avatar renderer
→ MP4 output
```

This is not CWASA, HamNoSys, or SiGML rendering. The render mode name is `avatar`.

Generate motion assets:

```bash
python scripts/generate_avatar_motion_assets.py --input-dir data/clips --output-dir data/avatar_motions --fps 30
```

This writes:

```text
data/avatar_motions/
data/avatar_motion_dictionary.json
```

`avatar_motion_dictionary.json` contains `avatar_motion_path` mappings used when `render_mode="avatar"`. If an avatar motion asset is unavailable, `avatar` mode falls back to `clean_clip_path`, then `clip_path`.

### Skeleton Avatar Rendering

Skeleton Avatar Rendering converts real-person clips into landmark-only clips on a plain background. It does not include the original person/video background.

```bash
python scripts/generate_skeleton_avatar_clips.py --input-dir data/clips --output-dir data/avatar_clips --background black --width 720 --height 720 --fps 30
```

The skeleton renderer automatically crops around detected upper-body, pose, and hand landmarks, recenters the skeleton, and scales the signing area so hand motion is easier to see. Hand landmarks are drawn with thicker connections than pose landmarks.

Optional hand zoom boxes:

```bash
python scripts/generate_skeleton_avatar_clips.py --input-dir data/clips --output-dir data/avatar_clips --hand-zoom-boxes --hand-zoom-size 180
```

This writes:

```text
data/avatar_clips/
data/avatar_dictionary.json
```

`avatar_dictionary.json` contains `avatar_clip_path` mappings used only when `render_mode="skeleton"`.

### Clean Real Rendering

Clean Real Rendering creates cleaner demo-ready real-person clips while preserving hand and finger visibility.

```bash
python scripts/generate_clean_real_clips.py --input-dir data/clips --output-dir data/clean_clips --width 1280 --height 720 --fps 30 --enhance
```

Optional crop and debug cleanup:

```bash
python scripts/generate_clean_real_clips.py --crop-top 40 --crop-bottom 20 --crop-left 0 --crop-right 0 --mask-top-left --enhance
```

The script:

- Reads MP4 clips from `data/clips/`.
- Removes audio by writing video-only MP4s.
- Normalizes FPS to 30 by default.
- Normalizes output size to 1280x720 by default.
- Applies optional crop margins.
- Optionally masks top-left debug text/frame counters.
- Optionally applies slight brightness/contrast enhancement.
- Writes cleaned clips to `data/clean_clips/`.
- Writes `data/clean_dictionary.json` with `clean_clip_path` mappings.

`clean_dictionary.json` is used only when `render_mode="clean_real"`. The default `real` mode still uses `clip_path`.

## Sign Recognition

### `POST /sign/recognize`

Default backward-compatible Egyptian Sign Language recognizer. It uses:

```text
data/sign_dataset/
data/sign_class_map.csv
models/sign_classifier.joblib
models/sign_label_map.json
```

### `POST /sign/recognize/egyptian`

Explicit Egyptian recognizer endpoint. Response includes `dataset_profile="egyptian"`.

### `POST /sign/recognize/karsl`

KArSL keypoint GRU recognizer. It uses:

```text
data/raw/karsl_subset/
data/processed/
models/sign_keypoint_model.pt
models/label_encoder.json
```

All sign recognition endpoints are offline, not real-time.

If debug upload saving is needed:

```powershell
$env:ESHARA_SAVE_DEBUG_UPLOADS = "1"
uvicorn app.main:app --reload
```

Saved uploads go to:

```text
outputs/debug_uploads/egyptian/
outputs/debug_uploads/karsl/
```

## Train Recognition Models

Egyptian RandomForest prototype:

```bash
python scripts/extract_sign_features.py
python scripts/train_sign_classifier.py
```

KArSL keypoint GRU workflow:

```bash
python scripts/prepare_karsl_dataset.py
python scripts/extract_mediapipe_keypoints.py --max-frames 40
python scripts/train_keypoint_recognizer.py --epochs 30 --batch-size 16 --learning-rate 0.001 --device auto
python scripts/evaluate_keypoint_recognizer.py --split test --device auto
```

Dataset folder names are preserved as class labels. Arabic labels and glosses come only from mapping CSV files when provided.

## Tests

```bash
python -m pytest
```
