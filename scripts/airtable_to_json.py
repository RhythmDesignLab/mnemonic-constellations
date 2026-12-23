#!/usr/bin/env python3
"""Costellazioni mnemoniche: legge la tabella Airtable e scrive data.json e data.js.

Lo esegue la GitHub Action .github/workflows/aggiorna-dati.yml. Usa solo la
libreria standard di Python. Variabili d'ambiente:
  AIRTABLE_TOKEN    token personale Airtable (segreto del repository)
  AIRTABLE_BASE_ID  id della base, comincia con "app"
  AIRTABLE_TABLE    nome o id della tabella (predefinito: "Database")
  AIRTABLE_VIEW     facoltativo: vista da leggere (es. solo i record pubblicabili)

Per provarlo senza Airtable: python3 scripts/airtable_to_json.py --from-json righe.json
(un elenco di oggetti con gli stessi nomi di colonna della tabella).
"""
import json, os, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "img"

AXES = {  # colonna Airtable -> chiave dell'asse nella pagina
    "Tipi di memoria": "mem", "Principio organizzativo": "pri", "Meccanismi attivanti": "mec",
    "Localizzazione del contenuto": "loc", "Agency mnemonica": "age",
    "Temporalità d’uso": "tem", "Scala d’uso": "sca",
}
TEXT = {  # chiave nella pagina -> (colonna italiana, colonna inglese)
    "nome": ("Nome", "Name (EN)"), "cat": ("Categoria", "Category (EN)"),
    "data": ("Datazione e luogo", "Date and place (EN)"), "autore": ("Autore/Editore", "Author/Publisher (EN)"),
    "coll": ("Collocazione", "Held at (EN)"), "comp": ("Composizione", "Composition (EN)"),
    "uso": ("Istruzioni per l’uso", "Instructions for use (EN)"), "storia": ("Notizie storiche", "Historical notes (EN)"),
    "mot": ("Motivazione della codifica", "Coding rationale (EN)"),
}
TIPO = {"artefatto": "art", "pratica": "pra", "sistema di conoscenza": "sis"}
CONF_EN = {"alta": "high", "media": "medium", "bassa": "low"}


def norm(name):
    """Confronto dei nomi di colonna tollerante ad apostrofi e spazi."""
    return re.sub(r"\s+", " ", str(name).replace("’", "'").replace("‘", "'")).strip().lower()


def text(v):
    if v is None:
        return ""
    if isinstance(v, list):
        return ", ".join(text(x) for x in v)
    if isinstance(v, dict):
        return str(v.get("name") or v.get("text") or "")
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def values(v):
    """Valori di un asse: testo separato da virgole o campo a scelta multipla."""
    if isinstance(v, list):
        return [text(x) for x in v if text(x)]
    return [x.strip() for x in re.split(r"[,;]\s*", text(v)) if x.strip()]


def year(v):
    t = text(v)
    try:
        return int(float(t)) if t else None
    except ValueError:
        return None


def credit(v):
    """'Testo… https://indirizzo' -> {pre, name, url, post} come nella pagina."""
    t = text(v)
    if not t:
        return None
    m = re.search(r"(https?://\S+)\s*$", t)
    if not m:
        return {"pre": t, "name": "", "url": "", "post": ""}
    body = t[:m.start()].rstrip()
    # Il nome che porta al link: le ultime parole prima del punto finale (es. "Restauro di Adam Cuerden.")
    n = re.search(r"(?:di|by)\s+([^.]+)\.\s*$", body)
    if n:
        return {"pre": body[:n.start(1)], "name": n.group(1), "url": m.group(1), "post": body[n.end(1):]}
    return {"pre": body + " ", "name": m.group(1), "url": m.group(1), "post": ""}


def download(url, dest):
    """Scarica un allegato di Airtable e lo salva come JPEG per il web (lato lungo max 1600 px)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=60) as r:
        data = r.read()
    try:
        from PIL import Image, ImageOps
        import io
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
        im.thumbnail((1600, 1600))
        im.save(dest, "JPEG", quality=85)
    except Exception as e:  # formato non leggibile (es. HEIC): salvo il file così com'è
        print(f"attenzione: non riesco a convertire {dest.name} ({e}); lo salvo com'è", file=sys.stderr)
        dest.write_bytes(data)


def load_manifest():
    try:
        return json.loads((IMG / "airtable.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


MANIFEST = None


def make_thumb(src, dest):
    """Miniatura quadrata 180×180 per il pallino della rete (serve Pillow)."""
    try:
        from PIL import Image
    except ImportError:
        print(f"attenzione: Pillow non installato, nessuna miniatura per {src.name}", file=sys.stderr)
        return
    im = Image.open(src).convert("RGB")
    w, h = im.size
    s = min(w, h)
    im = im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s)).resize((180, 180))
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest, quality=80)


def to_object(fields):
    f = {norm(k): v for k, v in fields.items()}
    get = lambda col: f.get(norm(col))
    oid = text(get("ID"))
    if not oid:
        return None
    o = {"id": oid, "orig": "young" if text(get("Origine")).lower().startswith("fondo") else "ext"}
    o["tipo"] = TIPO.get(text(get("Tipologia")).lower(), "art")
    en = {}
    for key, (it_col, en_col) in TEXT.items():
        o[key] = text(get(it_col))
        if text(get(en_col)):
            en[key] = text(get(en_col))
    o["conf"] = text(get("Confidenza"))
    if o["conf"]:
        en["conf"] = CONF_EN.get(o["conf"].lower(), o["conf"])
    o["en"] = en
    o["code"] = {k: values(get(col)) for col, k in AXES.items()}
    a, b = year(get("Epoca inizio")), year(get("Epoca fine"))
    o["ep"] = [a, b if b is not None else a] if a is not None else None
    refs = []
    for i in range(1, 13):
        t, u = text(get(f"Riferimento {i}")), text(get(f"Link {i}")).strip("<> ")
        if u:
            refs.append([t or u, u])
    o["refs"] = refs
    # Immagini: un campo allegati "Immagini" in Airtable, se c'è; altrimenti i file già nel repository.
    imgs = []
    global MANIFEST
    if MANIFEST is None:
        MANIFEST = load_manifest()
    # Il campo allegati può chiamarsi "Immagini" oppure "File immagini".
    att = next((v for v in (get("Immagini"), get("File immagini"))
                if isinstance(v, list) and v and isinstance(v[0], dict) and v[0].get("url")), None)
    if att:
        for n, a_ in enumerate(att, 1):
            dest = IMG / f"{oid}_{n}.jpg"
            key = a_.get("id") or a_.get("filename")
            if MANIFEST.get(dest.name) != key or not dest.exists():
                download(a_["url"], dest)
                MANIFEST[dest.name] = key
                if n == 1:
                    make_thumb(dest, IMG / "thumb" / f"{oid}.jpg")
            imgs.append(f"img/{dest.name}")
    else:
        for name in [x.strip() for x in text(get("File immagini")).split(",") if x.strip()]:
            if (IMG / name).exists():
                imgs.append(f"img/{name}")
            else:
                print(f"attenzione: {oid} cita l’immagine {name}, che non è nella cartella img/", file=sys.stderr)
    if not imgs:
        # Nessun nome nella colonna "File immagini": uso i file della cartella img/ che iniziano con l'ID (es. YF01_1.jpg).
        found = [p_ for p_ in IMG.glob(f"{oid}_*") if p_.is_file() and re.fullmatch(rf"{oid}_\d+\.\w+", p_.name)]
        found.sort(key=lambda p_: int(re.search(r"_(\d+)\.", p_.name).group(1)))
        imgs = [f"img/{p_.name}" for p_ in found]
    o["imgs"] = imgs
    if imgs and not (IMG / "thumb" / f"{oid}.jpg").exists():
        make_thumb(ROOT / imgs[0], IMG / "thumb" / f"{oid}.jpg")
    if imgs and (IMG / "thumb" / f"{oid}.jpg").exists():
        o["node"] = f"img/thumb/{oid}.jpg"
    c = credit(get("Crediti immagine"))
    if c:
        o["credit"] = c
    return o


def order(o):
    m = re.match(r"([A-Z]+)(\d+)$", o["id"])
    return ({"YF": 0, "EX": 1}.get(m.group(1), 2), int(m.group(2))) if m else (3, 0)


def fetch_records():
    token = os.environ["AIRTABLE_TOKEN"]
    base = os.environ["AIRTABLE_BASE_ID"]
    table = os.environ.get("AIRTABLE_TABLE") or "Database"
    view = os.environ.get("AIRTABLE_VIEW")
    out, offset = [], None
    while True:
        q = {"pageSize": "100"}
        if offset:
            q["offset"] = offset
        if view:
            q["view"] = view
        url = f"https://api.airtable.com/v0/{base}/{urllib.parse.quote(table)}?{urllib.parse.urlencode(q)}"
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            page = json.load(r)
        out += [rec.get("fields", {}) for rec in page.get("records", [])]
        offset = page.get("offset")
        if not offset:
            return out
        time.sleep(0.25)  # Airtable accetta al massimo 5 richieste al secondo


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--from-json":
        rows = json.load(open(sys.argv[2], encoding="utf-8"))
    elif not os.environ.get("AIRTABLE_TOKEN") or not os.environ.get("AIRTABLE_BASE_ID"):
        print("AIRTABLE_TOKEN o AIRTABLE_BASE_ID non impostati: pubblico i dati già presenti senza aggiornarli.")
        return
    else:
        rows = fetch_records()
        cols = sorted({k for r in rows for k in r})
        print(f"{len(rows)} righe lette da Airtable. Colonne: " + ", ".join(cols))
    objs = sorted(filter(None, (to_object(r) for r in rows)), key=order)
    ids = [o["id"] for o in objs]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        sys.exit(f"ID ripetuti nella tabella: {', '.join(sorted(dup))}")
    # La data cambia solo se cambiano i dati, così non c’è un nuovo commit ogni notte.
    updated = time.strftime("%Y-%m-%d")
    try:
        old = json.load(open(ROOT / "data.json", encoding="utf-8"))
        if old.get("objects") == objs:
            updated = old.get("updated", updated)
    except (OSError, ValueError):
        pass
    data = {"updated": updated, "objects": objs}
    txt = json.dumps(data, ensure_ascii=False, indent=1)
    (ROOT / "data.json").write_text(txt + "\n", encoding="utf-8")
    (ROOT / "data.js").write_text("window.CM_DATA = " + txt + ";\n", encoding="utf-8")
    if MANIFEST:
        (IMG / "airtable.json").write_text(json.dumps(MANIFEST, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{len(objs)} oggetti scritti in data.json e data.js")


if __name__ == "__main__":
    main()
