"""Encrypt the panel state for the Blackpide app.

usage: BP_CODE=XXXX-XXXX-XXXX-XXXX-XXXX python3 encrypt_panel.py state.json out/data.enc [drive_docs_url]
state.json may be the raw panel/state object, or db_get output (the JSON line after the header).
Output: base64( iv[12] || AES-256-GCM ciphertext+tag ), key = PBKDF2-SHA256(code, "blackpide-panel-v1", 210000).
"""
import base64, hashlib, json, os, re, sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

code = re.sub(r"[^A-Z2-7]", "", os.environ["BP_CODE"].upper())
assert len(code) == 20, "setup code must be 20 base32 letters"
key = hashlib.pbkdf2_hmac("sha256", code.encode(), b"blackpide-panel-v1", 210000, 32)

raw = open(sys.argv[1], encoding="utf-8").read()
state = None
for line in [raw] + raw.splitlines():
    line = line.strip()
    if line.startswith("{"):
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if "kpi" in obj or "res" in obj:
            state = obj
            break
assert state, "no panel state found"

docs = sys.argv[3] if len(sys.argv) > 3 else (state.get("links") or {}).get("docs")
if docs:
    state.setdefault("links", {})["docs"] = docs
# files stored inside Claude can't open from the phone app: point them to the Drive folder
for d in state.get("docs", []):
    if str(d.get("u", "")).startswith("/_blob/"):
        d["u"] = docs or "#"

iv = os.urandom(12)
ct = AESGCM(key).encrypt(iv, json.dumps(state, ensure_ascii=False, separators=(",", ":")).encode(), None)
os.makedirs(os.path.dirname(sys.argv[2]) or ".", exist_ok=True)
open(sys.argv[2], "w").write(base64.b64encode(iv + ct).decode() + "\n")
print("encrypted", len(ct), "bytes ->", sys.argv[2])

# staff copy: only today + next 7 days of reservations, no money/tax/mail data
staff_code = re.sub(r"[^A-Z2-7]", "", os.environ.get("BP_STAFF_CODE", "").upper())
if len(staff_code) == 20:
    import datetime
    today = datetime.date.today().isoformat(); until = (datetime.date.today() + datetime.timedelta(days=7)).isoformat()
    keep = ("id", "src", "date", "time", "name", "n", "st", "lbl", "note", "tel")
    res = [{k: r[k] for k in keep if k in r} for r in state.get("res", []) if today <= r.get("date", "") <= until and r.get("st") in ("ok", "wait")]
    staff = {"role": "staff", "updated": state.get("updated"), "updatedIso": state.get("updatedIso"), "res": res}
    skey = hashlib.pbkdf2_hmac("sha256", staff_code.encode(), b"blackpide-staff-v1", 210000, 32)
    iv = os.urandom(12)
    sct = AESGCM(skey).encrypt(iv, json.dumps(staff, ensure_ascii=False).encode(), None)
    spath = os.path.join(os.path.dirname(sys.argv[2]) or ".", "data-staff.enc")
    open(spath, "w").write(base64.b64encode(iv + sct).decode() + "\n")
    print("staff copy:", len(res), "reservations ->", spath)
