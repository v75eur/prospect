import json, math, os, re, subprocess, unicodedata, urllib.parse, urllib.request
ville = os.environ["VILLE"].strip()
km = min(float(os.environ.get("KM") or 5), 15)
url = "https://nominatim.openstreetmap.org/search?format=json&limit=1&q=" + urllib.parse.quote(ville)
res = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "v75eur-prospect"})))
if not res:
    raise SystemExit("Ville introuvable")
lat, lon = float(res[0]["lat"]), float(res[0]["lon"])
dy = km / 111
dx = km / (111 * max(math.cos(math.radians(lat)), 0.1))
subprocess.run(["overturemaps", "download", f"--bbox={lon-dx},{lat-dy},{lon+dx},{lat+dy}", "-f", "geojson", "--type=place", "-o", "brut.geojson"], check=True)
def un(v):
    return v[0] if v else ""
lignes = []
for f in json.load(open("brut.geojson"))["features"]:
    p = f["properties"]
    nom = (p.get("names") or {}).get("primary")
    if not nom:
        continue
    x, y = f["geometry"]["coordinates"]
    tags = {"source": "Overture Maps",
            "categorie": p.get("basic_category") or (p.get("taxonomy") or {}).get("primary"),
            "adresse": (un(p.get("addresses")) or {}).get("freeform"),
            "reseaux": " ".join(p.get("socials") or []),
            "confiance": round(p.get("confidence") or 0, 2)}
    lignes.append({"nom": nom, "tel": un(p.get("phones")), "wa": "", "email": un(p.get("emails")),
                   "site": un(p.get("websites")) or un(p.get("socials")),
                   "lat": y, "lon": x, "tags": {k: v for k, v in tags.items() if v}})
from concurrent.futures import ThreadPoolExecutor
def page(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 v75eur-prospect"}), timeout=8) as r:
            return r.read(500000).decode("utf-8", "ignore")
    except Exception:
        return ""

def completer(l):
    u = l["site"] if l["site"].startswith("http") else "https://" + l["site"]
    if re.search(r"facebook|instagram|linkedin|twitter|tiktok", u):
        return
    for adresse in (u, urllib.parse.urljoin(u, "/contact")):
        texte = page(adresse)
        mails = [m for m in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", texte) if not re.search(r"\.(png|jpe?g|gif|webp|svg|js|css)$|sentry|wixpress|example|domain", m, re.I)]
        tel = re.search(r"""href=["']tel:([+\d ().-]{8,})""", texte)
        wa = re.search(r"(?:wa\.me/|whatsapp\.com/send/?\?phone=)\+?(\d{8,15})", texte)
        trouve = {"email": mails[0] if mails else "", "tel": tel.group(1) if tel else "", "wa": "https://wa.me/" + wa.group(1) if wa else ""}
        for k, v in trouve.items():
            if v and not l[k]:
                l[k] = v
                l["tags"][k + "_trouve_sur"] = adresse
        if l["email"]:
            break

with ThreadPoolExecutor(20) as ex:
    list(ex.map(completer, [l for l in lignes if l["site"] and not l["email"]][:1000]))
lignes.sort(key=lambda l: not (l["tel"] or l["email"]))
lignes = lignes[:20000]
slug = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", ville).encode("ascii", "ignore").decode().lower()).strip("-") or "ville"
os.makedirs("data", exist_ok=True)
json.dump(lignes, open(f"data/{slug}.json", "w"), ensure_ascii=False)
try:
    index = json.load(open("data/index.json"))
except FileNotFoundError:
    index = {}
index[slug] = f"{ville} ({len(lignes)})"
json.dump(index, open("data/index.json", "w"), ensure_ascii=False)
try:
    zones = json.load(open("data/zones.json"))
except FileNotFoundError:
    zones = {}
if lignes:
    zones[slug] = [min(l["lat"] for l in lignes), max(l["lat"] for l in lignes), min(l["lon"] for l in lignes), max(l["lon"] for l in lignes)]
json.dump(zones, open("data/zones.json", "w"))
os.remove("brut.geojson")
print(len(lignes), "lieux")
