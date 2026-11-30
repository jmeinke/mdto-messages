"""Compare native parsers on a reproducible grammar of supported Markdown."""
from pathlib import Path
import itertools
import json
import os
import subprocess
import sys
import tempfile

root=Path(__file__).resolve().parents[1]
python=os.environ.get("PYTHON",sys.executable)
items=["Café","emoji 😀","x &amp; y","`x < y`","[docs](https://example.org/path)","**bold**","*emphasis*","~~old~~"]
patterns=["{}","## {}","- {}\n- other","> {}","{}\n\nSecond.","| Key | Value |\n| --- | --- |\n| one | {} |"]
inputs=[pattern.format(item) for item,pattern in itertools.product(items,patterns)]
inputs+=["**x** and *y*","Ref[^1].\n\n[^1]: A source.", "3. a\n4. b","- first\n  - child","Use [doc](/relative).","Title\n=====\n\n\u200b","<aside>note</aside>"]
inputs += ["# **Ready**", "www.example.org", "![](https://example.org/a_b)", "A\r\n\r\nB", "> one\n>\n> two", "label [x](https://example.org/?x=1&amp;y=2)", "- item\n  > quote"]
inputs += ["ref[^x].\n\n[^x]: first\n\n    second", "- [x] first\n\n  second", "one &amp; two", "*é* and 😀", "<https://example.org>", "# [x](/relative)"]
inputs += ["Use ~retired~ here.", "Prefix &#27; suffix."]
# final review regressions
inputs += ["ref[^x].\n\n[^x]: first\n\n    - item", "[`x`](https://example.org)", "<pre>a</pre>\n\n<pre>b</pre>", "A&#13;B", "https://example.org/a\u0085next", "\ufeff# Heading"]
inputs += ["[café](https://bücher.example/path)", "[idn](https://faß.de)", "3. a\n   - nested\n4. b\n\n> **quote**\n\n```\ncode\n```"]
# Mixed Slack documents exercise both the native and the flattened paths.
inputs += [
    "Intro\n\n---\n\n- a",
    "| Key | Value |\n| --- | --- |\n| a | b |\n\n> quote",
    "- a\n\nRef[^1].\n\n[^1]: Note",
    "> ## Heading",
    "- - a",
    "> raw\n>\n> tail",
    "## Title\n\nIntro\n\n- a",
]
inputs += [
    "- a\n- b\n\n| a | b |\n|---|---|\n| 1 | 2 |",
    "- a\n- b\n\n" + "x" * 4000,
    "> **" + "😀" * 1600 + "**", "```\n" + "z" * 3100 + "\n```",
    "3. " + "a" * 1800 + "\n4. " + "b" * 1800,
    "- " + "z" * 3020 + "\n- next",
    "2*3*4 and 10*20*30", "2*three*4 and *3*",
    "<https://müller.de>", "<https://aа.de>", "[x](https://xn--mller-kva.de)",
]
inputs.append(" ".join(["[x](https://" + ".".join(["é"] * 21) + ")"] * 15))
inputs.append("." * 900 + " https://" + ".".join(["é"] * 23) + "/" + "x" * 150 + "%zz")
# Slack fills the current body before splitting long sections or groups of list items.
inputs += [
    "- a\n\n" + "x" * 6200 + "\n\ntail",
    "- a\n\n```\n" + "x" * 1497 + "\n" + "y" * 2000 + "\n```",
    "a" * 2997 + "\n\n**" + "😀" * 1550 + "**",
    "lead\n\n3. " + "a" * 1200 + "\n4. " + "b" * 1200 + "\n5. " + "c" * 1200 + "\n\ntail",
]
inputs += [
    "| Plan | Price | Owner |\n|---|---|---|\n| Pro | 12 | Sam |\n| Free | 0 | |",
    "Read [More](https://example.org/a%2Fb?x=1&amp;y=2) or <https://example.org/a_b>.",
]
inputs += [
    "Read **the _[guide](https://example.org)_!** Next: ([example.org](https://example.org/path)).",
    "[one](https://x.org).[two](https://y.org) and **[x.org](https://x.org)**",
    "[Docs](https://example.org/a(b)) and [DOCS](https://example.org/): next.",
]
data=json.dumps(inputs)
def run(cmd,cwd):
    return json.loads(subprocess.run(cmd,input=data,text=True,capture_output=True,check=True,cwd=cwd).stdout)
js=run(["node","--input-type=module","-e","import{readFileSync}from'node:fs';import{parseDocument}from'./dist/render.js';import{convert,toMessages}from'./dist/index.js';console.log(JSON.stringify(JSON.parse(readFileSync(0)).map(s=>[parseDocument(s),...['plaintext','whatsapp','google-chat'].flatMap(target=>['compact','readable'].map(policy=>convert(s,target,{policy}).text)),...['telegram','slack','discord','google-chat'].map(t=>toMessages(s,t))])));"],root)
py=run([python,"-c","import json,sys;from dataclasses import asdict;from mdto_messages.core import _parse_document;from mdto_messages import convert,to_messages;print(json.dumps([[_parse_document(s).to_dict(),*(convert(s,t,policy=p).text for t in ('plaintext','whatsapp','google-chat') for p in ('compact','readable')),*(asdict(to_messages(s,t)) for t in ('telegram','slack','discord','google-chat'))] for s in json.load(sys.stdin)]))"],root)
with tempfile.TemporaryDirectory() as directory:
    source = Path(directory) / "input.json"
    result = Path(directory) / "result.json"
    source.write_text(data, encoding="utf-8")
    subprocess.run(["go", "test", "-count=1", "-run", "^TestDifferentialProbe$", ".", "-args",
                    "-mdto-input", str(source), "-mdto-output", str(result)], cwd=root, check=True)
    go = json.loads(result.read_text(encoding="utf-8"))
if "--schema" in sys.argv:
    from jsonschema import Draft202012Validator
    schema = json.loads((root/"spec/ir/v1.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    for implementation in (js,py,go):
        for row in implementation:
            validator.validate(row[0])
for i,(a,b,c) in enumerate(zip(js,py,go,strict=True)):
    if a!=b or a!=c:
        for position,(x,y,z) in enumerate(zip(a,b,c,strict=True)):
            if x!=y or x!=z:
                raise SystemExit(f"Output mismatch for case {i}, field {position}: {inputs[i]!r}\nTS={x}\nPY={y}\nGO={z}")
print(f"{len(inputs)} documents matched exactly in TypeScript, Go and Python.")
