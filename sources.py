import datetime as dt, html, json, os, re, time, urllib.parse, urllib.request

def lire(url):
    req = urllib.request.Request(url, headers={"User-Agent": "v75eur-prospect"})
    return json.load(urllib.request.urlopen(req, timeout=30))

def texte(x):
    x = re.sub(r"(?i)<br\s*/?>|</(p|li|div|h\d)>", "\n", x or "")
    return re.sub(r"\n\s*\n+", "\n", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()[:3000]

def date(x):
    d = dt.datetime.fromisoformat(x.replace("Z", "+00:00"))
    return (d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)).isoformat()

def prix(a, b, monnaie):
    v = " - ".join(f"{n:,.0f}".replace(",", " ") for n in (a, b) if isinstance(n, (int, float)) and n)
    return f"{v} {monnaie}" if v else ""

def freelancer():
    d = lire("https://www.freelancer.com/api/projects/0.1/projects/active/?limit=100&full_description=true&sort_field=time_submitted")
    for p in d["result"]["projects"]:
        b = p.get("budget") or {}
        montant = prix(b.get("minimum"), b.get("maximum"), (p.get("currency") or {}).get("code", ""))
        offres = (p.get("bid_stats") or {}).get("bid_count", 0)
        yield {"titre": p["title"], "url": "https://www.freelancer.com/projects/" + p["seo_url"],
               "date": dt.datetime.fromtimestamp(p["time_submitted"], dt.timezone.utc).isoformat(),
               "infos": " · ".join(x for x in (montant, "à l'heure" if p.get("type") == "hourly" else "prix fixe", f"{offres} offre(s) déjà") if x),
               "texte": texte(p.get("description") or p.get("preview_description"))}

def remoteok():
    for j in lire("https://remoteok.com/api"):
        if j.get("position") and j.get("url"):
            yield {"titre": f'{j.get("company", "")}: {j["position"]}', "url": j["url"], "date": date(j["date"]),
                   "infos": prix(j.get("salary_min"), j.get("salary_max"), "USD/an"), "texte": texte(j.get("description"))}

def jobicy():
    for j in lire("https://jobicy.com/api/v2/remote-jobs?count=50")["jobs"]:
        montant = prix(j.get("salaryMin") or j.get("annualSalaryMin"), j.get("salaryMax") or j.get("annualSalaryMax"), j.get("salaryCurrency", ""))
        genre = j.get("jobType") or ""
        yield {"titre": html.unescape(f'{j.get("companyName", "")}: {j["jobTitle"]}'), "url": j["url"], "date": date(j["pubDate"]),
               "infos": " · ".join(x for x in (", ".join(genre) if isinstance(genre, list) else genre, montant) if x),
               "texte": texte(j.get("jobDescription"))}

def primes():
    q = urllib.parse.quote('label:"\U0001F48E Bounty",bounty state:open type:issue')
    req = urllib.request.Request("https://api.github.com/search/issues?sort=created&order=desc&per_page=50&q=" + q, headers={"User-Agent": "v75eur-prospect"})
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    for i in json.load(urllib.request.urlopen(req, timeout=30))["items"]:
        montants = [l["name"] for l in i["labels"] if "$" in l["name"]]
        yield {"titre": i["repository_url"].split("/repos/")[1] + " : " + i["title"], "url": i["html_url"], "date": date(i["created_at"]),
               "infos": " · ".join(montants + [f'{i["comments"]} commentaire(s)']), "texte": texte(i.get("body"))}

try:
    with open("data/sources.json", encoding="utf-8") as f:
        tout = json.load(f)
except (OSError, ValueError):
    tout = {}
reussites = 0
for nom, source in (("freelancer", freelancer), ("remoteok", remoteok), ("jobicy", jobicy), ("primes", primes)):
    ancien = tout.get(nom, {})
    # Jobicy demande de ne pas interroger son API plus d'une fois par heure
    if nom == "jobicy" and os.environ.get("SANS_JOBICY"):
        continue
    if nom == "jobicy" and time.time() - ancien.get("lu", 0) < 3600:
        continue
    try:
        offres = list(source())
        if not offres:
            raise ValueError("liste vide")
        tout[nom] = {"lu": time.time(), "offres": offres}
        reussites += 1
        print(nom, len(offres))
    except Exception as e:
        print("ECHEC", nom, e)
os.makedirs("data", exist_ok=True)
with open("data/sources.json", "w", encoding="utf-8") as f:
    json.dump(tout, f, ensure_ascii=False)
if not reussites:
    raise SystemExit("Aucune source lue")
