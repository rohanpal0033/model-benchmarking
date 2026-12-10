import re

text = open("frontend/src/pages/ProjectDetail.tsx").read()

# 1. Add useSearchParams
text = text.replace('import{Link,useNavigate,useParams}from"react-router-dom"', 'import{Link,useNavigate,useParams,useSearchParams}from"react-router-dom"')
text = text.replace('const{id}=useParams();', 'const{id}=useParams();const[searchParams]=useSearchParams();')

# 2. Update useEffect to read preselect
new_use_effect = """useEffect(()=>{Promise.all([api.project(pid),api.datasets(pid),api.annotators(pid),api.models(pid),api.tasks(pid)]).then(([p,d,h,m,t])=>{setP(p);setDs(d);setHumans(h);setModels(m);setTasks(t);const pres=searchParams.get("models");if(pres&&type==="model_vs_model"){const sids=pres.split(",").map(Number).filter(Boolean);const ini=sids.map(sid=>{const found=m.find(x=>x.id===sid);return{key:uid(),existingId:sid,name:found?.name||"",file:null}});if(ini.length>0)setCr(ini)}}).catch(e=>setMsg(e.message))},[pid,searchParams,type]);"""
text = re.sub(r'useEffect\(\(\)=>\{Promise\.all.*?\],\[pid\]\);', new_use_effect, text)

# 3. Update mvm validation to respect has_checkpoint
text = text.replace('if(cr.length<2||cr.some(x=>!x.file))throw Error("Add at least 2 models and select one .pth/.pt for each");', 'if(cr.length<2||cr.some(x=>!x.file&&!(models.find(m=>m.id===x.existingId)?.has_checkpoint)))throw Error("Add at least 2 models and provide a checkpoint for each");')

# 4. Filter out models that already have checkpoint from uploadCheckpoints
text = text.replace('ids.push(id);files.push(r.file!)', 'if(r.file){ids.push(id);files.push(r.file)}')

# 5. Hide checkpoint upload if has_checkpoint is true
text = text.replace('{r.file&&<small>{(r.file.size/1048576).toFixed(2)} MB</small>}</label></div>', '{r.file&&<small>{(r.file.size/1048576).toFixed(2)} MB</small>}</label>}{r.existingId&&models.find(m=>m.id===r.existingId)?.has_checkpoint&&<div className="explain" style={{marginTop:"8px"}}><b>Ready</b><span>This model already has a checkpoint in the directory.</span></div>}</div>')

open("frontend/src/pages/ProjectDetail.tsx", "w").write(text)
