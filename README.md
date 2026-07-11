# Eshara (إشارة)

> An end-to-end sign-language platform for Arabic communication, combining a Flutter mobile application, FastAPI AI services, sign-video recognition, and multiple avatar-rendering workflows.

## Overview

Eshara is designed to reduce communication barriers between deaf or hard-of-hearing users and Arabic-speaking communities.

The platform supports two main directions:

- **Sign to text**: upload or record an isolated sign-language video and classify the performed sign.
- **Text, audio, or speech video to sign**: normalize Arabic input, generate a sign plan, and render the resulting sequence using prepared clips, MediaPipe-based motion assets, or an optional SiGML/CWASA 3D avatar player.

The repository also includes training, evaluation, preprocessing, and dataset utilities used by the AI module.

---

## Main Features

### Sign-to-Text Recognition

- Isolated sign-video recognition.
- Egyptian sign-language recognition profile.
- KArSL keypoint-based GRU recognition profile.
- Offline inference through FastAPI endpoints.
- Model evaluation outputs, including confusion matrices and training metrics.

### Text/Audio-to-Sign Conversion

- Arabic text normalization.
- Dictionary-based gloss planning.
- Arabic audio transcription using `faster-whisper`.
- Speech extraction from uploaded videos using `ffmpeg`.
- Detection and reporting of unmatched words or missing sign assets.

### Avatar Rendering

The AI service supports these rendering modes:

| Mode | Description |
|---|---|
| `real` | Uses prepared real-person MP4 sign clips. |
| `skeleton` | Uses landmark-only skeleton clips. |
| `clean_real` | Uses cleaned and normalized real-person clips. |
| `avatar` | Uses MediaPipe motion assets with fallback to clean or real clips. |

An optional browser-based 3D avatar integration is also available through the Algerian Sign Language avatar project. This integration uses **HamNoSys**, **SiGML**, and **CWASA**, and returns a playable web URL rather than an MP4 file.

### Flutter Application

- Camera recording and video upload.
- Sign-to-text and text-to-sign flows.
- Video playback.
- Arabic and English localization.
- BLoC-based state management.
- REST API integration using `dio`.
- Local authentication-token storage.

---

## High-Level Architecture

```text
Flutter Mobile App
        |
        | REST API
        v
FastAPI AI Service
        |
        +--> Arabic normalization
        +--> Sign planning / dictionary matching
        +--> Speech-to-text
        +--> Sign-video recognition
        +--> Clip or motion-based avatar rendering
        |
        +--> Optional SiGML/CWASA avatar-player URL
```

---

## Backend Project Structure

```text
app/
  api/routes/              FastAPI route handlers
  models/                  Pydantic request and response schemas
  services/                Normalization, planning, STT, avatar, and recognition logic

data/
  dictionary.json          Arabic token/phrase-to-gloss dictionary
  sign_class_map.csv       Sign classes and labels
  clips/                   Real-person sign clips
  clean_clips/             Cleaned real-person clips
  avatar_clips/            Skeleton-rendered clips
  avatar_motions/          MediaPipe motion JSON assets
  sign_dataset/            Egyptian isolated-sign dataset
  raw/                     Raw KArSL or other source data
  processed/               Extracted features and prepared indexes

models/
  sign_classifier.joblib   Egyptian recognition model, when generated
  sign_label_map.json      Egyptian model label mapping
  sign_keypoint_model.pt   KArSL keypoint model, when generated
  label_encoder.json       KArSL label encoder
  training_metrics.json    Training history and metrics
  evaluation_metrics.json  Evaluation summary
  confusion_matrix.csv     Confusion-matrix values

outputs/
  debug_uploads/           Optional saved inference uploads
  <job_id>/avatar.mp4      Generated avatar videos

scripts/
  Dataset preparation, feature extraction, training, evaluation,
  clip generation, and utility scripts

tests/
  Automated tests

avatar_patch/
  Optional patched CWASA web-player page

tools/
  Utility scripts, including available-gloss extraction
```

> Large datasets, generated videos, and model weights should normally be excluded from regular Git history or stored using Git LFS. Small JSON/CSV metadata and evaluation files can be committed directly.

---

## Requirements

### Backend

- Python 3.10 or newer
- `ffmpeg` for speech-video processing
- A virtual environment is recommended
- GPU is optional; supported training/inference code may use it when available

### Flutter Application

- Flutter SDK 3.x
- Android Studio, VS Code, or another Flutter-compatible IDE
- Android emulator, iOS simulator, or physical device

### Optional 3D Avatar Player

- A modern browser with WebGL support
- A static web server
- The external Algerian Sign Language avatar repository

---

## Backend Setup

### 1. Create and activate a virtual environment

#### Windows PowerShell

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

#### macOS/Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure optional environment variables

#### Windows PowerShell

```powershell
$env:ESHARA_STT_MODEL_SIZE = "base"
$env:ESHARA_FFMPEG_PATH = "C:\path\to\ffmpeg.exe"
$env:ESHARA_AVATAR_CROSSFADE_SECONDS = "0.15"
$env:ESHARA_AVATAR_CLEAN_DEBUG_OVERLAY = "true"
$env:ESHARA_SAVE_DEBUG_UPLOADS = "0"
```

#### macOS/Linux

```bash
export ESHARA_STT_MODEL_SIZE="base"
export ESHARA_FFMPEG_PATH="/path/to/ffmpeg"
export ESHARA_AVATAR_CROSSFADE_SECONDS="0.15"
export ESHARA_AVATAR_CLEAN_DEBUG_OVERLAY="true"
export ESHARA_SAVE_DEBUG_UPLOADS="0"
```

### 4. Run the API

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open:

```text
http://127.0.0.1:8000/docs
http://127.0.0.1:8000/demo/camera
```

---

## Flutter Setup

From the Flutter application directory:

```bash
flutter pub get
flutter run
```

Before running the app, set the API base URL to the machine hosting the FastAPI service.

Typical local-development URLs:

| Client | API base URL |
|---|---|
| Android emulator | `http://10.0.2.2:8000` |
| iOS simulator | `http://127.0.0.1:8000` |
| Physical device | `http://<your-computer-LAN-IP>:8000` |

The computer and physical device must be on the same network when using a local API server.

### Flutter UI Assets

#### Cairo Font

The mobile application can use the Cairo font family for Arabic and Latin UI text. The font package may contain a variable font and separate static weights. Register only the font files actually used by the app in `pubspec.yaml`, for example:

```yaml
flutter:
  fonts:
    - family: Cairo
      fonts:
        - asset: assets/fonts/Cairo-Regular.ttf
        - asset: assets/fonts/Cairo-SemiBold.ttf
          weight: 600
        - asset: assets/fonts/Cairo-Bold.ttf
          weight: 700
```

Retain the font's `OFL.txt` license file when redistributing it.

#### iOS Launch Screen

Launch-screen images can be replaced inside the Flutter iOS project. Open the workspace with:

```bash
open ios/Runner.xcworkspace
```

Then select `Runner/Assets.xcassets` in Xcode and replace the relevant launch-image assets.

---

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Check service status. |
| `POST` | `/text/normalize` | Normalize Arabic text. |
| `POST` | `/sign-plan` | Convert Arabic text to a gloss plan. |
| `POST` | `/avatar/generate` | Generate an avatar MP4 from a gloss sequence. |
| `POST` | `/convert/text-to-avatar` | Run text normalization, sign planning, and avatar generation. |
| `POST` | `/convert/audio-to-avatar` | Transcribe Arabic audio and generate an avatar result. |
| `POST` | `/convert/speech-video-to-avatar` | Extract speech from video and generate an avatar result. |
| `POST` | `/sign/recognize` | Run the default isolated-sign recognizer. |
| `POST` | `/sign/recognize/egyptian` | Run the Egyptian recognition profile. |
| `POST` | `/sign/recognize/karsl` | Run the KArSL keypoint-GRU profile. |

The exact response schema is documented in Swagger UI at `/docs`.

---

## API Examples

### Normalize Arabic text

```bash
curl -X POST "http://127.0.0.1:8000/text/normalize" \
  -H "Content-Type: application/json" \
  -d "{\"text\":\"إِنَّ السَّلَامَ عليكم!\"}"
```

### Build a sign plan

```bash
curl -X POST "http://127.0.0.1:8000/sign-plan" \
  -H "Content-Type: application/json" \
  -d "{\"text\":\"السلام عليكم أنا أريد ماء\"}"
```

### Generate an avatar video

```bash
curl -X POST "http://127.0.0.1:8000/avatar/generate" \
  -H "Content-Type: application/json" \
  -d "{\"job_id\":\"demo_001\",\"gloss_sequence\":[\"I\",\"WANT\",\"GO\",\"SCHOOL\"],\"render_mode\":\"real\"}"
```

### Convert Arabic audio to avatar

```bash
curl -X POST "http://127.0.0.1:8000/convert/audio-to-avatar" \
  -F "file=@sample_arabic.wav" \
  -F "language=ar" \
  -F "render_mode=clean_real"
```

### Recognize an isolated sign video

```bash
curl -X POST "http://127.0.0.1:8000/sign/recognize/karsl" \
  -F "file=@sample_sign.mp4"
```

---

## Avatar Asset Generation

### Build Real Sign Clips

```bash
python scripts/build_avatar_clips_from_dataset.py
python scripts/build_dictionary_from_class_map.py
```

Generated clips are stored in:

```text
data/clips/
```

### Generate Skeleton Clips

```bash
python scripts/generate_skeleton_avatar_clips.py \
  --input-dir data/clips \
  --output-dir data/avatar_clips \
  --background black \
  --width 720 \
  --height 720 \
  --fps 30
```

Optional hand zoom:

```bash
python scripts/generate_skeleton_avatar_clips.py \
  --input-dir data/clips \
  --output-dir data/avatar_clips \
  --hand-zoom-boxes \
  --hand-zoom-size 180
```

### Generate Clean Real Clips

```bash
python scripts/generate_clean_real_clips.py \
  --input-dir data/clips \
  --output-dir data/clean_clips \
  --width 1280 \
  --height 720 \
  --fps 30 \
  --enhance
```

### Generate MediaPipe Motion Assets

```bash
python scripts/generate_avatar_motion_assets.py \
  --input-dir data/clips \
  --output-dir data/avatar_motions \
  --fps 30
```

This creates motion JSON files and an avatar-motion dictionary used by `render_mode="avatar"`.

---

## Optional Minimal Prediction Service

A lightweight deployment can expose only a single video-classification endpoint. A typical structure is:

```text
data/
  best_arabic_sign_model.keras
  label_map_arabic.json
main.py
predict.py
utils.py
requirements.txt
```

Run it with:

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

The minimal service accepts a multipart video upload through `POST /predict` and returns a response such as:

```json
{
  "label": "example_sign",
  "score": 0.97
}
```

Use this layout only when deploying the standalone predictor. The full Eshara service uses `app.main:app` and the endpoint set documented above.

---

## Recognition Training and Evaluation

### Egyptian RandomForest Workflow

```bash
python scripts/extract_sign_features.py
python scripts/train_sign_classifier.py
```

Expected outputs may include:

```text
models/sign_classifier.joblib
models/sign_label_map.json
```

### KArSL Keypoint-GRU Workflow

```bash
python scripts/prepare_karsl_dataset.py

python scripts/extract_mediapipe_keypoints.py \
  --max-frames 40

python scripts/train_keypoint_recognizer.py \
  --epochs 30 \
  --batch-size 16 \
  --learning-rate 0.001 \
  --device auto

python scripts/evaluate_keypoint_recognizer.py \
  --split test \
  --device auto
```

### Generated Evaluation Artifacts

| File | Purpose |
|---|---|
| `data/sign_class_map.csv` | Maps dataset classes to display labels or glosses. |
| `models/label_encoder.json` | Stores the class order used by the trained model. |
| `models/training_metrics.json` | Stores training and validation metrics across epochs. |
| `models/evaluation_metrics.json` | Stores final evaluation metrics. |
| `models/confusion_matrix.csv` | Stores the confusion matrix for analysis and visualization. |

Keep the label encoder and class map synchronized with the model used in production.

---

## Optional SiGML/CWASA 3D Avatar Integration

The optional 3D avatar workflow is separate from the clip-based and MediaPipe-based renderer.

It uses:

- HamNoSys for sign notation
- SiGML files for individual signs
- CWASA for browser-based 3D rendering
- A patched `index.html` that reads words from the URL

### Clone and run the avatar player

```bash
git clone https://github.com/linuxscout/algerianSignLanguage-avatar.git

cp avatar_patch/index.html \
  algerianSignLanguage-avatar/web-simulator/index.html

cd algerianSignLanguage-avatar/web-simulator

python3 -m http.server 8081
```

Open:

```text
http://localhost:8081/index.html?words=أنا
```

For production use, deploy the `web-simulator` directory to a publicly accessible static host. A `localhost` URL cannot be opened by other users or remote mobile devices.

### Refresh the available-gloss list

```bash
python tools/extract_available_glosses.py \
  --sigml-dir /path/to/algerianSignLanguage-avatar/data/sigml \
  --output data/available_glosses.json
```

Only glosses with a matching `.sigml` file should be marked as playable.

---

## Important Rendering Distinction

The project contains two different avatar concepts:

1. **Clip/MediaPipe rendering**
   - Produces MP4 output.
   - Uses prepared clips, skeleton clips, cleaned clips, or motion JSON.
   - Runs inside the FastAPI service.

2. **SiGML/CWASA rendering**
   - Runs live in the browser through WebGL.
   - Produces a playable page URL, not an MP4 file.
   - Depends on the external Algerian Sign Language avatar project.

These two pipelines should not be described as the same renderer.

---

## Tests

Run the backend test suite:

```bash
python -m pytest
```

Before committing model updates, verify that:

```bash
git status
python -m pytest
```

Training and evaluation scripts should also be rerun when the class map or label encoder changes.

---

## Git and Large Files

Commit source code and small metadata files normally:

```bash
git add app data/sign_class_map.csv \
  models/confusion_matrix.csv \
  models/evaluation_metrics.json \
  models/label_encoder.json \
  models/training_metrics.json \
  README.md

git commit -m "Add model evaluation artifacts and project documentation"

git push
```

For large model weights or datasets, use Git LFS:

```bash
git lfs install
git lfs track "*.pt" "*.pth" "*.keras" "*.h5" "*.joblib"
git add .gitattributes
```

Do not commit generated videos, temporary uploads, virtual environments, or secrets.

Recommended `.gitignore` entries:

```gitignore
.venv/
venv/
__pycache__/
*.pyc
.env
outputs/
data/raw/
data/processed/
*.mp4
*.mov
*.wav
*.m4a
```

Adjust the ignore rules when a specific dataset or generated asset is intentionally versioned.

---

## Security Notes

- Never commit `.env` files or API keys.
- Validate uploaded file types and sizes.
- Use authentication and rate limiting before public deployment.
- Store production outputs in managed object storage rather than the local filesystem.
- Review third-party licenses before redistributing datasets, avatar assets, or trained weights.

---

## Third-Party Components and Attribution

The optional Algerian Sign Language 3D avatar component is based on:

- `linuxscout/algerianSignLanguage-avatar`
- HamNoSys
- SiGML
- CWASA

That external project is distributed under **CC BY-NC 4.0** according to its documentation. Preserve its attribution and comply with its license when using or redistributing its assets.

The license for the main Eshara repository should be defined in the root `LICENSE` file. Do not assume that the third-party avatar license automatically applies to all Eshara source code.

---

## Contributing

1. Create a feature branch:

   ```bash
   git checkout -b feature/your-feature
   ```

2. Commit the changes:

   ```bash
   git add .
   git commit -m "Describe the change"
   ```

3. Push the branch:

   ```bash
   git push -u origin feature/your-feature
   ```

4. Open a pull request and include:
   - A clear description
   - Test results
   - API or UI screenshots when relevant
   - Model metrics when changing recognition behavior

---

## License

Add the main project license in a root-level `LICENSE` file.

Third-party datasets, models, fonts, and avatar assets may use different licenses. Their original notices and attribution requirements must be retained.
