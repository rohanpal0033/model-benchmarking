import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api } from "../lib/api";
import type { Dataset, Participant, Pipeline, Project, Task } from "../types";
import FileBatchPicker from "../components/FileBatchPicker";

type Row = { key: string; kind: "human" | "model"; existingId: number | null; name: string; files: File[] };
type CR = { key: string; existingId: number | null; name: string; file: File | null };
const uid = () => Math.random().toString(36).slice(2);
const labels: Record<Pipeline, string> = {
  human_vs_human: "Human vs Human",
  model_vs_human: "Model vs Human",
  model_vs_model: "Model vs Model"
};

export default function ProjectDetail() {
  const { id } = useParams();
  const [searchParams] = useSearchParams();
  const pid = Number(id);
  const nav = useNavigate();
  const [p, setP] = useState<Project | null>(null);
  const [ds, setDs] = useState<Dataset[]>([]);
  const [humans, setHumans] = useState<Participant[]>([]);
  const [models, setModels] = useState<Participant[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [type, setType] = useState<Pipeline>("model_vs_model");
  const [taskName, setTaskName] = useState("");
  const [datasetChoice, setDatasetChoice] = useState("new");
  const [newDataset, setNewDataset] = useState("");
  const [iou, setIou] = useState(0.5);
  const [rows, setRows] = useState<Row[]>(initialRows("model_vs_model"));
  const [gtBatchFiles, setGtBatchFiles] = useState<File[]>([]);
  const [cr, setCr] = useState<CR[]>(initialCR("model_vs_model"));
  const [zip, setZip] = useState<File | null>(null);
  const [groundTruthFiles, setGroundTruthFiles] = useState<File[]>([]);
  const [limit, setLimit] = useState<number | "">("");
  const [benchName, setBenchName] = useState("Frozen Benchmark");
  const [service, setService] = useState<"ball_tracking" | "stump_detection" | "pitch_detection">("ball_tracking");
  const [threshold, setThreshold] = useState(80);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  const modelsParam = searchParams.get("models") || "";

  useEffect(() => {
    Promise.all([api.project(pid), api.datasets(pid), api.annotators(pid), api.models(pid), api.tasks(pid)])
      .then(([p, d, h, m, t]) => {
        setP(p);
        setDs(d);
        setHumans(h);
        setModels(m);
        setTasks(t);
        if (modelsParam && type === "model_vs_model") {
          const sids = modelsParam.split(",").map(Number).filter(Boolean);
          const ini = sids.map(sid => {
            const found = m.find(x => x.id === sid);
            return { key: uid(), existingId: sid, name: found?.name || "", file: null };
          });
          if (ini.length > 0) setCr(ini);
        }
      })
      .catch(e => setMsg(e.message));
  }, [pid, modelsParam, type]);

  const choose = (t: Pipeline) => {
    setType(t);
    setMsg("");
    if (t === "model_vs_model" || t === "model_vs_human") {
      setCr(initialCR(t));
      setDatasetChoice("new");
    } else {
      setRows(initialRows(t));
      setGtBatchFiles([]);
      setDatasetChoice("new");
    }
  };

  const add = (k: "human" | "model") => setRows(v => [...v, { key: uid(), kind: k, existingId: null, name: "", files: [] }]);
  const upRow = (k: string, p: Partial<Row>) => setRows(v => v.map(x => x.key === k ? { ...x, ...p } : x));
  const upCr = (k: string, p: Partial<CR>) => setCr(v => v.map(x => x.key === k ? { ...x, ...p } : x));

  async function participant(r: Row) {
    if (r.existingId) return r.existingId;
    if (!r.name.trim()) throw Error(`Enter a name for ${r.kind}`);
    const x = r.kind === "human" ? await api.createAnnotator(pid, r.name.trim()) : await api.createModel(pid, r.name.trim());
    r.existingId = x.id;
    r.name = x.name;
    return x.id;
  }

  async function detection(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMsg("");
    try {
      let did: number;
      if (datasetChoice === "new") {
        if (!newDataset.trim()) throw Error("Enter a dataset name");
        did = (await api.createDataset(pid, newDataset.trim())).id;
      } else {
        did = Number(datasetChoice);
      }
      if (!gtBatchFiles.length && datasetChoice === "new") {
        throw Error("Upload Ground Truth JSON file(s) or ZIP so we can rank which human annotated most accurately");
      }
      if (gtBatchFiles.length > 0) {
        const gtRes = await api.uploadAnnotationsBatch(pid, gtBatchFiles, "ground_truth", did);
        if (gtRes.failed_count) throw Error(`${gtRes.failed_count} Ground Truth file(s) failed: ${gtRes.failed[0]?.error || ""}`);
      }
      const ps = [] as any[];
      for (const r of rows) {
        if (!r.files.length) throw Error(`Upload JSON files for ${r.name || "each annotator"}`);
        const id = await participant(r);
        const n = r.name;
        const u = await api.uploadAnnotationsBatch(pid, r.files, r.kind, did, id);
        if (u.failed_count) throw Error(`${u.failed_count} JSON file(s) failed for ${n}`);
        ps.push({ participant_type: r.kind, participant_id: id, display_name: n });
      }
      const t = await api.createTask(pid, {
        name: taskName.trim() || `${labels[type]} task ${tasks.length + 1}`,
        pipeline_type: type,
        dataset_id: did,
        iou_threshold: iou,
        participants: ps
      });
      await api.runTask(pid, t.id);
      nav(`/projects/${pid}/tasks/${t.id}`);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Could not create task");
    } finally {
      setBusy(false);
    }
  }

  async function mvm(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMsg("");
    try {
      if (datasetChoice === "new") {
        if (!zip) throw Error("Upload the benchmark clips ZIP");
        if (!groundTruthFiles.length) throw Error("Upload Human Ground Truth JSON files (or Ground Truth ZIP) before running the benchmark");
      } else if (!Number(datasetChoice)) {
        throw Error("Select a Frozen Benchmark Dataset");
      }

      const minModels = type === "model_vs_human" ? 1 : 2;
      if (cr.length < minModels) {
        throw Error(type === "model_vs_human" ? "Add at least 1 model checkpoint" : "Add at least 2 models");
      }
      for (const r of cr) {
        const libModel = r.existingId && r.existingId > 0 ? models.find(m => m.id === r.existingId) : null;
        if (r.existingId === -1) {
          throw Error("Select '+ Upload new candidate model' or pick an existing model from the library");
        }
        if (!r.existingId && !r.file) {
          throw Error("Select a .pth / .pt file for each new model");
        }
        if (libModel && !libModel.has_checkpoint && !r.file) {
          throw Error(`Upload a .pth / .pt checkpoint for ${libModel.name}`);
        }
        if (!r.existingId && !r.name.trim() && !r.file) {
          throw Error("Enter a model name");
        }
      }

      let did: number;
      if (datasetChoice === "new") {
        const effectiveLimit = typeof limit === "number" && limit > 0 ? limit : undefined;
        const autoName = effectiveLimit ? `Frozen Benchmark — ${effectiveLimit} clips` : "Frozen Benchmark — All clips";
        const d = await api.uploadBenchmarkDataset(pid, zip!, groundTruthFiles, benchName.trim() || autoName, effectiveLimit);
        did = d.id;
        setDs(v => [d, ...v]);
      } else {
        did = Number(datasetChoice);
      }

      const ps: any[] = [], files: File[] = [], ids: number[] = [];
      for (const r of cr) {
        let id = r.existingId;
        const resolvedName = r.name.trim() || (r.file ? r.file.name.replace(/\.(pth|pt)$/i, "") : "");
        if (!id || id < 0) {
          if (!resolvedName) throw Error("Enter a model name");
          const x = await api.createModel(pid, resolvedName);
          id = x.id;
          setModels(v => [x, ...v]);
        }
        ps.push({ participant_type: "model", participant_id: id, display_name: resolvedName });
        if (r.file) {
          ids.push(id);
          files.push(r.file);
        }
      }
      if (files.length > 0) {
        await api.uploadCheckpoints(pid, files, ids);
      }
      const t = await api.createTask(pid, {
        name: taskName.trim() || `${labels[type]} task ${tasks.length + 1}`,
        pipeline_type: type,
        dataset_id: did,
        iou_threshold: 0.5,
        participants: ps
      });
      await api.runTask(pid, t.id);
      nav(`/projects/${pid}/tasks/${t.id}`);
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Could not create benchmark");
    } finally {
      setBusy(false);
    }
  }

  if (!p) return <div className="page"><div className="loading">Loading project…</div></div>;

  const isCheckpointMode = type === "model_vs_model" || type === "model_vs_human";
  const bds = ds.filter(x => x.metadata_json?.kind === "mvm_benchmark");

  return (
    <div className="page">
      {/* Crisp Header */}
      <header className="page-header">
        <div>
          <div className="breadcrumbs">
            <Link to="/projects">Projects</Link>
            <span>/</span>
            <span>{p.name}</span>
          </div>
          <h1>{p.name}</h1>
          <p>{p.description || "Manage, benchmark and deploy your computer vision models."}</p>
        </div>
        <div className="header-actions">
          <Link to={`/projects/${pid}/models`} className="btn-secondary">
            📦 Model Library
          </Link>
          <span className="badge-pill">Ready to Benchmark</span>
        </div>
      </header>

      {msg && <div className="alert-error">{msg}</div>}

      {/* Step 1: Comparison Type Selector */}
      <section className="clean-card">
        <div className="card-header">
          <h2>1. Select Benchmark Mode</h2>
          <p>Choose your evaluation scenario: candidate model comparison, human baseline, or rater agreement.</p>
        </div>
        <div className="mode-grid">
          {(Object.keys(labels) as Pipeline[]).map(t => (
            <div
              key={t}
              className={`mode-card ${type === t ? "active" : ""}`}
              onClick={() => choose(t)}
            >
              <div className="mode-card-radio">
                <div className={`radio-dot ${type === t ? "checked" : ""}`} />
              </div>
              <div className="mode-card-content">
                <strong>{labels[t]}</strong>
                <span>
                  {t === "human_vs_human"
                    ? "Measure IRR / consistency between human annotators"
                    : t === "model_vs_human"
                    ? "Validate model accuracy against human work"
                    : "Head-to-head multi-model ranking on frozen Ground Truth"}
                </span>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Step 2: Task Builder */}
      {isCheckpointMode ? (
        <form onSubmit={mvm} className="clean-card task-builder-form">
          <div className="card-header">
            <h2>{type === "model_vs_human" ? "2. Evaluate Model (.pth) vs Human Ground Truth" : "2. Configure Benchmark Execution"}</h2>
            <p>{type === "model_vs_human" ? "Upload video clips + human-annotated Ground Truth JSON, then run your .pth model to see exact accuracy, ball center precision, and event mistakes." : "Every candidate model runs deterministically against the same frozen Ground Truth."}</p>
          </div>

          {/* Service Category & Quality Gate in one clean banner */}
          <div className="service-banner">
            <div className="service-col">
              <label className="field-label">Computer Vision Service</label>
              <select
                className="clean-select"
                value={service}
                onChange={e => setService(e.target.value as any)}
              >
                <option value="ball_tracking">🏏 Ball Tracking (Trajectory, Pitch & Impact Frames)</option>
                <option value="stump_detection">🪵 Stump Detection (Reference Frame Wickets)</option>
                <option value="pitch_detection">🟩 Pitch Detection (4-Corner Homography)</option>
              </select>
              <span className="field-hint">
                {service === "ball_tracking"
                  ? "Evaluates Precision, Recall, F1, Pixel Center Error, and Event frame offsets (±2 frames)."
                  : service === "stump_detection"
                  ? "Evaluates clean reference frame stump detection rate, Bounding Box IoU (≥0.70), and base offsets."
                  : "Evaluates 4-corner homography pixel distance error, popping & bowling crease alignments."}
              </span>
            </div>

            <div className="quality-gate-col">
              <label className="field-label">Production Quality Gate</label>
              <div className="quality-input-wrapper">
                <input
                  type="number"
                  min="50"
                  max="100"
                  className="clean-input gate-number"
                  value={threshold}
                  onChange={e => setThreshold(Number(e.target.value))}
                />
                <span className="pct-symbol">%</span>
              </div>
              <span className="field-hint">Winner must achieve ≥{threshold}% score to be marked Production Ready.</span>
            </div>
          </div>

          {/* Task Name & Dataset */}
          <div className="form-grid-2">
            <div>
              <label className="field-label">Benchmark Task Name</label>
              <input
                className="clean-input"
                value={taskName}
                onChange={e => setTaskName(e.target.value)}
                placeholder="e.g. Match 05 — TrackNet v9 vs YOLOv11"
              />
            </div>
            <div>
              <label className="field-label">Benchmark Test Set</label>
              <select
                className="clean-select"
                value={datasetChoice}
                onChange={e => setDatasetChoice(e.target.value)}
              >
                <option value="new">+ Upload New Frozen Test Dataset</option>
                {bds.map(d => (
                  <option key={d.id} value={d.id}>
                    {d.name} · {d.total_items} clips
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* New Dataset Upload Block (Clean, uncompressed) */}
          {datasetChoice === "new" && (
            <div className="dataset-upload-box">
              <div className="form-grid-2" style={{ marginBottom: "16px" }}>
                <div>
                  <label className="field-label">Dataset Title</label>
                  <input
                    className="clean-input"
                    value={benchName}
                    onChange={e => setBenchName(e.target.value)}
                    placeholder="e.g. Match 05 — Delivery Set"
                  />
                </div>
                <div>
                  <label className="field-label">Clips to Evaluate (Uncapped — leave blank for ALL)</label>
                  <input
                    type="number"
                    min="1"
                    className="clean-input"
                    value={limit === "" ? "" : limit}
                    onChange={e => {
                      const val = e.target.value.trim();
                      setLimit(val === "" ? "" : Math.max(1, parseInt(val, 10)));
                    }}
                    placeholder="All clips in ZIP (or enter limit e.g. 50)"
                  />
                </div>
              </div>

              <div className="upload-drop-grid">
                <label className="drop-card">
                  <div className="drop-icon">📹</div>
                  <strong>1. Upload Benchmark Video Clips</strong>
                  <span>Select video clips archive <code>.zip</code></span>
                  <input
                    type="file"
                    accept=".zip"
                    disabled={busy}
                    onChange={e => setZip(e.target.files?.[0] || null)}
                  />
                  {zip && <div className="file-pill">✓ {zip.name} ({(zip.size / 1048576).toFixed(1)} MB)</div>}
                </label>

                <label className="drop-card">
                  <div className="drop-icon">🎯</div>
                  <strong>2. Upload Ground Truth Annotations</strong>
                  <span>Upload human GT <code>.json</code> files or <code>.zip</code></span>
                  <input
                    type="file"
                    accept=".json,.zip"
                    multiple
                    disabled={busy}
                    onChange={e => setGroundTruthFiles(Array.from(e.target.files || []))}
                  />
                  {groundTruthFiles.length > 0 && (
                    <div className="file-pill">
                      ✓ {groundTruthFiles.length} Ground Truth file{groundTruthFiles.length === 1 ? "" : "s"}
                    </div>
                  )}
                </label>
              </div>
            </div>
          )}

          {/* Candidate Models Section */}
          <div className="candidate-section">
            <div className="section-title-row">
              <div>
                <h3>{type === "model_vs_human" ? "Model (.pth) to Evaluate Against Human GT" : "Candidate Models to Compare"}</h3>
                <p>{type === "model_vs_human" ? "Upload or select your .pth checkpoint. It will run inference on the clips and compare against human Ground Truth." : "Add 2 or more models. Each model will be evaluated against the exact same test clips."}</p>
              </div>
              <button
                type="button"
                className="btn-secondary"
                onClick={() => setCr(v => [...v, { key: uid(), existingId: -1, name: "", file: null }])}
              >
                + Add Another Model
              </button>
            </div>

            <div className="model-cards-grid">
              {cr.map((r, i) => (
                <div className="clean-model-card" key={r.key}>
                  <div className="model-card-top">
                    <span className="model-index-badge">Model #{i + 1}</span>
                    <span className="model-filename">{r.file?.name || "Stored Checkpoint"}</span>
                  </div>

                  <label className="field-label" style={{ marginTop: "10px" }}>Select from Directory or Upload</label>
                  <select
                    className="clean-select"
                    value={r.existingId === null ? "new" : r.existingId === -1 ? "unselected" : r.existingId}
                    onChange={e => {
                      const v = e.target.value;
                      if (v === "new") upCr(r.key, { existingId: null, name: "" });
                      else if (v === "unselected") upCr(r.key, { existingId: -1, name: "" });
                      else {
                        const x = models.find(m => m.id === Number(v));
                        upCr(r.key, { existingId: Number(v), name: x?.name || "" });
                      }
                    }}
                  >
                    <option value="unselected" disabled>Choose Model from Library...</option>
                    <option value="new">+ Upload new candidate model</option>
                    {models.map(m => (
                      <option key={m.id} value={m.id}>{m.name}</option>
                    ))}
                  </select>

                  {r.existingId === null && (
                    <div style={{ marginTop: "10px" }}>
                      <label className="field-label">Candidate Name</label>
                      <input
                        className="clean-input"
                        value={r.name}
                        onChange={e => upCr(r.key, { name: e.target.value })}
                        placeholder="e.g. TrackNet_v9"
                      />
                      <label className="field-label" style={{ marginTop: "8px" }}>Model Weights (.pth / .pt)</label>
                      <input
                        type="file"
                        accept=".pth,.pt"
                        disabled={busy}
                        onChange={e => {
                          const f = e.target.files?.[0] || null;
                          upCr(r.key, {
                            file: f,
                            name: r.name.trim() ? r.name : (f ? f.name.replace(/\.(pth|pt)$/i, "") : ""),
                          });
                        }}
                      />
                    </div>
                  )}

                  {r.existingId !== null && r.existingId > 0 && (() => {
                    const selectedModel = models.find(m => m.id === r.existingId);
                    const hasCp = Boolean(selectedModel?.has_checkpoint);
                    return (
                      <div style={{ marginTop: "10px" }}>
                        {hasCp && (
                          <div className="status-ready-pill">
                            ✓ Model weights ready from library
                          </div>
                        )}
                        <label className="field-label" style={{ marginTop: "8px" }}>
                          {hasCp ? "Or upload new .pth / .pt weights (optional)" : "Upload Model Weights (.pth / .pt)"}
                        </label>
                        <input
                          type="file"
                          accept=".pth,.pt"
                          disabled={busy}
                          onChange={e => upCr(r.key, { file: e.target.files?.[0] || null })}
                        />
                      </div>
                    );
                  })()}
                </div>
              ))}
            </div>
          </div>

          {/* Action Row */}
          <div className="submit-action-bar">
            <button className="btn-primary full-width" disabled={busy}>
              {busy ? "Preparing and initializing benchmark…" : "🚀 Run Benchmark & Rank Candidate Models"}
            </button>
          </div>
        </form>
      ) : (
        /* Human vs Human Ground-Truth Accuracy builder */
        <form onSubmit={detection} className="clean-card task-builder-form">
          <div className="card-header">
            <h2>2. Human vs Human Accuracy Check (Against Ground Truth)</h2>
            <p>Upload your Ground Truth JSON(s) and the JSON annotations from 2 or 3+ human annotators on the same clips to see who annotated most accurately (Release, Pitching, Impact frames &amp; Ball Center vs Edge/Outside).</p>
          </div>

          <div className="form-grid-2">
            <div>
              <label className="field-label">Task Name</label>
              <input
                className="clean-input"
                value={taskName}
                onChange={e => setTaskName(e.target.value)}
                placeholder="e.g. Match 05 — 3 Annotators vs GT"
              />
            </div>
            <div>
              <label className="field-label">Dataset</label>
              <select
                className="clean-select"
                value={datasetChoice}
                onChange={e => setDatasetChoice(e.target.value)}
              >
                <option value="new">+ Create new dataset</option>
                {ds.map(d => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </select>
            </div>
          </div>

          {datasetChoice === "new" && (
            <div style={{ marginTop: "12px" }}>
              <label className="field-label">New Dataset Name</label>
              <input
                className="clean-input"
                value={newDataset}
                onChange={e => setNewDataset(e.target.value)}
                placeholder="e.g. Match 05 — Human Audit"
              />
            </div>
          )}

          <div style={{ marginTop: "16px" }}>
            <FileBatchPicker
              title="1. Ground Truth JSON Reference (Required for Accuracy Ranking)"
              onChange={(b: { files: File[] }) => setGtBatchFiles(b.files)}
              disabled={busy}
              hint="Upload the reference Ground Truth JSON file(s) or ZIP containing Release, Pitching, Impact frames and Ball coordinates."
            />
          </div>

          <div className="participant-list" style={{ marginTop: "20px" }}>
            {rows.map((r, i) => (
              <ParticipantCard
                key={r.key}
                row={r}
                index={i}
                options={r.kind === "human" ? humans : models}
                onChange={x => upRow(r.key, x)}
                disabled={busy}
              />
            ))}
          </div>

          <div className="add-buttons" style={{ marginTop: "14px" }}>
            <button type="button" className="btn-secondary" onClick={() => add("human")}>
              + Add Human Annotator (e.g. 3rd Human)
            </button>
          </div>

          <div className="submit-action-bar">
            <button className="btn-primary full-width" disabled={busy}>
              {busy ? "Evaluating annotators…" : "🎯 Compare Humans Against Ground Truth"}
            </button>
          </div>
        </form>
      )}

      {/* Step 3: Tasks History List */}
      <section className="clean-card">
        <div className="card-header">
          <h2>3. Execution History & Reports</h2>
          <p>Every benchmark execution is saved as an independent, reproducible report.</p>
        </div>

        {tasks.length ? (
          <div className="task-history-list">
            {tasks.map(t => (
              <Link className="clean-task-row" key={t.id} to={`/projects/${pid}/tasks/${t.id}`}>
                <div className="task-info">
                  <div className="task-badge">{labels[t.pipeline_type]}</div>
                  <strong>{t.name}</strong>
                  <span>{t.participants.length} candidate{t.participants.length === 1 ? "" : "s"}{t.dataset_id ? ` · Dataset #${t.dataset_id}` : ""}</span>
                </div>
                <div className="task-status-col">
                  <span className={`status-pill ${t.status}`}>{t.status.toUpperCase()}</span>
                  <span className="arrow-icon">→</span>
                </div>
              </Link>
            ))}
          </div>
        ) : (
          <div className="empty-box">No benchmark tasks executed yet. Run your first comparison above!</div>
        )}
      </section>
    </div>
  );
}

function initialRows(t: Pipeline): Row[] {
  if (t === "human_vs_human") return [{ key: uid(), kind: "human", existingId: null, name: "Annotator 1", files: [] }, { key: uid(), kind: "human", existingId: null, name: "Annotator 2", files: [] }];
  return [{ key: uid(), kind: "model", existingId: null, name: "Model 1", files: [] }, { key: uid(), kind: "human", existingId: null, name: "Ground Truth Rater", files: [] }];
}

function initialCR(t: Pipeline = "model_vs_model"): CR[] {
  if (t === "model_vs_human") return [{ key: uid(), existingId: null, name: "", file: null }];
  return [{ key: uid(), existingId: -1, name: "", file: null }, { key: uid(), existingId: -1, name: "", file: null }];
}

function ParticipantCard({ row, index, options, onChange, disabled }: { row: Row; index: number; options: Participant[]; onChange: (p: Partial<Row>) => void; disabled: boolean }) {
  return (
    <div className="clean-model-card">
      <div className="model-card-top">
        <span className="model-index-badge">{row.kind === "human" ? "Human Annotator" : "Model"} #{index + 1}</span>
      </div>
      <div className="form-grid-2" style={{ marginTop: "10px" }}>
        <input
          className="clean-input"
          value={row.name}
          onChange={e => onChange({ name: e.target.value })}
          placeholder={`Name for ${row.kind}`}
          disabled={disabled}
        />
        <select
          className="clean-select"
          value={row.existingId || "new"}
          onChange={e => {
            const v = e.target.value;
            if (v === "new") onChange({ existingId: null, name: "" });
            else {
              const x = options.find(o => o.id === Number(v));
              onChange({ existingId: Number(v), name: x?.name || "" });
            }
          }}
          disabled={disabled}
        >
          <option value="new">+ New {row.kind}</option>
          {options.map(o => (
            <option key={o.id} value={o.id}>{o.name}</option>
          ))}
        </select>
      </div>
      <div style={{ marginTop: "12px" }}>
        <FileBatchPicker title="Annotation Files" onChange={(b: { files: File[] }) => onChange({ files: b.files })} disabled={disabled} />
      </div>
    </div>
  );
}
