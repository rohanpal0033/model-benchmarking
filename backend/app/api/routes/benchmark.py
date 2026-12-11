from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile,BadZipFile
import json,re,shutil
from fastapi import APIRouter,Depends,File,Form,HTTPException,UploadFile
from sqlalchemy.orm import Session
from app.api.deps import get_current_user,get_owned_project
from app.core.config import settings
from app.core.database import get_db
from app.models.dataset import Dataset
from app.models.user import User
from app.services.mvm_benchmark import load_json_bytes, load_json_robust
router=APIRouter(prefix="/projects/{project_id}/benchmark-datasets",tags=["Benchmark Datasets"]); VIDEO_EXTS={".mp4",".mov",".avi",".mkv"}
def sid(stem):
 return stem
def extract(z,root):
 rr=root.resolve()
 for i in z.infolist():
  n=i.filename.replace("\\","/")
  if n.startswith("/") or ".." in Path(n).parts:raise ValueError(f"Unsafe ZIP entry: {i.filename}")
  t=(root/n).resolve()
  if rr not in t.parents and t!=rr:raise ValueError(f"Unsafe ZIP entry: {i.filename}")
 z.extractall(root)
def _safe_extract_zip(z: ZipFile, root: Path):
    rr = root.resolve()
    for i in z.infolist():
        n = i.filename.replace("\\", "/")
        if n.startswith("/") or ".." in Path(n).parts:
            raise ValueError(f"Unsafe ZIP entry: {i.filename}")
        t = (root / n).resolve()
        if rr not in t.parents and t != rr:
            raise ValueError(f"Unsafe ZIP entry: {i.filename}")
    z.extractall(root)

def _save_ground_truth(files: list[UploadFile], reference: Path):
    reference.mkdir(parents=True, exist_ok=True)
    if not files:
        raise ValueError("Ground Truth is required. Upload Ground Truth JSON files or a Ground Truth ZIP.")
    saved = 0
    for file in files:
        name = Path(file.filename or "").name
        if not name:
            continue
        data = file.file.read()
        if name.lower().endswith(".zip"):
            import io
            try:
                with ZipFile(io.BytesIO(data)) as z:
                    _safe_extract_zip(z, reference)
            except BadZipFile as exc:
                raise ValueError(f"Invalid Ground Truth ZIP: {name}") from exc
        elif name.lower().endswith(".json"):
            try:
                load_json_bytes(data, name)
            except Exception as exc:
                raise ValueError(f"Invalid Ground Truth JSON: {name}") from exc
            (reference / name).write_bytes(data)
        else:
            raise ValueError(f"Ground Truth must be JSON or ZIP: {name}")
        saved += 1
    if not list(reference.rglob("*.json")):
        raise ValueError("Ground Truth upload contains no JSON files")
    return saved

def _json_source_id(path: Path) -> str | None:
    """Read a stable source id from GT metadata, falling back to the filename."""
    try:
        obj = load_json_robust(path)
    except Exception:
        return None
    if not isinstance(obj, dict):
        return None
    candidates = [obj]
    for key in ("gt", "ground_truth", "metadata", "meta"):
        value = obj.get(key)
        if isinstance(value, dict):
            candidates.append(value)
    for item in candidates:
        for key in ("source_id", "video_name", "video", "input_file", "filename", "file_name"):
            value = item.get(key)
            if value:
                return sid(str(value))
    return None


def make_manifest(root: Path, reference: Path, limit: int | None = None):
    vids = sorted(
        [p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in VIDEO_EXTS and not p.name.startswith(".")],
        key=lambda p: (sid(p.stem), str(p).lower()),
    )
    js = sorted([p for p in reference.rglob("*.json") if not p.name.startswith(".")], key=lambda p: p.name.lower())
    if not vids:
        raise ValueError("Benchmark clips ZIP must contain video clips")
    if not js:
        raise ValueError("Ground Truth must contain at least one JSON file")

    # Ground Truth matching prefers metadata inside the JSON. Filename matching is
    # only the fallback, so clip_001.mp4 can match clip_001_anything.json.
    by: dict[str, list[Path]] = {}
    for p in js:
        key = _json_source_id(p) or sid(p.stem)
        by.setdefault(key, []).append(p)

    if not limit or limit <= 0 or len(vids) <= limit:
        sel = vids
    elif limit == 1:
        sel = [vids[0]]
    else:
        sel = [vids[round(i * (len(vids) - 1) / (limit - 1))] for i in range(limit)]

    rows, missing = [], []
    for v in sel:
        source_id = sid(v.stem)
        matches = by.get(source_id, [])
        if not matches:
            missing.append(f"{v.name} (source {source_id})")
            continue
        gt = matches[0]
        rows.append({
            "source_id": source_id,
            "video": str(v.relative_to(root)),
            "ground_truth": str(gt.relative_to(root.parent)),
            "video_name": v.name,
            "ground_truth_file": gt.name,
        })
    if missing:
        raise ValueError("Ground Truth JSON missing for: " + ", ".join(missing[:10]))
    return rows, len(vids)

@router.post("", status_code=201)
async def upload_benchmark_dataset(
    project_id: int,
    file: UploadFile = File(...),
    name: str = Form(...),
    clip_limit: int | None = Form(None),
    ground_truth_files: list[UploadFile] | None = File(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_project(project_id, user, db)
    if not file.filename or Path(file.filename).suffix.lower() != ".zip":
        raise HTTPException(400, "Benchmark clips must be uploaded as a ZIP")
    if clip_limit is not None and clip_limit < 1:
        clip_limit = None
    base = Path(settings.storage_dir) / str(project_id) / "benchmark_datasets" / uuid4().hex
    base.mkdir(parents=True)
    archive = base / "benchmark_clips.zip"
    root = base / "clips"
    reference = base / "reference"
    root.mkdir(); reference.mkdir()
    try:
        with archive.open("wb") as out_file:
            shutil.copyfileobj(file.file, out_file, length=4 * 1024 * 1024)
        with ZipFile(archive) as z:
            _safe_extract_zip(z, root)
        archive.unlink(missing_ok=True)
        _save_ground_truth(ground_truth_files or [], reference)
        rows, total = make_manifest(root, reference, clip_limit)
    except (BadZipFile, ValueError) as e:
        shutil.rmtree(base, ignore_errors=True)
        raise HTTPException(422, str(e))
    except OSError as e:
        shutil.rmtree(base, ignore_errors=True)
        raise HTTPException(507, f"Storage write failed (check free disk space): {e}")
    meta = {
        "kind": "mvm_benchmark",
        "package_root": str(base),
        "clips_root": str(root),
        "reference_root": str(reference),
        "total_clips": total,
        "evaluated_clips": len(rows),
        "clip_limit": clip_limit or len(rows),
        "manifest": rows,
        "ground_truth": {"source": "Explicitly uploaded human-annotated Ground Truth JSON", "required": True, "coverage": 1.0},
        "selection": "deterministic evenly spaced subset" if (clip_limit and clip_limit < total) else "full dataset",
    }
    ds = Dataset(project_id=project_id, name=name.strip() or f"Frozen Benchmark — {len(rows)} clips", total_items=len(rows), metadata_json=meta)
    db.add(ds); db.commit(); db.refresh(ds)
    return ds
