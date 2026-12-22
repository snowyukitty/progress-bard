"""Build the self-contained studio and an ESM renderer. Standard library only."""
from pathlib import Path
import re
import json

root = Path(__file__).resolve().parent
def read(name):
    return (root / name).read_text(encoding="utf-8")

def write(name, text):
    (root / name).write_text(text, encoding="utf-8", newline="\n")

def inline(name):
    code = read(name + ".js")
    if "</script" in code.lower():
        raise ValueError("Unsafe inline script boundary in " + name)
    return f'<script id="{name}">\n{code}\n</script>'

shell = read("shell.html")
fixture = json.dumps(json.loads(read("examples/bindery.json")), ensure_ascii=False, separators=(",",":")).replace("<",r"\u003c")
assert shell.count("<!--scripts-->") == 1
contents = "\n".join(map(inline, ("engine", "coast", "mov", "ui")))
source, count = re.subn(r"window\.ProgressBard\s*=", "ProgressBard =", read("engine.js"))
assert count == 1
contents = '<script>window.bindingStudy='+fixture+';</script>\n'+contents
write("index.html", shell.replace("<!--scripts-->", contents))
write("progress-bard.mjs", "let ProgressBard;\n" + source + "\nexport default ProgressBard;\n")
