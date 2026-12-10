text = open("frontend/src/pages/ProjectDetail.tsx").read()
# Find the stray closing brace
text = text.replace('MB</small>}</label>}{r.existingId', 'MB</small>}</label>{r.existingId')
open("frontend/src/pages/ProjectDetail.tsx", "w").write(text)
