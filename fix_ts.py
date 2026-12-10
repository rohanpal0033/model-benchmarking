text = open("frontend/src/pages/Models.tsx").read()
import re
text = text.replace('const m = await api.createModel(pid, newModel.trim());', 'if(!pid) throw Error("No project context found");\n      const m = await api.createModel(pid, newModel.trim());')
open("frontend/src/pages/Models.tsx", "w").write(text)
