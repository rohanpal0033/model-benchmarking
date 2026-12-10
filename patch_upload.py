text = open("backend/app/api/routes/uploads.py").read()
text = text.replace('if len(files) != len(ids) or len(files) < 2:', 'if len(files) != len(ids):')
open("backend/app/api/routes/uploads.py", "w").write(text)
