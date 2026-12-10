text = open("frontend/src/pages/ProjectDetail.tsx").read()
import re

# 1. Prevent uploadCheckpoints if files is empty
text = text.replace('await api.uploadCheckpoints(pid,files,ids);', 'if(files.length>0){await api.uploadCheckpoints(pid,files,ids);}')
open("frontend/src/pages/ProjectDetail.tsx", "w").write(text)
