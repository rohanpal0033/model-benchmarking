text = open("frontend/src/lib/api.ts").read()
import re
new_error_logic = """
    const err = await r.json().catch(() => ({}));
    if (Array.isArray(err.detail)) {
      throw new Error("Validation Error: " + err.detail.map((e:any) => `${e.loc.join('.')}: ${e.msg}`).join(", "));
    }
    throw new Error(err.detail || err.message || "API request failed");
"""
text = re.sub(r'const err = await r\.json\(\)\.catch\(\(\) => \(\{\}\)\);\s*throw new Error\(err\.detail \|\| err\.message \|\| "API request failed"\);', new_error_logic, text)
open("frontend/src/lib/api.ts", "w").write(text)
