"""Add documents (PDF, images…) to the Blackpide app, encrypted.

usage (from the app repo root):
  BP_CODE=... python3 tools/encrypt_docs.py add FILE --title "…" --folder Vergi --date "8 Ara 2026" [--key DRIVE_FILE_ID] [--drive URL]
      optional: --fr "Extrait Kbis" (official French name, used as file name when he sends it), --exp 2027-01-01
      --exp-note "…" (yellow notice in the app from 21 days before), --pin 1 (shown under "En çok istenenler")
  BP_CODE=... python3 tools/encrypt_docs.py link --url URL --title "…" --folder Personel --date "8 Ara 2026" --ts 2026-12-08
      only a link (Gmail/Drive), no file stored: for ID papers, payslips, anything with a social security number
  BP_CODE=... python3 tools/encrypt_docs.py list
Folders: Şirket, Muhasebe, Vergi, Kira, Belediye ve cezalar, Personel, Platformlar, Tanıtım, Yeni proje, Diğer (old names are mapped).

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

ALIAS = {"Ceza": "Belediye ve cezalar", "Posta": "Vergi", "Banka": "Muhasebe", "Sigorta": "Şirket"}
KEEP = ("fr", "exp", "en", "pin", "name")

def put(items, item):
    old = next((x for x in items if x["id"] == item["id"]), {})
    for k in KEEP:
        if not item.get(k) and old.get(k):
            item[k] = old[k]
    item = {k: v for k, v in item.items() if v not in (None, "")}
    return [x for x in items if x["id"] != item["id"]] + [item]

def common(p):
    p.add_argument("--title", required=True); p.add_argument("--folder", required=True); p.add_argument("--date", required=True)
    p.add_argument("--ts", default=""); p.add_argument("--fr", default=""); p.add_argument("--exp", default="")
    p.add_argument("--exp-note", default=""); p.add_argument("--pin", type=int, default=0)

def fields(a):
    return {"t": a.title, "f": ALIAS.get(a.folder, a.folder), "d": a.date, "ts": a.ts or a.date, "fr": a.fr, "exp": a.exp, "en": a.exp_note, "pin": a.pin or None}

def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("add"); a.add_argument("file"); a.add_argument("--key"); a.add_argument("--drive"); common(a)
    l = sp.add_parser("link"); l.add_argument("--url", required=True); common(l)
    sp.add_parser("list")
    args = ap.parse_args()
    os.makedirs("docs", exist_ok=True)
    items = load_index()
    if args.cmd == "list":
        for x in items: print(x["ts"], x["f"], "|", x["t"], "|", x.get("s", "link"))
        return
    if args.cmd == "link":
        assert args.url.startswith("https://")
        did = hashlib.sha256((args.url + "|" + args.title + "|link").encode()).hexdigest()[:20]
        save_index(put(items, {"id": did, "url": args.url, **fields(args)}))
        print("linked", did, args.title); return
    raw = open(args.file, "rb").read()
    key = args.key or hashlib.sha256(raw).hexdigest()
    did = hashlib.sha256((key + "|blackpide-doc").encode()).hexdigest()[:20]
    open(f"docs/{did}.bin", "wb").write(seal(raw))
    mime = mimetypes.guess_type(args.file)[0] or "application/pdf"
    ext = mimetypes.guess_extension(mime) or ".pdf"
    clean = lambda t: re.sub(r"\s+", " ", re.sub(r"[^\w\- ]", " ", t))[:90].strip()
    item = {"id": did, "s": human(len(raw)), "mime": mime, "drive": args.drive or "", **fields(args)}
    if args.fr: item["name"] = "BULLDOG VEGAN - " + clean(args.fr) + ext
    items = put(items, item)
    for x in items: x.setdefault("name", clean(x["t"]) + ext) if x["id"] == did else None
    save_index(items)
    print("added", did, args.title, human(len(raw)))

if __name__ == "__main__":
    main()
