text = open("frontend/src/pages/Models.tsx").read()
import re
new_header = """    <header>
      <div>
        {id ? <Link to={`/projects/${pid}`}>← Project tasks</Link> : <span>Home &gt; Model Directory</span>}
        <small>MODEL DIRECTORY</small>
        <h1>Registered Models</h1>
        <p>Manage model checkpoints and view their latest benchmark results.</p>
      </div>
    </header>"""
text = re.sub(r'<header>.*?</header>', new_header, text, flags=re.DOTALL)
open("frontend/src/pages/Models.tsx", "w").write(text)
