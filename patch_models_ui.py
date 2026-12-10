text = open("frontend/src/pages/Models.tsx").read()

import re

# 1. Add fileKey state
text = text.replace('const [file, setFile] = useState<File|null>(null);', 'const [file, setFile] = useState<File|null>(null);\n  const [fileKey, setFileKey] = useState(Date.now());')

# 2. Reset fileKey on successful upload
text = text.replace('setNewModel(""); setFile(null);', 'setNewModel(""); setFile(null); setFileKey(Date.now());')

# 3. Apply fileKey to input
text = text.replace('<input type="file" accept=".pth,.pt" onChange={e=>setFile(e.target.files?.[0]||null)} />', '<input key={fileKey} type="file" accept=".pth,.pt" onChange={e=>setFile(e.target.files?.[0]||null)} />')

# 4. Add delete handler
delete_handler = """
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
"""
text = text.replace('const upload = async (e:React.FormEvent) => {', delete_handler + '\n  const upload = async (e:React.FormEvent) => {')

# 5. Add Delete column in header
text = text.replace('<b>Last Benchmark</b>', '<b>Last Benchmark</b>\n          <b style={{width:"50px"}}></b>')

# 6. Add Delete button in row
row_replace = """<span>{m.latest_benchmark_date ? new Date(m.latest_benchmark_date).toLocaleString() : "Never"}</span>
            <span style={{textAlign:"right"}}><button type="button" className="secondary small" onClick={(e)=>del(m.id, e)}>Delete</button></span>"""
text = text.replace('<span>{m.latest_benchmark_date ? new Date(m.latest_benchmark_date).toLocaleString() : "Never"}</span>', row_replace)

open("frontend/src/pages/Models.tsx", "w").write(text)
