text = open("frontend/src/pages/ProjectDetail.tsx").read()
text = text.replace('{!(r.existingId && models.find(m=>m.id===r.existingId)?.has_checkpoint) ? <label className="checkpoint-upload">', '{!r.existingId ? <label className="checkpoint-upload">')
open("frontend/src/pages/ProjectDetail.tsx", "w").write(text)
