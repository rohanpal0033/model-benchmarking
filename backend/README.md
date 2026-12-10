# Model Benchmarking Backend

FastAPI + PostgreSQL backend for:

1. Human vs Human annotation comparison
2. Model vs Human benchmarking
3. IAA / IRR metrics
4. Detection metrics: precision, recall, F1, IoU
5. Project, dataset, annotator, model and report management
6. JSON annotation upload and normalization
7. CSV, Excel and PDF report generation

## Architecture

```text
Client
  |
  v
FastAPI
  |
  +-- Auth / JWT
  +-- Projects / Datasets
  +-- Annotation Upload
  +-- Normalization
  +-- Human-vs-Human Engine
  +-- Model-vs-Human Engine
  +-- IAA / IRR Metrics
  +-- Report Generator
  |
  +-- PostgreSQL
  +-- Local file storage
```

## 1. Quick start with Docker

Requirements:
- Docker
- Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

API:
- http://localhost:8000
- Swagger: http://localhost:8000/docs

PostgreSQL:
- localhost:5432

## 2. Local Python setup

Python 3.11+ recommended.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

For local development without PostgreSQL, set:

```env
DATABASE_URL=sqlite:///./benchmarking.db
```

## 3. Authentication

Register:

```http
POST /api/v1/auth/register
Content-Type: application/json

{
  "name": "Rohan",
  "email": "rohan@example.com",
  "password": "strong-password"
}
```

Login:

```http
POST /api/v1/auth/login
Content-Type: application/x-www-form-urlencoded

username=rohan@example.com
password=strong-password
```

The response contains an access token. In Swagger, click **Authorize** and enter:

```text
Bearer <token>
```

## 4. Annotation JSON

The normalizer accepts a flexible JSON structure.

Recommended canonical input:

```json
{
  "items": [
    {
      "item_id": "frame_001",
      "annotations": [
        {
          "label": "ball",
          "bbox": [100, 120, 40, 40],
          "confidence": 0.92
        }
      ]
    }
  ]
}
```

Also accepted:
- top-level list of items
- `image_id` / `frame_id`
- `class` / `category` / `category_id`
- `bbox` / `box` / `bounding_box`
- `[x, y, width, height]`
- `[x1, y1, x2, y2]` when `bbox_format` is specified

For reliable benchmarking, use the canonical format.

## 5. Main API flow

```text
Register/Login
    |
Create Project
    |
Create Dataset
    |
Create Annotator / Model
    |
Upload JSON annotation files
    |
Run comparison
    |
Check status/results
    |
Generate report
```

Human-vs-human:

```http
POST /api/v1/comparisons/human-vs-human
```

Model-vs-human:

```http
POST /api/v1/comparisons/model-vs-human
```

## Important

This is the complete backend MVP scaffold. The annotation normalizer is intentionally isolated in:

`app/services/normalization.py`

If your actual `match05.json` / `match05_dedup.json` structure differs, that is the first place we should adapt after testing with your real files. Do not change the comparison engine before validating the input format.

## Final workflow compatibility updates

- Added GET project annotation-file listing.
- Added GET project comparison history.
- Added batch JSON upload endpoint for folder/multi-file uploads.
- Human-vs-human detection agreement uses overlapping clip IDs so missing human clips are coverage gaps, not automatic disagreements.
- Added consensus summary for overlapping clips.
- Added robust missing-clip counts to detection metrics.
- Existing CSV/XLSX/PDF report endpoints remain the source of downloadable reports.

## Multi-task workflow

A project can contain unlimited independent benchmark tasks. Each task has one dataset and an arbitrary participant set:

- Human vs Human: 2+ human annotators.
- Model vs Human: exactly 1 model and 1+ human annotators.
- Model vs Model: 2+ models.

Participant JSON files are stored against the selected dataset and participant identity. Tasks only read files belonging to their own dataset and participants, so results cannot be mixed across tasks.

### Standard agreement metrics

For categorical IAA/IRR the backend reports:

- Cohen's kappa (κ): primary two-rater statistic.
- Fleiss' kappa (κ): primary multi-rater statistic for 3+ raters.
- Krippendorff's alpha (nominal): robust multi-rater agreement statistic reported alongside the primary kappa.

Detection agreement is reported separately using label-constrained bounding-box IoU matching, precision, recall, F1 and mean IoU. The main detection breakdown is release, pitching and impact frames. Missing/extra clips are reported as coverage gaps.

### Model-vs-model interpretation

When no ground-truth/reference annotations are supplied, model-vs-model results rank pairwise agreement/consistency, not absolute accuracy. Absolute accuracy requires a ground-truth reference dataset.
