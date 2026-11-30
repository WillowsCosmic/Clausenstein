import json, sys, urllib.request, urllib.error

FIELD = "text"   # change if the Schema tab shows a different field name
URL = "http://localhost:8000/analyze"

path = sys.argv[1]
text = open(path, encoding="utf-8").read()
req = urllib.request.Request(
    URL,
    data=json.dumps({FIELD: text}).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST",
)
try:
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.load(resp)
        status = resp.status
except urllib.error.HTTPError as e:
    print("status:", e.code)
    print(e.read().decode("utf-8", errors="replace"))
    sys.exit(1)

print("status:", status)
findings = data.get("findings", [])
print("findings:", len(findings))
for f in findings:
    print(f"- [{f['severity']}] {f['check_name']} {f['section_ids']}: {f['explanation']}")
