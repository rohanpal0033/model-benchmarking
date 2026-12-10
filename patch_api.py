text = open("frontend/src/lib/api.ts").read()
import re
text = text.replace('createModel:(id:number,name:string)=>request<Participant>(`/projects/${id}/models`,{method:"POST",body:JSON.stringify({name})}),', 'createModel:(id:number,name:string)=>request<Participant>(`/projects/${id}/models`,{method:"POST",body:JSON.stringify({name})}),\n deleteModel:(projectId:number,modelId:number)=>request<void>(`/projects/${projectId}/models/${modelId}`,{method:"DELETE"}),')
open("frontend/src/lib/api.ts", "w").write(text)
