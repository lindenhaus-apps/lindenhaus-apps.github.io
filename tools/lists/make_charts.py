#!/usr/bin/env python3
"""
📈 The day's charts for every Lindenhaus Player at once (Nathan, 3 Dec 2026 – "die Charts einmal am Tag für alle (statische Datei),
mit Rückfall auf den heutigen Weg").

Until now every device built the Purr Meter and the Perch's charts by itself each day: Wikipedia's most-read list of its language
(two for English: what readers in the USA and the UK read), the list of a week before (for "purring louder"), and two or three big
questions to Wikidata – which of the 400 most-read articles are films, series or TV shows. The lists are cheap; the Wikidata
questions are slow and Wikidata asks apps to go easy on them. So this job asks once for everyone and puts the answers on the shelf,
one small file per language, each signed like the shelf's lists (ECDSA P-256 with LIST_SIGNING_KEY, `<lang>.sig` beside it).

The file holds only what the devices fetched themselves before – the lists as Wikimedia gives them and Wikidata's rows as they
come back – never a result of ours: each device still runs its own code on it (keys, kinds, rankings, what is in its box). So
the charts are the same as before, only quicker, and a device that finds no fresh file simply asks Wikimedia and Wikidata
itself, as before (app: shared/…/data/ChartPack.kt).

Usage: LIST_SIGNING_KEY=… python3 make_charts.py player/charts
"""
import base64, collections, datetime, json, os, sys, time, urllib.parse, urllib.request

# The languages of the app's countries and the big film countries (meterLanguages, Region.languageOf); others ask by themselves.
LANGS = ["en", "de", "fr", "es", "it", "pt", "nl", "pl", "sv", "da", "no", "fi", "tr", "ru", "uk", "ja", "ko", "zh", "ar", "hi",
         "el", "cs", "hu", "ro", "sr", "sq", "he", "id", "th", "vi", "bg", "hr"]
UA = "LindenhausPlayer-Charts/1.0 (https://lindenhaus-apps.github.io; build script)"
# The filter's version: a file made by an older rule is made again (2: titles with a colon stay – "Avatar: Fire and Ash")
RULE = 3   # 3: the Norwegian Wikipedia's names carry Wikidata's tag "nb", not "no"
ASK = 450          # the most-read articles asked of Wikidata (the app looks at its first 320)
BATCH = 160        # as the app asks: 160 titles per question

# ---- the same question the app asks (MediaTrends.kt: KINDS, the query) – change both together
TV_FILM = "wd:Q506240"
FILM = ["wd:Q11424", TV_FILM]
SERIES = ["wd:Q5398426", "wd:Q1259759", "wd:Q526877", "wd:Q581714"]
PARTS = ["wd:Q3464665", "wd:Q21191270"]
PROGRAM = "wd:Q15416"
KINDS = " ".join(FILM + SERIES + PARTS + [PROGRAM])


def get(url, accept="application/json", data=None, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept": accept})
            if data is not None:
                req.add_header("Content-Type", "application/x-www-form-urlencoded")
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(5 * (i + 1))
        except Exception:
            time.sleep(5 * (i + 1))
    raise RuntimeError("no answer")


def top_urls(lang, day):
    y, m, d = day[:4], day[4:6], day[6:]
    if lang == "en":
        return [f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top-per-country/{c}/mobile-web/{y}/{m}/{d}" for c in ("US", "GB")]
    return [f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top/{lang}.wikipedia.org/mobile-web/{y}/{m}/{d}"]


def namespaced(raw):
    """A namespace page ("Special:Search"), not an article – a title's colon has a space after it ("Dune: Part Two").
    The same rule as the app (Dashboard.kt, Trends.namespaced) – change both together."""
    i = raw.find(":")
    if i < 0:
        return False
    ns = raw[:i]
    return len(ns) < 12 and " " not in ns and raw[i + 1:i + 2] != " "


def items_of(doc, lang):
    """A list's entries as the app keeps them (Dashboard.kt read): no namespaces, only this language's Wikipedia."""
    out = []
    try:
        arts = doc["items"][0]["articles"]
    except Exception:
        return None
    for a in arts:
        raw = (a.get("article") or "").replace("_", " ")
        if not raw:
            continue
        if namespaced(raw):
            continue
        project = a.get("project")
        if project is not None and project != f"{lang}.wikipedia":
            continue
        views = a.get("views", a.get("views_ceil"))
        try:
            views = int(views)
        except Exception:
            continue
        out.append([raw, views])
    return out


def lists_of(lang, day):
    """Every list of [day] (None when one is not published yet)."""
    out = []
    for url in top_urls(lang, day):
        doc = get(url)
        if doc is None:
            return None
        items = items_of(doc, lang)
        if not items:
            return None
        out.append(items)
    return out


def articles(lists):
    """The app's article list (articleCache): one line per article, the lists' readers added up, most read first."""
    sums = collections.OrderedDict()
    for l in lists:
        for raw, views in l:
            if raw in ("Main Page", "Hauptseite", "-"):
                continue
            sums[raw] = sums.get(raw, 0) + views
    return [a for a, _ in sorted(sums.items(), key=lambda x: -x[1])]


def esc(s):
    return s.replace("\\", "\\\\").replace('"', '\\"')


def wikidata_tag(lang):
    """The language tag Wikidata gives a Wikipedia's page names (the Norwegian Wikipedia "no" is "nb") – as the app (MediaTrends.tag)."""
    return "nb" if lang == "no" else lang


def rows_for(lang, titles):
    """Wikidata's rows for [titles], exactly as the app asks (None when a question went unanswered)."""
    wiki = f"<https://{lang}.wikipedia.org/>"
    labels = "en" if lang == "en" else f"{lang},en"
    tag = wikidata_tag(lang)
    rows = []
    for i in range(0, len(titles), BATCH):
        batch = titles[i:i + BATCH]
        q = f"""SELECT ?t ?cls ?seriesLabel ?gl WHERE {{
  VALUES ?t {{ {" ".join('"' + esc(t) + '"@' + tag for t in batch)} }}
  ?a schema:name ?t ; schema:isPartOf {wiki} ; schema:about ?item .
  ?item wdt:P31/wdt:P279? ?cls .
  VALUES ?cls {{ {KINDS} }}
  OPTIONAL {{ ?item wdt:P179 ?series . }}
  OPTIONAL {{ ?item wdt:P136 ?g . ?g rdfs:label ?gl . FILTER(LANG(?gl) = "en") }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "{labels}". }}
}}"""
        try:
            doc = get("https://query.wikidata.org/sparql?format=json", "application/sparql-results+json",
                      ("query=" + urllib.parse.quote(q)).encode())
        except Exception:
            return None
        if doc is None:
            return None
        for b in doc.get("results", {}).get("bindings", []):
            rows.append({k: v.get("value", "") for k, v in b.items()})
        time.sleep(2)   # gently
    return rows


def day_back(n):
    return (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=n)).strftime("%Y%m%d")


def minus7(day):
    return (datetime.datetime.strptime(day, "%Y%m%d") - datetime.timedelta(days=7)).strftime("%Y%m%d")


def signer():
    key_text = os.environ.get("LIST_SIGNING_KEY", "").strip()
    if not key_text:
        return None
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    data = key_text.encode()
    try:
        key = serialization.load_pem_private_key(data, password=None)
    except Exception:
        key = serialization.load_ssh_private_key(data, password=None)
    return lambda b: base64.b64encode(key.sign(b, ec.ECDSA(hashes.SHA256()))).decode() + "\n"


def main(folder):
    sign = signer()
    if sign is None:
        print("::error::the secret LIST_SIGNING_KEY is missing – no charts (the apps ask by themselves)")
        return 1
    os.makedirs(folder, exist_ok=True)
    made = 0
    for lang in LANGS:
        path = os.path.join(folder, f"{lang}.json")
        try:
            have = json.load(open(path))
        except Exception:
            have = {}
        # yesterday's list, or the newest Wikimedia has (up to a week back) – as the app looks
        day, lists = None, None
        for back in range(1, 8):
            d = day_back(back)
            if have.get("day") == d and have.get("rows") is not None and have.get("rule") == RULE:
                day = d
                break
            try:
                lists = lists_of(lang, d)
            except Exception:
                lists = None
            if lists:
                day = d
                break
        if day is None or lists is None:
            print(f"{lang}: {'up to date (' + have.get('day', '') + ')' if day else 'no list published'}")
            continue
        week_day = minus7(day)
        try:
            week = lists_of(lang, week_day)
        except Exception:
            week = None
        asked = articles(lists)[:ASK]
        rows = rows_for(lang, asked)
        if rows is None and have.get("day") == day:
            print(f"{lang}: Wikidata did not answer – kept the file")
            continue
        doc = {"v": 1, "rule": RULE, "lang": lang, "day": day, "lists": lists, "weekDay": week_day if week else "", "week": week or [],
               "asked": asked, "rows": rows,
               "made": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        raw = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        open(path, "wb").write(raw)
        open(os.path.join(folder, f"{lang}.sig"), "w").write(sign(raw))
        made += 1
        print(f"{lang}: {day} – {sum(len(l) for l in lists)} entries, {len(rows or [])} Wikidata rows{'' if rows is not None else ' (Wikidata silent: the app asks itself)'}, {len(raw) // 1024} KB")
    print(f"{made} language(s) new")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "player/charts"))
