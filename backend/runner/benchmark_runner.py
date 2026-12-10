from __future__ import annotations
import argparse,json,os,re,time
from pathlib import Path
os.environ["PYTORCH_MPS_HIGH_WATERMARK_RATIO"] = "0.75"
import cv2,numpy as np,torch
from runner.modified_tracknetv5.models_factory.builder import build_model
MODEL_CONFIG=dict(type="UnifiedTrackNet",backbone=dict(type="TrackNetV2Backbone",in_channels=13),neck=dict(type="TrackNetV2Neck"),rstr_head=dict(type="R_STRHead",in_channels=64,out_channels=3),pi_head=dict(type="PIHead",temporal_dim=256,in_channels=528,out_channels=1,max_frames=150))
MAX_FRAMES=150; W,H=512,288
def sid(stem):
 return stem
def state_dict(o):
 if isinstance(o,dict):
  for k in ("state_dict","model_state_dict"):
   if isinstance(o.get(k),dict): return o[k]
  if o and all(isinstance(k,str) and torch.is_tensor(v) for k,v in o.items()): return o
 raise ValueError("Checkpoint does not contain a tensor state_dict/model_state_dict")
def load_model(path,device):
 max_4gb = 4 * 1024 * 1024 * 1024
 dev_type = getattr(device, "type", str(device))
 if dev_type == "cuda" and torch.cuda.is_available():
  try:
   total_vram = torch.cuda.get_device_properties(device).total_memory
   vram_budget = max(max_4gb, int(total_vram * 0.5))
   torch.cuda.set_per_process_memory_fraction(min(0.75, vram_budget / total_vram), device)
  except Exception: pass
 elif dev_type == "xpu" and hasattr(torch, "xpu") and torch.xpu.is_available():
  try:
   total_vram = torch.xpu.get_device_properties(device).total_memory
   if hasattr(torch.xpu, "set_per_process_memory_fraction"):
    torch.xpu.set_per_process_memory_fraction(min(1.0, max_4gb / total_vram), device)
  except Exception: pass
 raw=torch.load(path,map_location="cpu",weights_only=True); sd={str(k).replace("module.","",1):v for k,v in state_dict(raw).items()}
 if not any(k.startswith("pi_head.") for k in sd): raise ValueError("Unsupported .pth for this runner. Expected UnifiedTrackNet with pi_head weights.")
 model=build_model(MODEL_CONFIG); missing,unexpected=model.load_state_dict(sd,strict=False); missing=[x for x in missing if not x.endswith("num_batches_tracked")]
 if missing or unexpected: raise ValueError(f"Checkpoint architecture mismatch. Missing={missing[:5]}, unexpected={unexpected[:5]}")
 model.eval()
 for p in model.parameters(): p.requires_grad = False
 return model.to(device)
def heatmap_to_coords(h,threshold=127):
 h=np.nan_to_num(h, nan=0.0, posinf=1.0, neginf=0.0)
 h=(np.clip(h,0,1)*255).astype(np.uint8); _,b=cv2.threshold(h,threshold,255,cv2.THRESH_BINARY); contours,_=cv2.findContours(b,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
 if not contours:return None
 c=max(contours,key=cv2.contourArea); M=cv2.moments(c)
 if M["m00"]<=0:return None
 cx,cy=int(M["m10"]/M["m00"]),int(M["m01"]/M["m00"]); mask=np.zeros(h.shape,dtype=np.uint8); cv2.drawContours(mask,[c],-1,255,-1); _,mx,_,_=cv2.minMaxLoc(h,mask=mask); return cx,cy,round(mx/255,4)
def prepare(path):
 cap=cv2.VideoCapture(str(path))
 if not cap.isOpened():raise ValueError(f"Cannot open video: {path.name}")
 total=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); width=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); height=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)); fps=float(cap.get(cv2.CAP_PROP_FPS) or 0); frames=[]
 while len(frames)<MAX_FRAMES:
  ok,fr=cap.read()
  if not ok:break
  fr=cv2.resize(fr,(W,H)); frames.append(cv2.cvtColor(fr,cv2.COLOR_BGR2RGB))
 cap.release(); real=len(frames)
 if not real:raise ValueError(f"No frames read from {path.name}")
 if real<MAX_FRAMES:frames.extend([np.zeros((H,W,3),dtype=np.uint8)]*(MAX_FRAMES-real))
 t=torch.from_numpy(np.stack(frames)).permute(0,3,1,2).float()/255; del frames; x=torch.zeros((MAX_FRAMES,9,H,W))
 for i in range(MAX_FRAMES):x[i]=torch.cat([t[max(0,i-1)],t[i],t[min(MAX_FRAMES-1,i+1)]])
 del t; mask=torch.zeros((1,MAX_FRAMES),dtype=torch.bool); mask[:,:real]=True; return x,mask,real,total,width,height,fps
def infer_one(model,path,device):
 x,mask,real,total,w,h,fps=prepare(path); start=time.perf_counter()
 dev_type = getattr(device, "type", str(device))
 cs = 1 if dev_type == "cpu" else (10 if dev_type == "cuda" else 5)
 with torch.no_grad(): track,pitch,impact,pe,ie=model(x,chunk_size=cs,padding_mask=mask)
 elapsed=time.perf_counter()-start
 tr=track.detach().cpu(); pitch_cpu=pitch.detach().cpu(); impact_cpu=impact.detach().cpu()
 pp=torch.softmax(pitch_cpu.squeeze(-1),dim=1)[0][:real]; ip=torch.softmax(impact_cpu.squeeze(-1),dim=1)[0][:real]
 pe=float(torch.sigmoid(pe.detach().cpu()).item()); ie=float(torch.sigmoid(ie.detach().cpu()).item())
 pf=int(torch.argmax(pp).item()) if pe>0 else None; inf=int(torch.argmax(ip).item()) if ie>0 else None
 det=[]
 for t in range(1,real):
  for off in range(min(3,tr[t].shape[0])):
   fi=t+off-1
   if fi<0 or fi>=real:continue
   c=heatmap_to_coords(tr[t][off].numpy())
   if not c:continue
   cx,cy,conf=c; cx=int(cx*w/W); cy=int(cy*h/H)
   if cx==0 and cy==0:continue
   det.append({"frame":fi,"cx":cx,"cy":cy,"conf":conf,"method":"UnifiedTrackNet"})
 best={}
 for d in det:
  if d["frame"] not in best or d["conf"]>best[d["frame"]]["conf"]:best[d["frame"]]=d
 del x,mask,track,pitch,impact
 return {"source_id":sid(path.stem),"input_file":path.name,"total_frames":total,"processed_frames":real,"fps":fps,"video_width":w,"video_height":h,"release_frame":None,"pitching_frame":pf,"impact_frame":inf,"pitch_exist_prob":pe,"impact_exist_prob":ie,"ball_detections":[best[k] for k in sorted(best)],"inference_time_seconds":round(elapsed,4)}
def _resolve_device(device_name="auto"):
 if device_name == "cpu":
  return torch.device("cpu")
 if torch.cuda.is_available():
  return torch.device("cuda")
 if hasattr(torch, "xpu") and torch.xpu.is_available():
  return torch.device("xpu")
 if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
  return torch.device("mps")
 try:
  import torch_directml
  if not hasattr(torch_directml, "is_available") or torch_directml.is_available():
   return torch_directml.device()
 except Exception:
  pass
 return torch.device("cpu")

def _clear_gpu_cache(device):
 dev_type = getattr(device, "type", str(device))
 if dev_type == "mps":
  torch.mps.empty_cache()
 elif dev_type == "cuda":
  torch.cuda.empty_cache()
 elif dev_type == "xpu" and hasattr(torch, "xpu"):
  torch.xpu.empty_cache()

def run(model_path,video_dir,output_dir,device_name="auto"):
 videos=sorted([p for p in Path(video_dir).rglob("*") if p.suffix.lower() in {".mp4",".mov",".avi",".mkv"}]); out=Path(output_dir); out.mkdir(parents=True,exist_ok=True)
 if not videos:raise ValueError("No benchmark videos found")
 device = _resolve_device(device_name)
 dev_type = getattr(device, "type", str(device))
 if dev_type == "cuda" and torch.cuda.is_available():
  props = torch.cuda.get_device_properties(device)
  print(f"[Runner] Using GPU: {props.name} ({props.total_memory // (1024**2)} MB VRAM)", flush=True)
 elif dev_type != "cpu":
  print(f"[Runner] Using GPU device: {device}", flush=True)
 else:
  print("[Runner] No GPU detected, falling back to CPU", flush=True)
 try:
  model=load_model(Path(model_path),device)
 except Exception as e:
  if dev_type == "cpu":
   raise
  print(f"[Runner] GPU load failed ({e}), falling back to CPU...", flush=True)
  device = torch.device("cpu")
  dev_type = "cpu"
  model = load_model(Path(model_path), device)
 for i,v in enumerate(videos,1):
  source = sid(v.stem)
  target = out / f"{source}.json"
  if target.exists() and target.stat().st_size > 0:
   print(f"[{i}/{len(videos)}] {v.name} -> {target.name} (existing)", flush=True)
   continue
  try:
   r=infer_one(model,v,device)
  except RuntimeError as e:
   if dev_type in ("mps", "cuda", "xpu", "privateuseone"):
    print(f"[{i}/{len(videos)}] GPU error on {v.name} ({e}), falling back to CPU...", flush=True)
    _clear_gpu_cache(device)
    cpu_device = torch.device("cpu")
    model = model.to(cpu_device)
    r = infer_one(model, v, cpu_device)
    if "out of memory" in str(e).lower():
     try:
      model = model.to(device)
     except Exception:
      device, dev_type = cpu_device, "cpu"
    else:
     device, dev_type = cpu_device, "cpu"
   else:
    raise
  target.write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding="utf-8")
  _clear_gpu_cache(device)
  print(f"[{i}/{len(videos)}] {v.name} -> {target.name}", flush=True)
if __name__=="__main__":
 ap=argparse.ArgumentParser();ap.add_argument("--model",required=True);ap.add_argument("--video-dir",required=True);ap.add_argument("--output-dir",required=True);ap.add_argument("--device",default="auto");a=ap.parse_args();run(a.model,a.video_dir,a.output_dir,a.device)
