# Tech Lead Localhost Checklist

## Core workflow
- [ ] Create/login to a user account.
- [ ] Create a project.
- [ ] Register at least two model participants.
- [ ] Upload the `.pth` checkpoints.
- [ ] Upload the frozen benchmark clip ZIP and explicit Ground Truth JSON.
- [ ] Confirm Ground Truth coverage is validated.
- [ ] Create a Model-vs-Model task with the selected models.
- [ ] Start the task.
- [ ] Observe live inference progress and generated JSON files.
- [ ] Observe evaluation progress after JSON generation; no inference restart should occur.
- [ ] Observe ranking/selection/reporting phases.
- [ ] Confirm task becomes `completed`.
- [ ] Confirm PDF/XLSX/CSV reports are ready.
- [ ] Confirm the selected model is available through the Prediction API.

## Failure/recovery cases
- Existing complete JSON predictions are reused; inference is skipped.
- Partially generated predictions resume from missing JSON files.
- Invalid UTF-8/legacy JSON is handled through encoding fallbacks.
- Runner stderr/stdout decoding cannot fail because of a single invalid byte.
- Evaluation uses frame-indexed matching rather than a full cross-frame Cartesian comparison.
- A failed task can be run again without deleting completed predictions.

## Local endpoints
- Frontend: `http://127.0.0.1:5173`
- Backend: `http://127.0.0.1:8000`
- Swagger/OpenAPI: `http://127.0.0.1:8000/docs`
- Health: `http://127.0.0.1:8000/health`
