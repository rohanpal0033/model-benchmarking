text = open("frontend/src/pages/ProjectDetail.tsx").read()

import re

# Find the exact checkpoint-upload label for the model vs model form
# It looks like:
# <label className="checkpoint-upload"><span>Select checkpoint <b>.pth / .pt</b></span><input type="file"accept=".pth,.pt"disabled={busy}onChange={e=>upCr(r.key,{file:e.target.files?.[0]||null})}/>{r.file&&<small>{(r.file.size/1048576).toFixed(2)} MB</small>}</label>{r.existingId&&models.find(m=>m.id===r.existingId)?.has_checkpoint&&<div className="explain" style={{marginTop:"8px"}}><b>Ready</b><span>This model already has a checkpoint in the directory.</span></div>}

search = r'<label className="checkpoint-upload"><span>Select checkpoint <b>\.pth / \.pt</b></span><input type="file"accept="\.pth,\.pt"disabled=\{busy\}onChange=\{e=>upCr\(r\.key,\{file:e\.target\.files\?\.\[0\]\|\|null\}\)\}/>\{r\.file&&<small>\{\(r\.file\.size/1048576\)\.toFixed\(2\)\} MB</small>\}</label>\{r\.existingId&&models\.find\(m=>m\.id===r\.existingId\)\?\.has_checkpoint&&<div className="explain" style=\{\{marginTop:"8px"\}\}><b>Ready</b><span>This model already has a checkpoint in the directory\.</span></div>\}'

replace = r'{!(r.existingId && models.find(m=>m.id===r.existingId)?.has_checkpoint) ? <label className="checkpoint-upload"><span>Select checkpoint <b>.pth / .pt</b></span><input type="file"accept=".pth,.pt"disabled={busy}onChange={e=>upCr(r.key,{file:e.target.files?.[0]||null})}/>{r.file&&<small>{(r.file.size/1048576).toFixed(2)} MB</small>}</label> : <div className="explain" style={{marginTop:"8px", background:"var(--bg-card)", border:"1px solid var(--border)"}}><b>✓ Model Ready</b><span>Using the checkpoint already saved in the directory.</span></div>}'

new_text = re.sub(search, replace, text)
open("frontend/src/pages/ProjectDetail.tsx", "w").write(new_text)
