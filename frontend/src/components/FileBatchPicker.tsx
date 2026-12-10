import {useRef,useState} from "react";
export type Batch={files:File[];mode:"files"|"folder"};
export default function FileBatchPicker({title,onChange,disabled=false}:{title:string;onChange:(b:Batch)=>void;disabled?:boolean}){
  const fileRef=useRef<HTMLInputElement>(null),folderRef=useRef<HTMLInputElement>(null);const[files,setFiles]=useState<File[]>([]);
  function add(list:FileList|null,mode:"files"|"folder"){if(!list)return;const next=Array.from(list).filter(f=>f.name.toLowerCase().endsWith(".json"));setFiles(next);onChange({files:next,mode})}
  return <div className="batch"><div className="batch-head"><h3>{title}</h3><span>{files.length} JSON selected</span></div>
    <div className="picker-actions"><button type="button" className="secondary" disabled={disabled} onClick={()=>fileRef.current?.click()}>Select JSON files</button><button type="button" className="secondary" disabled={disabled} onClick={()=>folderRef.current?.click()}>Select folder</button></div>
    <input ref={fileRef} hidden type="file" multiple accept=".json,application/json" onChange={e=>add(e.target.files,"files")}/>
    <input ref={folderRef} hidden type="file" multiple accept=".json,application/json" onChange={e=>add(e.target.files,"folder")} {...({webkitdirectory:"",directory:""} as any)}/>
    {files.length>0&&<div className="file-list">{files.map((f,i)=><div className="file" key={`${f.name}-${i}`}><span>{(f as any).webkitRelativePath||f.name}</span><small>{(f.size/1024).toFixed(1)} KB</small></div>)}</div>}
    <p className="hint">Folder upload accepts any number of JSON files. Missing factors/clips are reported separately, not silently treated as disagreement.</p>
  </div>
}
