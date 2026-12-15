import type {User,Project,AnnotationFile,Participant,Dataset,Task,Pipeline} from "../types";
const API_URL=import.meta.env.VITE_API_URL||"http://127.0.0.1:8000/api/v1";
export const tokenStore={get:()=>localStorage.getItem("benchmark_token"),set:(t:string)=>localStorage.setItem("benchmark_token",t),clear:()=>localStorage.removeItem("benchmark_token")};
async function request<T>(path:string,options:RequestInit={},auth=true):Promise<T>{const h=new Headers(options.headers);if(!(options.body instanceof FormData))h.set("Content-Type","application/json");const t=tokenStore.get();if(auth&&t)h.set("Authorization",`Bearer ${t}`);let r:Response;try{r=await fetch(`${API_URL}${path}`,{...options,headers:h})}catch{throw new Error(`Cannot reach backend at ${API_URL}. Start FastAPI on port 8000.`)}const text=await r.text();let d:any=null;try{d=text?JSON.parse(text):null}catch{d=text}if(!r.ok){const msg=typeof d==="object"&&d?.detail?(Array.isArray(d.detail)?d.detail.map((x:any)=>`${x.loc?.join(".")}: ${x.msg}`).join(", "):String(d.detail)):`Request failed (${r.status})`;const err:any=new Error(msg);err.status=r.status;throw err}return d as T}
async function download(path:string){const h=new Headers();const t=tokenStore.get();if(t)h.set("Authorization",`Bearer ${t}`);const r=await fetch(`${API_URL}${path}`,{headers:h});if(!r.ok)throw new Error(`Download failed (${r.status})`);return r.blob()}
export async function register(name:string,email:string,password:string){return request<User>("/auth/register",{method:"POST",body:JSON.stringify({name,email,password})},false)}
export async function login(email:string,password:string){const b=new URLSearchParams();b.set("username",email);b.set("password",password);const r=await fetch(`${API_URL}/auth/login`,{method:"POST",headers:{"Content-Type":"application/x-www-form-urlencoded"},body:b});const d=await r.json();if(!r.ok)throw new Error(d.detail||"Login failed");tokenStore.set(d.access_token);return d}
export const api={
 me:()=>request<User>("/auth/me"),
 projects:()=>request<Project[]>("/projects"),
 project:(id:number)=>request<Project>(`/projects/${id}`),
 createProject:(p:{name:string;description?:string})=>request<Project>("/projects",{method:"POST",body:JSON.stringify({...p,pipeline_type:"mixed"})}),
 deleteProject:(id:number)=>request<void>(`/projects/${id}`,{method:"DELETE"}),
 datasets:async(id:number)=>request<Dataset[]>(`/projects/${id}/datasets`),
 createDataset:(id:number,name:string)=>request<Dataset>(`/projects/${id}/datasets`,{method:"POST",body:JSON.stringify({name,total_items:0})}),
 annotators:async(id:number)=>request<Participant[]>(`/projects/${id}/annotators`),
 createAnnotator:(id:number,name:string)=>request<Participant>(`/projects/${id}/annotators`,{method:"POST",body:JSON.stringify({name})}),
 models:async(id:number)=>request<Participant[]>(`/projects/${id}/models?t=${Date.now()}`),
 createModel:(id:number,name:string)=>request<Participant>(`/projects/${id}/models`,{method:"POST",body:JSON.stringify({name})}),
 deleteModel:(projectId:number,modelId:number)=>request<void>(`/projects/${projectId}/models/${modelId}`,{method:"DELETE"}),
 annotationFiles:(id:number)=>request<AnnotationFile[]>(`/projects/${id}/annotation-files`),
 uploadAnnotationsBatch:async(projectId:number,files:File[],sourceType:"human"|"model"|"ground_truth",datasetId:number,participantId?:number)=>{const f=new FormData();files.forEach(x=>f.append("files",x));f.append("source_type",sourceType);f.append("dataset_id",String(datasetId));if(sourceType==="human"&&participantId)f.append("annotator_id",String(participantId));else if(sourceType==="model"&&participantId)f.append("model_id",String(participantId));return request<{uploaded:AnnotationFile[];failed:any[];uploaded_count:number;failed_count:number}>(`/projects/${projectId}/uploads/annotations-batch`,{method:"POST",body:f})},
 uploadBenchmarkDataset:async(projectId:number,file:File,groundTruthFiles:File[],name:string,clipLimit?:number)=>{const f=new FormData();f.append("file",file);groundTruthFiles.forEach(x=>f.append("ground_truth_files",x));f.append("name",name);if(clipLimit&&clipLimit>0)f.append("clip_limit",String(clipLimit));return request<Dataset>(`/projects/${projectId}/benchmark-datasets`,{method:"POST",body:f})},
 uploadCheckpoints:async(projectId:number,files:File[],modelIds:number[])=>{const f=new FormData();files.forEach(x=>f.append("files",x));f.append("model_ids",modelIds.join(","));return request<{uploaded:any[];uploaded_count:number}>(`/projects/${projectId}/uploads/checkpoints`,{method:"POST",body:f})},
 tasks:(id:number)=>request<Task[]>(`/projects/${id}/tasks`),
 task:(projectId:number,taskId:number)=>request<Task>(`/projects/${projectId}/tasks/${taskId}`),
 taskProgress:(projectId:number,taskId:number)=>request<any>(`/projects/${projectId}/tasks/${taskId}/progress`),
 createTask:(projectId:number,p:{name:string;pipeline_type:Pipeline;dataset_id?:number|null;iou_threshold:number;participants:{participant_type:"human"|"model";participant_id:number;display_name:string}[]})=>request<Task>(`/projects/${projectId}/tasks`,{method:"POST",body:JSON.stringify(p)}),
 runTask:(projectId:number,taskId:number)=>request<Task>(`/projects/${projectId}/tasks/${taskId}/run`,{method:"POST"}),
 runBatch:(projectId:number,taskIds:number[])=>request<any>(`/projects/${projectId}/tasks/run-batch`,{method:"POST",body:JSON.stringify(taskIds)}),
 taskReport:(projectId:number,taskId:number,type:"csv"|"xlsx"|"pdf")=>request<any>(`/projects/${projectId}/task-reports/${taskId}/${type}`,{method:"POST"}),
 downloadTaskReport:(projectId:number,taskId:number,type:"csv"|"xlsx"|"pdf")=>download(`/projects/${projectId}/task-reports/${taskId}/${type}/download`),
 predictionModel:(projectId:number)=>request<any>(`/projects/${projectId}/prediction`),
 prediction:async(projectId:number,file:File)=>{const f=new FormData();f.append("file",file);return request<any>(`/projects/${projectId}/prediction`,{method:"POST",body:f})},
};
