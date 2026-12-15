import {useEffect,useState} from "react";
import {Link,useParams} from "react-router-dom";
import {api} from "../lib/api";
import type {Task} from "../types";
import MetricCard from "../components/MetricCard";

function save(name:string,b:Blob){const u=URL.createObjectURL(b),a=document.createElement("a");a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}
const pct=(v:any)=>v==null?"Not available":`${(Number(v)*100).toFixed(1)}%`;
const fmt=(v:any)=>v==null?"Not available":typeof v==="number"?v.toLocaleString():String(v);

export default function Results(){
 const{projectId,taskId}=useParams();const pid=Number(projectId),tid=Number(taskId);const[t,setT]=useState<Task|null>(null),[progress,setProgress]=useState<any>(null),[err,setErr]=useState(""),[exporting,setExporting]=useState("");
 useEffect(()=>{let stop=false;const load=()=>api.task(pid,tid).then(async x=>{if(stop)return;setT(x);if((x.pipeline_type==="model_vs_model"||x.pipeline_type==="model_vs_human")&&x.status!=="completed"&&x.status!=="failed"){try{setProgress(await api.taskProgress(pid,tid))}catch(e){if(!stop)setErr(e instanceof Error?e.message:"Could not read benchmark progress")}}}).catch(e=>{if(!stop)setErr(e instanceof Error?e.message:"Could not load task")});load();const timer=setInterval(load,1000);return()=>{stop=true;clearInterval(timer)}},[pid,tid]);
 async function report(type:"csv"|"xlsx"|"pdf"){if(!t||t.status!=="completed")return;setExporting(type);try{await api.taskReport(pid,tid,type);const b=await api.downloadTaskReport(pid,tid,type);save(`task-${tid}.${type}`,b)}catch(e){setErr(e instanceof Error?e.message:"Report failed")}finally{setExporting("")}}
 const s:any=t?.summary_json||{};
 const isCheckpointBenchmark=s.report_kind==="model_vs_model_benchmark"||s.report_kind==="model_vs_human_benchmark";
 const isHvhGt=s.report_kind==="human_vs_human_ground_truth";
 const isRunningModel=(t?.pipeline_type==="model_vs_model"||t?.pipeline_type==="model_vs_human")&&t?.status!=="completed";
 return <div className="page"><header><div><Link to={`/projects/${pid}`}>← Project</Link><small>{t?.pipeline_type?.replaceAll("_"," ").toUpperCase()} · TASK #{tid}</small><h1>{t?.name||`Task ${tid}`}</h1><p>{t?.pipeline_type==="model_vs_human"?"Model .pth inference evaluated against human-annotated Ground Truth.":t?.pipeline_type==="model_vs_model"?"Inference-based Model-vs-Model benchmark against the same Ground Truth.":"Human annotator accuracy evaluation against Ground Truth across Release, Pitching, Impact and Ball Center."}</p></div><span className={`status ${t?.status||"pending"}`}>{t?.status||"loading"}</span></header>
 {err&&<div className="error">{err}</div>}
 {t?.status==="failed"&&<div style={{display:"flex",alignItems:"center",justifyContent:"space-between",background:"rgba(239, 68, 68, 0.15)",border:"1px solid rgba(239, 68, 68, 0.4)",borderRadius:10,padding:"14px 18px",marginBottom:20}}><div><b style={{color:"#fca5a5"}}>Benchmark Stopped / Failed</b><p style={{margin:"4px 0 0",color:"#fecaca",fontSize:"0.88rem"}}>{t.error_message||"Runner encountered an issue."} You can resume directly; all existing clip predictions are preserved.</p></div><button className="primary" onClick={async()=>{setErr("");try{await api.runTask(pid,tid);const up=await api.task(pid,tid);setT(up)}catch(e){setErr(e instanceof Error?e.message:"Retry failed")}}} style={{whiteSpace:"nowrap",marginLeft:16}}>🔄 Retry / Resume Benchmark</button></div>}
 {isRunningModel?(progress?.models?.length?<ModelBenchmarkProgress progress={progress} task={t}/>:<div className="panel"><div className="empty">Running benchmark evaluation…</div></div>):isCheckpointBenchmark?<ModelCheckpointResults summary={s} report={report} exporting={exporting}/>:isHvhGt?<HumanVsGroundTruthResults summary={s} report={report} exporting={exporting}/>:<StandardResults task={t} report={report} exporting={exporting}/>}</div>
}

function ModelBenchmarkProgress({progress,task}:{progress:any;task:Task|null}){
 const p=progress||{};const models=p.models||[];const pct=(n:number,d:number)=>d?Math.min(100,Math.round(n/d*100)):0;
 const phaseLabel=(phase:string)=>({preparing:"Preparing benchmark",inference:"Running inference",evaluating:"Evaluating predictions",selection:"Selecting winner",reporting:"Generating reports",completed:"Benchmark completed",model_complete:"Model evaluation complete"} as any)[phase]||phase||"Waiting";
 return <><section className="panel live-benchmark"><div className="section-head"><div><h2>1. Live Benchmark Progress</h2><p>Watch the runner in real time. Each completed clip creates a JSON prediction before evaluation starts.</p></div><span className={`status ${task?.status||"queued"}`}>{String(task?.status||"queued").toUpperCase()}</span></div><div className="live-summary"><MetricCard label="Clips" value={`${p.evaluated_clips??0}`}/><MetricCard label="Models" value={`${models.length||p.total_models||0}`}/><MetricCard label="Completed models" value={`${p.completed_models??0}`}/><MetricCard label="Ground Truth" value={p.ground_truth?.status||"waiting"}/></div><div className="phase-banner"><b>{phaseLabel(p.phase)}</b><span>{p.latest||"Benchmark is starting…"}</span></div></section>
 <section className="panel"><h2>2. Model Processing</h2><div className="live-models">{models.map((m:any)=><div className="live-model" key={m.name}><div className="section-head"><div><h3>{m.name}</h3><p>{m.status==="running"?"Running inference and generating JSON…":m.status==="evaluating"?`Comparing predictions with Ground Truth (${m.evaluation_clip||0}/${m.evaluation_total||p.evaluated_clips||0})…`:m.status==="selection"?"Selecting benchmark winner…":m.status==="reporting"?"Generating PDF, Excel and CSV reports…":m.status==="completed"?"Complete — ready for results":"Waiting"}</p></div><b>{m.generated_json}/{m.total||p.evaluated_clips||0} JSON</b></div><div className="progress-track"><div className="progress-fill" style={{width:`${pct(m.processed||m.generated_json||0,m.total||p.evaluated_clips||0)}%`}}/></div><div className="live-meta"><span>{m.processed||m.generated_json||0} / {m.total||p.evaluated_clips||0} clips processed</span><span>{m.status==="evaluating"?`Evaluation: ${m.evaluation_clip||0}/${m.evaluation_total||p.evaluated_clips||0}`:m.last_json?`Latest: ${m.last_json}`:m.latest||"Waiting for runner…"}</span></div>{m.generated_files?.length>0&&<div className="json-stream"><div className="json-title">Generated JSON files</div>{m.generated_files.map((f:string)=><span key={f}>✓ {f}</span>)}</div>}</div>)}{!models.length&&<div className="empty">Preparing benchmark runner…</div>}</div></section>
 <section className="panel"><h2>3. Benchmark Activity</h2><p className="live-note">The page refreshes automatically every second through inference, evaluation, ranking, report generation and final deployment selection.</p><div className="runner-status">{models.map((m:any)=><div key={m.name}><b>{m.name}</b><span>{m.latest||"Waiting for output…"}</span></div>)}</div></section>
 </>
}

function ModelCheckpointResults({summary,report,exporting}:{summary:any;report:(x:"csv"|"xlsx"|"pdf")=>void;exporting:string}){const ms=summary.models||[],best=summary.best_model||{},b=summary.benchmark||{},dep=summary.deployment||{};const pct=(v:any)=>v==null?"N/A":`${(Number(v)*100).toFixed(1)}%`;const n=(v:any)=>v==null?"N/A":typeof v==="number"?v.toLocaleString():String(v);return <><section className="panel"><div className="section-head"><div><h2>1. Benchmark Summary</h2><p>All models were run on the same frozen clips and evaluated against the same Human Ground Truth.</p></div><span className="badge">{b.evaluated_clips??0} CLIPS</span></div><div className="metrics"><MetricCard label="Best model" value={best.model||"N/A"}/><MetricCard label="Overall score" value={pct(best.overall_score)}/><MetricCard label="Models compared" value={String(ms.length)}/><MetricCard label="Ball centered (≤5px)" value={pct(best.ball_detection?.center_rate)}/><MetricCard label="Ground Truth" value={summary.ground_truth?.status||"N/A"}/></div></section><section className="panel"><h2>2. Model Ranking &amp; Ball Center Accuracy</h2><div className="wide-table"><div className="tr th"><b>Rank</b><b>Model</b><b>Overall</b><b>Precision</b><b>Recall</b><b>F1</b><b>Center (≤5px)</b><b>Edge (5–15px)</b><b>Outside</b></div>{ms.map((m:any)=><div className="tr"key={m.model}><span>{m.rank<=3?["🥇","🥈","🥉"][m.rank-1]:m.rank}</span><span><b>{m.model}</b></span><span>{pct(m.overall_score)}</span><span>{pct(m.ball_detection?.precision)}</span><span>{pct(m.ball_detection?.recall)}</span><span>{pct(m.ball_detection?.f1)}</span><span>{pct(m.ball_detection?.center_rate)}</span><span>{pct(m.ball_detection?.edge_rate)}</span><span>{pct(m.ball_detection?.outside_rate)}</span></div>)}</div></section><section className="panel"><h2>3. Event & Temporal Performance</h2><div className="wide-table"><div className="tr th"><b>Model</b><b>Event</b><b>Exact</b><b>≤1</b><b>≤2</b><b>≤5</b><b>Mean Δ</b><b>Missing</b></div>{ms.flatMap((m:any)=>["release","pitching","impact"].map(e=>{const x=m.events?.[e]||{};return <div className="tr"key={`${m.model}-${e}`}><span>{m.model}</span><span>{e}</span><span>{pct(x.exact_frame_agreement)}</span><span>{pct(x.within_1_frame)}</span><span>{pct(x.within_2_frames)}</span><span>{pct(x.within_5_frames)}</span><span>{n(x.mean_frame_difference)}</span><span>{n(x.missing_events)}</span></div>}))}</div></section><section className="panel"><h2>4. Detailed Frame Disagreements</h2><div className="wide-table"><div className="tr th"><b>Model</b><b>Source</b><b>Event</b><b>GT</b><b>Prediction</b><b>Δ</b><b>Status</b></div>{ms.flatMap((m:any)=>(m.disagreements||[]).filter((d:any)=>d.status!=="exact").map((d:any)=><div className="tr"key={`${m.model}-${d.source_id}-${d.event}`}><span>{m.model}</span><span>{d.source_id}</span><span>{d.event}</span><span>{n(d.ground_truth)}</span><span>{n(d.model_frame)}</span><span>{n(d.signed_delta??d.delta_frames)}</span><span>{d.status}</span></div>))}</div></section><section className="panel"><h2>5. Ball Edge / Outside Mistakes</h2><div className="wide-table"><div className="tr th"><b>Model</b><b>Clip</b><b>Frame</b><b>GT (x,y)</b><b>Pred (x,y)</b><b>Error (px)</b><b>Placement</b></div>{ms.flatMap((m:any)=>(m.ball_mistakes||[]).slice(0,40).map((bm:any,idx:number)=><div className="tr"key={`${m.model}-${bm.source_id}-${bm.frame}-${idx}`}><span>{m.model}</span><span>{bm.source_id}</span><span>{bm.frame}</span><span>({bm.gt_x}, {bm.gt_y})</span><span>({bm.pred_x}, {bm.pred_y})</span><span>{bm.error_px}</span><span>{bm.placement}</span></div>))}</div></section><section className="panel"><h2>6. Model Configuration</h2><div className="wide-table"><div className="tr th"><b>Parameter</b>{ms.map((m:any)=><b key={m.model}>{m.model}</b>)}</div>{["total_parameters","trainable_parameters","non_trainable_parameters","tensor_count","checkpoint_size_mb","epoch","framework","architecture"].map(k=><div className="tr"key={k}><span>{k.replaceAll("_"," ")}</span>{ms.map((m:any)=><span key={m.model}>{n(m.checkpoint_metadata?.[k])}</span>)}</div>)}</div></section><section className="panel"><h2>7. Ground Truth & Selection</h2><p>Every model was evaluated against the same validated Ground Truth. The winner is selected by benchmark score; checkpoint size and parameter count do not determine rank.</p><div className="metric-table"><div><span>Ground Truth status</span><b>{summary.ground_truth?.status||"N/A"}</b></div><div><span>Ground Truth coverage</span><b>{pct(summary.ground_truth?.coverage)}</b></div></div></section><section className="panel"><h2>8. Selection & Deployment (Quality Gate)</h2><div className="metric-table"><div><span>Selected best model</span><b>{best.model||"N/A"}</b></div><div><span>Overall Accuracy Score</span><b style={{color:Number(best.overall_score)>=0.80?"#4ade80":"#f87171"}}>{pct(best.overall_score)}</b></div><div><span>Production Gate Status</span><span className="badge" style={{background:Number(best.overall_score)>=0.80?"#166534":"#991b1b",color:"white",fontWeight:"bold",padding:"4px 10px",borderRadius:"6px"}}>{Number(best.overall_score)>=0.80?"✓ READY FOR PRODUCTION":"✗ BELOW THRESHOLD (<80%)"}</span></div><div><span>Model Registry</span><b>{dep.registry_status||"N/A"}</b></div><div><span>Prediction API Route</span><code>/api/v1/projects/:id/prediction/best-model</code></div></div></section><section className="panel"><h2>9. Download Report</h2><p>{summary.reports?.status==="ready"?"PDF, Excel and CSV reports were generated automatically when the benchmark completed.":"Reports can be generated from the completed benchmark."}</p><div className="export-grid">{(["pdf","xlsx","csv"] as const).map(x=><button className="secondary"key={x}disabled={!!exporting}onClick={()=>report(x)}>{exporting===x?"Generating…":x.toUpperCase()}</button>)}</div></section></>}

function HumanVsGroundTruthResults({summary,report,exporting}:{summary:any;report:(x:"csv"|"xlsx"|"pdf")=>void;exporting:string}){
 const anns=summary.annotators||[],best=summary.best_annotator||{},b=summary.benchmark||{},cs=summary.consensus_summary||{},cons=summary.event_consensus||[];
 const pct=(v:any)=>v==null?"N/A":`${(Number(v)*100).toFixed(1)}%`;
 const n=(v:any)=>v==null?"N/A":typeof v==="number"?v.toLocaleString():String(v);
 return <>
  <section className="panel">
   <div className="section-head"><div><h2>1. Human Accuracy Summary (Against Ground Truth)</h2><p>Identifies which human annotator matched Ground Truth most accurately across events and ball center placement.</p></div><span className="badge">{b.evaluated_clips??0} CLIPS</span></div>
   <div className="metrics">
    <MetricCard label="Most accurate human" value={best.annotator||"N/A"}/>
    <MetricCard label="Top accuracy score" value={pct(best.overall_score)}/>
    <MetricCard label="Annotators evaluated" value={String(anns.length)}/>
    <MetricCard label="Best ball centered" value={pct(best.ball_detection?.center_rate)}/>
    <MetricCard label="Majority matched GT" value={pct(cs.majority_accuracy)}/>
   </div>
  </section>
  <section className="panel">
   <h2>2. Annotator Ranking &amp; Ball Center Placement</h2>
   <p>Compares every annotated ball position against Ground Truth: <b>Centered</b> (&le;5 px), <b>On Edge</b> (5–15 px), and <b>Outside</b> (&gt;15 px or false positive).</p>
   <div className="wide-table">
    <div className="tr th"><b>Rank</b><b>Annotator</b><b>Score</b><b>Precision</b><b>Recall</b><b>F1</b><b>Err (px)</b><b>Centered</b><b>On Edge</b><b>Outside</b><b>Missed</b></div>
    {anns.map((a:any)=><div className="tr" key={a.annotator}>
     <span>{a.rank<=3?["🥇","🥈","🥉"][a.rank-1]:a.rank}</span>
     <span><b>{a.annotator}</b></span>
     <span>{pct(a.overall_score)}</span>
     <span>{pct(a.ball_detection?.precision)}</span>
     <span>{pct(a.ball_detection?.recall)}</span>
     <span>{pct(a.ball_detection?.f1)}</span>
     <span>{n(a.ball_detection?.mean_center_error_px)}</span>
     <span>{pct(a.ball_detection?.center_rate)}</span>
     <span>{pct(a.ball_detection?.edge_rate)}</span>
     <span>{pct(a.ball_detection?.outside_rate)}</span>
     <span>{n(a.ball_placement?.missed_count)}</span>
    </div>)}
   </div>
  </section>
  <section className="panel">
   <h2>3. Event Timing Accuracy (Release, Pitching, Impact)</h2>
   <div className="wide-table">
    <div className="tr th"><b>Annotator</b><b>Event</b><b>Exact</b><b>&le;1f</b><b>&le;2f</b><b>Mean &Delta;</b><b>Missing</b></div>
    {anns.flatMap((a:any)=>["release","pitching","impact"].map(e=>{const x=a.events?.[e]||{};return <div className="tr" key={`${a.annotator}-${e}`}><span>{a.annotator}</span><span>{e}</span><span>{pct(x.exact_frame_agreement)}</span><span>{pct(x.within_1_frame)}</span><span>{pct(x.within_2_frames)}</span><span>{n(x.mean_frame_difference)}</span><span>{n(x.missing_events)}</span></div>}))}
   </div>
  </section>
  <section className="panel">
   <h2>4. Event Mistakes &amp; Majority Comparison (Clip by Clip)</h2>
   <p>Shows Ground Truth frame, majority vote across annotators, who annotated accurately, and exactly where anyone made a mistake.</p>
   <div className="wide-table">
    <div className="tr th"><b>Clip</b><b>Event</b><b>GT Frame</b><b>Majority</b><b>Accurate</b><b>Mistakes</b></div>
    {cons.map((c:any)=><div className="tr" key={`${c.source_id}-${c.event}`}>
     <span>{c.source_id}</span>
     <span>{c.event}</span>
     <span>{n(c.ground_truth)}</span>
     <span>{c.majority_frame??"N/A"} ({c.majority_count}/{c.rater_count})</span>
     <span>{c.accurate_annotators?.length?c.accurate_annotators.join(", "):"None"}</span>
     <span>{c.mistake_annotators?.length?c.mistake_annotators.map((m:any)=>m.delta_frames!=null?`${m.annotator}: f${m.frame} (${m.delta_frames>0?`+${m.delta_frames}`:m.delta_frames}f)`:`${m.annotator}: missed`).join("; "):"None"}</span>
    </div>)}
   </div>
  </section>
  <section className="panel">
   <h2>5. Ball Edge &amp; Outside Ball Mistakes</h2>
   <div className="wide-table">
    <div className="tr th"><b>Annotator</b><b>Clip</b><b>Frame</b><b>GT (x,y)</b><b>Annotator (x,y)</b><b>Error (px)</b><b>Placement</b></div>
    {anns.flatMap((a:any)=>(a.ball_mistakes||[]).slice(0,50).map((bm:any,idx:number)=><div className="tr" key={`${a.annotator}-${bm.source_id}-${bm.frame}-${idx}`}><span>{a.annotator}</span><span>{bm.source_id}</span><span>{bm.frame}</span><span>({bm.gt_x}, {bm.gt_y})</span><span>({bm.pred_x}, {bm.pred_y})</span><span>{bm.error_px}</span><span>{bm.placement}</span></div>))}
   </div>
  </section>
  <section className="panel">
   <h2>6. Download Report</h2>
   <div className="export-grid">{(["pdf","xlsx","csv"] as const).map(x=><button className="secondary" key={x} disabled={!!exporting} onClick={()=>report(x)}>{exporting===x?"Generating…":x.toUpperCase()}</button>)}</div>
  </section>
 </>;
}

function StandardResults({task,report,exporting}:{task:Task|null;report:(x:"csv"|"xlsx"|"pdf")=>void;exporting:string}){
 const vals=flatten(task?.summary_json||{});return <>
 <section className="panel"><h2>Participants</h2><div className="chips">{task?.participants.map((p,i)=><span className="chip" key={i}>{p.display_name}</span>)}</div></section>
 <div className="metrics">{vals.filter(x=>/cohen_kappa|fleiss_kappa|krippendorff_alpha|mean_f1|mean_iou/i.test(x.key)).slice(0,4).map(x=><MetricCard key={x.key} label={x.key.replaceAll("_"," ")} value={typeof x.value==="number"?x.value.toFixed(4):String(x.value)}/>)}</div>
 <div className="report-grid"><section className="panel"><h2>Standard metrics</h2><p><b>IAA/IRR:</b> Cohen's κ for 2 raters, Fleiss' κ for 3+ raters, and Krippendorff's α are reported where applicable.</p><div className="metric-table">{vals.filter(x=>!x.key.includes("warning")).map(x=><div key={x.key}><span>{x.key.replaceAll("_"," ")}</span><b>{typeof x.value==="number"?x.value.toFixed(4):String(x.value)}</b></div>)}</div></section><section className="panel"><h2>Download this task report</h2><p>Each task has its own CSV, Excel and PDF report.</p><div className="export-grid">{(["pdf","xlsx","csv"] as const).map(x=><button className="secondary" key={x} disabled={!!exporting||task?.status!=="completed"} onClick={()=>report(x)}>{exporting===x?"Generating…":x.toUpperCase()}</button>)}</div></section></div>
 </>;
}
function flatten(obj:any,prefix=""){const out:any[]=[];if(!obj||typeof obj!=="object")return out;for(const[k,v]of Object.entries(obj)){const key=prefix?`${prefix}.${k}`:k;if(typeof v==="number"||typeof v==="string"||typeof v==="boolean")out.push({key,value:v});else if(v&&typeof v==="object"&&!Array.isArray(v))out.push(...flatten(v,key))}return out}
