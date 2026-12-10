import re
text = open('frontend/src/pages/ProjectDetail.tsx').read()
m = re.search(r'const mvm.*?=>\s*\{.*?(?=const detection)', text, flags=re.DOTALL)
if m: print(m.group(0))
