import html, json, os, re, urllib.request, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

req = urllib.request.Request("https://weworkremotely.com/remote-jobs.rss", headers={"User-Agent": "v75eur-prospect"})
racine = ET.fromstring(urllib.request.urlopen(req, timeout=30).read())

def uniques(x):
    return list(dict.fromkeys(x))

offres = []
for i in racine.iter("item"):
    def champ(n):
        return (i.findtext(n) or "").strip()
    titre, url, date = champ("title"), champ("link"), champ("pubDate")
    if not (titre and url and date):
        continue
    brut = html.unescape(champ("description"))
    texte = re.sub(r"(?i)<br\s*/?>|</(p|li|div|h\d)>", "\n", brut)
    texte = html.unescape(re.sub(r"<[^>]+>", " ", texte))
    texte = re.sub(r"[ \t\xa0]+", " ", texte)
    texte = re.sub(r"\s*\n\s*", "\n", texte).strip()
    tels = re.findall(r"(?<![\w+])\+\d[\d ().-]{7,17}\d", texte) + re.findall(r'href="tel:([^"]+)"', brut)
    offres.append({
        "titre": titre, "url": url, "date": parsedate_to_datetime(date).isoformat(),
        "infos": " · ".join(x for x in (champ("category"), champ("type"), champ("region")) if x),
        "texte": texte,
        "emails": uniques(re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-zA-Z]{2,}", brut)),
        "tels": uniques(t.strip() for t in tels),
        "liens": uniques(re.findall(r'href="(https?://[^"]+)"', brut)),
    })
if not offres:
    raise SystemExit("Flux vide : ancien fichier conserve")
os.makedirs("data", exist_ok=True)
with open("data/wwr.json", "w", encoding="utf-8") as f:
    json.dump(offres, f, ensure_ascii=False)
print(len(offres), "offres")
