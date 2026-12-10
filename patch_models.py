text = open("frontend/src/pages/Models.tsx").read()

import re

# Add useSearchParams or handle missing id
replacement = """export default function Models(){
  const {id} = useParams();
  const nav = useNavigate();
  const [pid, setPid] = useState<number | null>(id ? Number(id) : null);
  const [models,setModels] = useState<Participant[]>([]);
  const [busy,setBusy] = useState(false);
  const [msg,setMsg] = useState("");
  const [newModel, setNewModel] = useState("");
  const [file, setFile] = useState<File|null>(null);
  const [selected, setSelected] = useState<Set<number>>(new Set());

  useEffect(()=>{
    if (!pid) {
      api.projects().then(projects => {
        if (projects.length > 0) {
          setPid(projects[0].id);
        } else {
          setMsg("No projects found. Create a project first.");
        }
      }).catch(e => setMsg(e.message));
    } else {
      api.models(pid).then(setModels).catch(e=>setMsg(e.message));
    }
  },[pid]);
"""
text = re.sub(r'export default function Models\(\)\{.*?useEffect\(\(\)=>\{.*?\},\[pid\]\);', replacement, text, flags=re.DOTALL)

open("frontend/src/pages/Models.tsx", "w").write(text)
