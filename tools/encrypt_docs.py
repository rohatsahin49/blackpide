"""Add documents (PDF, images…) to the Blackpide app, encrypted.

usage (from the app repo root):
  BP_CODE=... python3 tools/encrypt_docs.py add FILE --title "…" --folder Vergi --date "8 Ara 2026" [--key DRIVE_FILE_ID] [--drive URL]
  BP_CODE=... python3 tools/encrypt_docs.py list

Each file becomes docs/<id>.bin (AES-256-GCM, same key as data.enc). The list of documents
is itself encrypted in docs/index.enc, so nothing readable is ever stored in the repo.
Adding the same --key again replaces that document (no duplicates).
"""
import argparse, base64, hashlib, json, mimetypes, os, re, sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

code = re.sub(r"[^A-Z2-7]", "", os.environ["BP_CODE"].upper())
assert len(code) == 20, "setup code must be 20 base32 letters"
KEY = hashlib.pbkdf2_hmac("sha256", code.encode(), b"blackpide-panel-v1", 210000, 32)
IDX = "docs/index.enc"

def seal(b):
    iv = os.urandom(12)
    return iv + AESGCM(KEY).encrypt(iv, b, None)

def load_index():
    if not os.path.exists(IDX):
        return []
    blob = base64.b64decode(open(IDX).read().strip())
    return json.loads(AESGCM(KEY).decrypt(blob[:12], blob[12:], None))

def save_index(items):
    items.sort(key=lambda x: x.get("ts", ""), reverse=True)
    open(IDX, "w").write(base64.b64encode(seal(json.dumps(items, ensure_ascii=False).encode())).decode() + "\n")

def human(n):
    return f"{n/1048576:.1f} MB".replace(".", ",") if n >= 1048576 else f"{max(1, round(n/1024))} KB"

ap = argparse.ArgumentParser()
sp = ap.add_subparsers(dest="cmd", required=True)
a = sp.add_parser("add"); a.add_argument("file"); a.add_argument("--title", required=True); a.add_argument("--folder", required=True)
a.add_argument("--date", required=True); a.add_argument("--key"); a.add_argument("--drive"); a.add_argument("--ts", default="")
sp.add_parser("list")
args = ap.parse_args()
os.makedirs("docs", exist_ok=True)
items = load_index()
if args.cmd == "list":
    for x in items: print(x["ts"], x["f"], "|", x["t"], "|", x["s"])
    sys.exit()
raw = open(args.file, "rb").read()
key = args.key or hashlib.sha256(raw).hexdigest()
did = hashlib.sha256((key + "|blackpide-doc").encode()).hexdigest()[:20]
open(f"docs/{did}.bin", "wb").write(seal(raw))
mime = mimetypes.guess_type(args.file)[0] or "application/pdf"
ext = mimetypes.guess_extension(mime) or ".pdf"
items = [x for x in items if x["id"] != did]
items.append({"id": did, "t": args.title, "f": args.folder, "d": args.date, "s": human(len(raw)), "mime": mime,
              "name": re.sub(r"[^\w\- ]", "", args.title)[:80].strip() + ext, "drive": args.drive or "", "ts": args.ts or args.date})
save_index(items)
print("added", did, args.title, human(len(raw)))
