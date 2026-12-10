text = open("frontend/src/pages/Models.tsx").read()
text = text.replace('api.uploadCheckpoints(pid, [file]', 'api.uploadCheckpoints(pid!, [file]')
text = text.replace('api.models(pid)', 'api.models(pid!)')
open("frontend/src/pages/Models.tsx", "w").write(text)
