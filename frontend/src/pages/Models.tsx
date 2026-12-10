import {useEffect,useState} from "react";
import {Link,useParams,useNavigate} from "react-router-dom";
import {api} from "../lib/api";
import type {Participant} from "../types";

export default function Models(){
  const {id} = useParams();
  const nav = useNavigate();
  const [pid, setPid] = useState<number | null>(id ? Number(id) : null);
  const [models,setModels] = useState<Participant[]>([]);
  const [busy,setBusy] = useState(false);
  const [msg,setMsg] = useState("");
  const [newModel, setNewModel] = useState("");
  const [file, setFile] = useState<File|null>(null);
  const [fileKey, setFileKey] = useState(Date.now());
  const [selected, setSelected] = useState<Set<number>>(new Set());

  useEffect(()=>{
    if (!pid) {
      api.projects().then(projects => {
        if (projects.length > 0) {
          setPid(projects[0].id);
        } else {
          setMsg("No projects found. Create a project first.");
        }
      }).catch(e => setMsg(e.message));
    } else {
      api.models(pid!).then(setModels).catch(e=>setMsg(e.message));
    }
  },[pid]);


  const toggle = (mid:number) => {
    const s = new Set(selected);
    if(s.has(mid)) s.delete(mid);
    else s.add(mid);
    setSelected(s);
  };

  
  const del = async (mid: number, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!confirm("Are you sure you want to delete this model and its checkpoint?")) return;
    try {
      await api.deleteModel(pid!, mid);
      setModels(v => v.filter(x => x.id !== mid));
      setSelected(s => { const next = new Set(s); next.delete(mid); return next; });
    } catch(err) {
      setMsg(err instanceof Error ? err.message : "Error deleting model");
    }
  };

  const upload = async (e:React.FormEvent) => {
    e.preventDefault();
    setBusy(true); setMsg("");
    try {
      if(!newModel.trim()) throw Error("Model name required");
      if(!file) throw Error("Please select a .pth checkpoint");
      if(!pid) throw Error("No project context found");
      const m = await api.createModel(pid, newModel.trim());
      await api.uploadCheckpoints(pid!, [file], [m.id]);
      const updated = await api.models(pid!);
      setModels(updated);
      setNewModel(""); setFile(null); setFileKey(Date.now());
    } catch(err) {
      setMsg(err instanceof Error ? err.message : "Error uploading model");
    } finally {
      setBusy(false);
    }
  };

  const compare = () => {
    if(selected.size < 2) return setMsg("Select at least 2 models to compare");
    nav(`/projects/${pid}?models=${Array.from(selected).join(",")}`);
  };

  return <div className="page">
        <header>
      <div>
        {id ? <Link to={`/projects/${pid}`}>← Project tasks</Link> : <span>Home &gt; Model Directory</span>}
        <small>MODEL DIRECTORY</small>
        <h1>Registered Models</h1>
        <p>Manage model checkpoints and view their latest benchmark results.</p>
      </div>
    </header>
    {msg && <div className="error">{msg}</div>}
    
    <form onSubmit={upload} className="panel">
      <h2>Add New Model</h2>
      <div className="two">
        <label>Name<input value={newModel} onChange={e=>setNewModel(e.target.value)} placeholder="e.g. YOLOv11 v2" /></label>
        <label>Checkpoint <b>.pth / .pt</b>
          <input key={fileKey} type="file" accept=".pth,.pt" onChange={e=>setFile(e.target.files?.[0]||null)} />
        </label>
      </div>
      <button className="button" disabled={busy || !newModel || !file}>{busy?"Uploading...":"Upload to Directory"}</button>
    </form>

    <section className="panel">
      <div className="section-head">
        <div>
          <h2>Model Registry</h2>
          <p>Models uploaded here can be used in benchmark tasks without re-uploading.</p>
        </div>
        {selected.size > 0 && <button className="button" onClick={compare}>Compare {selected.size} Models</button>}
      </div>
      <div className="wide-table">
        <div className="tr th">
          <b>Select</b>
          <b>Name</b>
          <b>Latest Rank</b>
          <b>Inference Time</b>
          <b>Size</b>
          <b>Last Benchmark</b>
          <b style={{width:"50px"}}></b>
        </div>
        {models.map(m=>(
          <div className="tr" key={m.id} onClick={()=>toggle(m.id)} style={{cursor:"pointer", background: selected.has(m.id) ? "var(--bg-card)" : ""}}>
            <span><input type="checkbox" checked={selected.has(m.id)} readOnly /></span>
            <span><b>{m.name}</b></span>
            <span>{m.latest_rank ? (m.latest_rank <= 3 ? ["🥇","🥈","🥉"][m.latest_rank-1] : m.latest_rank) : "Unranked"}</span>
            <span>{m.latest_inference_time ? `${m.latest_inference_time.toFixed(2)}s` : "N/A"}</span>
            <span>{m.checkpoint_size_mb ? `${m.checkpoint_size_mb.toFixed(1)} MB` : "N/A"}</span>
            <span>{m.latest_benchmark_date ? new Date(m.latest_benchmark_date).toLocaleString() : "Never"}</span>
            <span style={{textAlign:"right"}}><button type="button" className="secondary small" onClick={(e)=>del(m.id, e)}>Delete</button></span>
          </div>
        ))}
        {!models.length && <div className="empty">No models in directory yet.</div>}
      </div>
    </section>
  </div>;
}
