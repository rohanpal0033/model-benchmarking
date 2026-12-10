text = open("frontend/src/lib/api.ts").read()
import re
text = text.replace('models:async(id:number)=>request<Participant[]>(`/projects/${id}/models`),', 'models:async(id:number)=>request<Participant[]>(`/projects/${id}/models?t=${Date.now()}`),')
open("frontend/src/lib/api.ts", "w").write(text)
