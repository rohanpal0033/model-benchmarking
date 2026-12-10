text = open("frontend/src/lib/api.ts").read()
import re

old_throw = 'throw new Error(typeof d==="object"&&d?.detail?String(d.detail):`Request failed (${r.status})`);'
new_throw = 'throw new Error(typeof d==="object"&&d?.detail?(Array.isArray(d.detail)?d.detail.map((x:any)=>`${x.loc?.join(".")}: ${x.msg}`).join(", "):String(d.detail)):`Request failed (${r.status})`);'

text = text.replace(old_throw, new_throw)
open("frontend/src/lib/api.ts", "w").write(text)
