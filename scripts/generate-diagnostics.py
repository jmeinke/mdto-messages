"""Generate language-native lookups. Conversion never reads runtime files."""
from pathlib import Path
import json
import subprocess
root=Path(__file__).resolve().parents[1]
spec=json.loads((root/"spec/diagnostics.json").read_text(encoding="utf-8"))
(root/"src/diagnostics.ts").write_text("// Generated from spec/diagnostics.json.\nexport const diagnostics = "+json.dumps(spec,indent=2)+" as const;\n")
(root/"packages/python/src/mdto_messages/diagnostics.py").write_text('"""Generated from spec/diagnostics.json."""\n\n# fmt: off\nDIAGNOSTICS = '+json.dumps(spec,indent=4)+"\n# fmt: on\n")
code = '''// Code generated from spec/diagnostics.json. DO NOT EDIT.

package mdto

// Diagnostic describes a detected transformation or loss.
type Diagnostic struct {
	Code string `json:"code"`
	Severity string `json:"severity"`
	Action string `json:"action"`
}

// Describe looks up a code in the shared diagnostic catalog.
func Describe(code string) (Diagnostic, bool) {
 switch code {
'''
for name, diagnostic in spec.items():
    severity = json.dumps(diagnostic["severity"])
    action = json.dumps(diagnostic["action"])
    code += f' case {json.dumps(name)}: return Diagnostic{{code,{severity},{action}}},true\n'
(root/"diagnostics.go").write_text(code + ' default: return Diagnostic{},false\n }\n}\n')
subprocess.run(["gofmt", "-w", str(root/"diagnostics.go")], check=True)
