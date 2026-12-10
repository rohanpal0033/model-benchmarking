# Model Benchmarking Platform — Final Frontend

React + TypeScript + Vite frontend for the Human-vs-Human IAA/IRR and Model-vs-Human benchmarking workflow.

## Workflow implemented

1. Register / Login
2. Dashboard
3. Create Project
4. Choose exactly one pipeline:
   - Human vs Human → IAA / IRR
   - Model vs Human → model benchmark
5. Upload JSON files
   - select multiple JSON files
   - select an entire folder of JSON files
6. Backend validates and normalizes every JSON
7. Select human annotation files / model file
8. Configure IoU threshold
9. Start comparison
10. Poll comparison status
11. Human report:
    - Cohen's kappa
    - Fleiss' kappa
    - Krippendorff's alpha
    - pairwise metrics
    - consensus summary
    - clip coverage
12. Model report:
    - precision
    - recall
    - F1
    - IoU
    - TP / FP / FN
    - per-human results
    - human ceiling
13. Dashboard analytics
14. Export backend-generated CSV / Excel / PDF

## Important evaluation rule

IAA/IRR is human-vs-human only. Model-vs-human metrics are reported separately. Human agreement uses overlapping clip IDs; missing human clips are reported as coverage gaps rather than automatically being treated as disagreement. Model misses remain benchmark false negatives.

## Run

Backend:

```bash
cd ../model-benchmarking-backend
source .venv/bin/activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend:

```bash
cp .env.example .env
./run_all.sh
```

Open:

```text
http://127.0.0.1:5173
```

Backend API:

```text
http://127.0.0.1:8000/api/v1
```

## Browser folder upload

The folder picker uses the browser directory-upload capability (`webkitdirectory`). All selected `.json` files are sent to the backend in batches of 25. This supports large sets such as 9 annotators × 100 clips without requiring the user to select each JSON one-by-one.

## User workflow

Create a project first. Then create unlimited independent tasks. Each task has a single dataset and its own participants/models and JSON uploads.

- Human vs Human: add 2 or more human annotators.
- Model vs Human: add exactly 1 model and 1 or more human annotators.
- Model vs Model: add 2 or more models.

Each participant card is independent. Adding a participant creates a new blank card and never overwrites an existing participant. Existing participants can be selected from the project registry.

The task builder explains the comparison and highlights release, pitching and impact frames as the primary detection frames.
