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
os.remove("brut.geojson")
print(len(lignes), "lieux")
