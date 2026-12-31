import datetime as dt, hashlib, html, json, os, re, time, urllib.parse, urllib.request

TOPIC = os.environ["NTFY_TOPIC"]
maintenant = dt.datetime.now(dt.timezone.utc)

def lire(url, jeton=False):
    req = urllib.request.Request(url, headers={"User-Agent": "v75eur-prospect"})
    if jeton and os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    return json.load(urllib.request.urlopen(req, timeout=30))

def net(x):
    return html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?i)<br\s*/?>|</p>|<p>", "\n", x or ""))).strip()

def q(x):
    return urllib.parse.quote(x)

besoin = re.compile(r"(need|looking for|hiring|seeking|cherche|recherche|besoin|recrute)[^.!?\n]{0,60}(developer|développeur|developpeur|web ?site|site web|application|\bapp\b|\bbot\b|freelance|webmaster)", re.I)
offre = re.compile(r"seeking work|available for (hire|work|freelance)|i(’|'| a)m an? [^.\n]{0,30}(developer|designer|freelancer)|je suis (un |une )?(développeur|freelance)|my services|mes services|for hire|hire me|open to work|à votre service|je propose", re.I)
items = []
details = {}
# Mots-cles : ajoute les tiens ici, separes par |
MOTS = re.compile(r"\bbots?\b|telegram|chatbot|\bsites?\b|web ?site|web ?app|wordpress|e-?commerce|landing page|\bapk\b|android|mobile app|application|\.exe\b|desktop|logiciel|gestion|management (system|software|app)|automat|\bmt[45]\b|\bmql ?[45]?\b|meta ?trader|expert advisor|trading|trader|forex|tradingview|pine ?script|deriv|binance|\bpython\b|scrap(er|ing)|\brobots?\b", re.I)

def ajouter(source, titre, url, date, filtrer=False):
    if filtrer and (not besoin.search(titre) or offre.search(titre)):
        return
    d = dt.datetime.fromisoformat(date.replace("Z", "+00:00"))
    details.setdefault(url, titre)
    items.append((d.astimezone(dt.timezone.utc).isoformat(), source, " ".join(titre.split())[:90], url))

def fichiers():
    with open("data/wwr.json", encoding="utf-8") as f:
        for o in json.load(f):
            details[o["url"]] = o.get("infos", "") + "\n" + o.get("texte", "")
            ajouter("WWR", o["titre"], o["url"], o["date"])
    with open("data/sources.json", encoding="utf-8") as f:
        for nom, bloc in json.load(f).items():
            for o in bloc["offres"]:
                details[o["url"]] = o.get("infos", "") + "\n" + o.get("texte", "")
                ajouter(nom, o["titre"] + (" | " + o["infos"] if nom == "freelancer" else ""), o["url"], o["date"])

def hn():
    for x in lire("https://hn.algolia.com/api/v1/search_by_date?query=%22seeking%20freelancer%22&tags=comment&hitsPerPage=100")["hits"]:
        t = net(x.get("comment_text"))
        if re.match(r"\W*seeking\s+freelancers?\b", t, re.I):
            ajouter("HN freelance", t, "https://news.ycombinator.com/item?id=" + x["objectID"], x["created_at"])
    for mot in ("need a website", "looking for a developer"):
        for x in lire("https://hn.algolia.com/api/v1/search_by_date?tags=(comment,story)&hitsPerPage=50&query=" + q(f'"{mot}"'))["hits"]:
            ajouter("Hacker News", net((x.get("title") or "") + "\n" + (x.get("comment_text") or x.get("story_text") or "")), "https://news.ycombinator.com/item?id=" + x["objectID"], x["created_at"], True)

def bluesky():
    for mot in ("cherche un développeur", "besoin d'un site web", "need a website", "looking for a developer"):
        for x in lire("https://api.bsky.app/xrpc/app.bsky.feed.searchPosts?sort=latest&limit=50&q=" + q(f'"{mot}"'))["posts"]:
            ajouter("Bluesky", x["record"]["text"], "https://bsky.app/profile/" + x["author"]["handle"] + "/post/" + x["uri"].split("/")[-1], x["record"]["createdAt"], True)

def mastodon():
    for tag in ("hiring", "freelance", "developpeur", "recrutement", "website"):
        for x in lire(f"https://mastodon.social/api/v1/timelines/tag/{tag}?limit=40"):
            ajouter("Mastodon", net(x["content"]), x["url"], x["created_at"], True)

def github():
    base = "https://api.github.com/search/issues?sort=created&order=desc&per_page=30&q="
    for mot in ('"need a website"', '"looking for a developer"'):
        for i in lire(base + q(mot + " is:issue is:open"), True)["items"]:
            ajouter("GitHub", i["title"] + " " + (i.get("body") or ""), i["html_url"], i["created_at"], True)
    for genre in ("label:bounty", 'label:"help wanted"'):
        for i in lire(base + q("website is:issue is:open no:assignee " + genre), True)["items"]:
            ajouter("GitHub " + ("prime" if "bounty" in genre else "aide"), i["title"], i["html_url"], i["created_at"])

for source in (fichiers, hn, bluesky, mastodon, github):
    try:
        source()
    except Exception as e:
        print("ECHEC", source.__name__, e)

try:
    with open("data/ntfy.json", encoding="utf-8") as f:
        etat = json.load(f)
    premier = False
except OSError:
    etat = {"vus": [], "attente": [], "jour": "", "n": 0}
    premier = True

def lieu(t):
    zone = r"((?-i:USA|US|EU|UK)|united states|north america|europe|united kingdom|canada|latam|latin america|asia|india)"
    if re.search(rf"\b{zone}[ -](only|based)\b|must (be )?(based|located|reside|live|living) in|on[- ]?site\b|\bhybrid\b", t, re.I):
        return "📍 Lieu exigé : "
    if re.search(r"anywhere in the world|worldwide|work from anywhere", t, re.I):
        return "🌍 Ouvert partout : "
    return ""

vus = set(etat["vus"])
limite = (maintenant - dt.timedelta(days=3)).isoformat()
for date, source, titre, url in items:
    h = hashlib.sha1(url.encode()).hexdigest()[:16]
    if h in vus:
        continue
    vus.add(h)
    etat["vus"].append(h)
    if not premier and date >= limite:
        texte = " ".join(details.get(url, "").split())
        titre = lieu(titre + ' ' + texte) + titre
        prio = bool(MOTS.search(titre + " " + texte[:400]))
        etat["attente"].append([date, f"[{source}] {titre}\n{url}", texte[:3000 if prio else 300], prio])
etat["attente"] = sorted(etat["attente"], reverse=True)[:1000]
etat["vus"] = etat["vus"][-30000:]

def joli(t):
    for ancien, nouveau in (("[freelancer]", "💼 Freelancer ·"), ("[HN freelance]", "🧑‍💻 Hacker News ·"), ("[WWR]", "🌐 We Work Remotely ·"),
                            ("[remoteok]", "🏠 Remote OK ·"), ("[jobicy]", "📌 Jobicy ·"), ("[primes]", "💰 Prime GitHub ·"), ("[GitHub prime]", "💰 Prime GitHub ·"),
                            ("Langue d'origine :", "🗣️ Langue d'origine :"), ("\nEN FRANÇAIS\n", "\n━━━━━━━━━━\n🇫🇷 EN FRANÇAIS\n"),
                            ("\nORIGINAL\n", "\n━━━━━━━━━━\n🌍 ORIGINAL\n"), ("\nhttps://", "\n🔗 https://")):
        t = t.replace(ancien, nouveau)
    return "🔗 " + t if t.startswith("https://") else t

def envoyer(titre, message, lien=None):
    d = {"topic": TOPIC, "title": joli(titre), "message": joli(message).encode()[:4000].decode("utf-8", "ignore")}
    if lien:
        d["click"] = lien
        d["actions"] = [{"action": "view", "label": "Voir l’offre", "url": lien}]
    urllib.request.urlopen(urllib.request.Request("https://ntfy.sh/", json.dumps(d).encode(), {"Content-Type": "application/json"}), timeout=30)

# seulement les sources payees ; les messages et aides benevoles sont retires
PAYES = ("[freelancer]", "[HN freelance]", "[WWR]", "[remoteok]", "[jobicy]", "[primes]", "[GitHub prime]")
etat["attente"] = [e for e in etat["attente"] if e[1].startswith(PAYES)]

jour = maintenant.date().isoformat()
if etat["jour"] != jour:
    etat["jour"], etat["n"] = jour, 0
# ntfy.sh gratuit : on reste sous 250 messages par jour, repartis sur la journee
permis = min(240, 40 + int(200 * (maintenant.hour * 60 + maintenant.minute) / 1440)) - etat["n"]
def fr(t):
    # decoupe en petits morceaux ; une erreur laisse l'annonce en file d'attente
    morceaux, courant = [], ""
    for mot in re.findall(r"\S{1,200}\s*", t):
        if len(courant) + len(mot) > 800:
            morceaux.append(courant)
            courant = ""
        courant += mot
    morceaux.append(courant)
    resultat = []
    for m in filter(str.strip, morceaux):
        for essai in range(3):
            try:
                req = urllib.request.Request("https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=fr&dt=t",
                                             urllib.parse.urlencode({"q": m}).encode(), {"User-Agent": "Mozilla/5.0"})
                r = json.load(urllib.request.urlopen(req, timeout=20))
                resultat.append("".join(x[0] for x in r[0] if x[0]))
                break
            except Exception:
                if essai == 2:
                    raise RuntimeError("traduction impossible, annonce gardee en attente")
                time.sleep(3)
    return " ".join(resultat)

SUSPECT = re.compile(r"(contact|message|reach|dm|text|write)( me| us)? (on|via|at) (telegram|whats ?app)|(telegram|whats ?app) ?(:|@|\+\d)|(registration|joining|application|processing|training) fee|(deposit|investment) (is )?required|pay to (apply|join|start)|data entry|typing (job|work)|no experience (is )?(needed|required)|earn .{0,25}(per|a) day|easy money|guaranteed (profit|income|return)|gift ?cards?|seed phrase|private key|verification code|frais d.inscription|saisie de donn", re.I)

def langue(t):
    noms = {"en": "anglais", "fr": "français", "es": "espagnol", "de": "allemand", "pt": "portugais", "it": "italien", "nl": "néerlandais", "ar": "arabe"}
    try:
        u = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=fr&dt=t&q=" + q(t[:300])
        r = lire(u)
        return noms.get(r[2], r[2]) if len(r) > 2 else "inconnue"
    except Exception:
        return "inconnue"

def lire_entree(e):
    titre, lien = e[1].split("\n", 1)
    texte = e[2] if len(e) > 2 else ""
    prio = e[3] if len(e) > 3 else len(e) == 3
    source, _, nom = titre.partition("] ")
    alerte = "⚠️ À vérifier " if SUSPECT.search(nom + " " + texte) else ""
    return alerte + source + "]", nom, lien, texte, prio

try:
    if premier:
        envoyer("Alertes activees", f"{len(vus)} annonces existantes ignorees.")
    # jusqu'a 3 annonces detaillees (mes mots-cles) par passage
    for e in [x for x in etat["attente"] if lire_entree(x)[4]][:max(0, min(3, permis - 1))]:
        source, nom, lien, texte, _ = lire_entree(e)
        titre, reste, parties = f"{source} {fr(nom)}"[:150], fr(texte), []
        parle = langue(texte or nom)
        if parle == "français":
            reste = f"Langue d'origine : français\n\n{texte}"
        else:
            reste = f"Langue d'origine : {parle}\n\nEN FRANÇAIS\n{reste}\n\nORIGINAL\n{nom}\n{texte}"
        while len(reste.encode()) > 3500:
            bout = reste.encode()[:3500].decode("utf-8", "ignore").rsplit(" ", 1)[0]
            parties.append(bout)
            reste = reste[len(bout):].strip()
        parties.append(reste)
        for i, partie in enumerate(parties):
            suite = f" ({i + 1}/{len(parties)})" if len(parties) > 1 else ""
            envoyer(titre + suite, f"{lien}\n\n{partie}", lien)
        etat["n"] += len(parties) - 1
        etat["attente"].remove(e)
        etat["n"] += 1
        permis -= 1
    # les autres : groupees, avec un extrait en francais
    if permis > 0:
        lot, pris, taille = [], [], 0
        for e in etat["attente"]:
            if len(pris) == 8:
                break
            source, nom, lien, texte, _ = lire_entree(e)
            morceau = f"{source} {fr(nom)}\nLangue d'origine : {langue(texte or nom)}\n{fr(texte[:200])}\n{lien}"
            t = len(morceau.encode()) + 2
            if taille + t > 3800:
                break
            lot.append(morceau)
            pris.append(e)
            taille += t
        if lot:
            envoyer(f"{len(lot)} nouvelle(s) annonce(s)", "\n\n".join(lot))
            for e in pris:
                etat["attente"].remove(e)
            etat["n"] += 1
except Exception as e:
    print("ECHEC ntfy", e)
    if premier:
        raise SystemExit(1)
print("lues", len(items), "en attente", len(etat["attente"]), "messages du jour", etat["n"])
with open("data/ntfy.json", "w", encoding="utf-8") as f:
    json.dump(etat, f, ensure_ascii=False)
