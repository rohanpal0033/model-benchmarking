import re

text = open("frontend/src/pages/ProjectDetail.tsx").read()

# 1. Update initialCR
text = text.replace('function initialCR():CR[]{return[{key:uid(),existingId:null,name:"",file:null},{key:uid(),existingId:null,name:"",file:null}]}', 'function initialCR():CR[]{return[{key:uid(),existingId:-1,name:"",file:null},{key:uid(),existingId:-1,name:"",file:null}]}')

# 2. Update setCr adding model
text = text.replace('+ Add model</button>', '+ Add model</button>') # just a marker
text = text.replace('onClick={()=>setCr(v=>[...v,{key:uid(),existingId:null,name:"",file:null}])}', 'onClick={()=>setCr(v=>[...v,{key:uid(),existingId:-1,name:"",file:null}])}')

# 3. Update select element logic
select_regex = r'<select value=\{r\.existingId\?\?"new"\}onChange=\{e=>\{(.*?)\}\}\}><option value="new">\+ Create new model</option>\{models\.map\(m=><option key=\{m\.id\}value=\{m\.id\}>\{m\.name\}</option>\)\}</select>'

new_select = """<select value={r.existingId === null ? "new" : (r.existingId === -1 ? "unselected" : r.existingId)} onChange={e=>{const v=e.target.value;if(v==="new")upCr(r.key,{existingId:null,name:""});else if(v==="unselected")upCr(r.key,{existingId:-1,name:""});else{const x=models.find(m=>m.id===Number(v));upCr(r.key,{existingId:Number(v),name:x?.name||""})}}}><option value="unselected" disabled>Select Model from Directory...</option><option value="new">+ Upload new model instead</option>{models.map(m=><option key={m.id}value={m.id}>{m.name}</option>)}</select>"""

text = re.sub(select_regex, new_select, text)

# 4. Hide file upload if existingId === -1
upload_regex = r'\{!r\.existingId \? <label className="checkpoint-upload">'
new_upload = r'{r.existingId === null && <label className="checkpoint-upload">'

text = re.sub(upload_regex, new_upload, text)

# 5. Hide Model Ready message if existingId === -1
ready_regex = r': <div className="explain" style=\{\{marginTop:"8px", background:"var\(--bg-card\)", border:"1px solid var\(--border\)"\}\}><b>✓ Model Ready</b><span>Using the checkpoint already saved in the directory\.</span></div>\}</div>\)'

new_ready = r'} {r.existingId !== null && r.existingId > 0 && <div className="explain" style={{marginTop:"8px", background:"var(--bg-card)", border:"1px solid var(--border)"}}><b>✓ Model Ready</b><span>Using the checkpoint already saved in the directory.</span></div>}</div>)'

text = re.sub(ready_regex, new_ready, text)

open("frontend/src/pages/ProjectDetail.tsx", "w").write(text)
