#!/usr/bin/env python3
"""
📚 Top Paws – the book charts of Lindenhaus Family's reading corner, once a day for everyone (Nathan, 15 Dec 2026: "are there any book
charts or something online? this must be for the country the persons live in and maybe an international, like europe wide, us wide,
worldwide?").

Official bestseller lists are licensed in most countries, so this is the other honest measure, the one the player's charts already use:
what people **read about** on Wikipedia. Books are rarely among a whole country's thousand most-read articles of a day (the first version
asked only those, and a country found four books), so it works in two steps:
  1. **Which books** – every book that stood among a language's most-read articles in the last six months (monthly lists) or the last two
     weeks (daily lists), plus the well-known books of that language (Wikidata: a book with articles in 40 or more Wikipedias); kept to
     books by asking Wikidata (novels, literary works, book series, comics and manga; no scriptures) – remembered between runs.
  2. **How much they are read now** – each of them, its readers of the last seven days on phones (Wikimedia's per-article counts;
     computers bring the bots).
A country's chart is its languages' readers (Germany, Austria and Switzerland's German side read the same German Wikipedia) plus, five
times weighted, what stood among that very country's own most-read lists this week – so a country keeps its own colour. EU sums the
European languages, WORLD all of them. One small file per scope in family/books/. Each book: its Wikidata id, its names in the app's
languages, author, year, a cover (Open Library through Wikidata's Open Library id, else Google Books), the readers, yesterday's place
(the trend), and whether it is a children's or young adult book (a child's seat shows only those). Nothing about anybody comes here;
the public project's builds cost nothing.

This is a script of its own beside the player's make_charts.py – the player's chart job is not touched.

Usage: python3 make_book_charts.py family/books [cache-dir]
"""
import collections, datetime, json, os, re, sys, time, urllib.parse, urllib.request

UA = "LindenhausFamily-BookCharts/1.0 (https://lindenhaus.app; build script)"
# Countries with their own Wikipedia languages (English is read everywhere and counts too). Europe = EUROPE.
COUNTRIES = {
    "US": ["en"], "GB": ["en"], "CA": ["en", "fr"], "AU": ["en"], "NZ": ["en"], "IE": ["en"], "ZA": ["en"], "IN": ["en", "hi"],
    "DE": ["de"], "AT": ["de"], "CH": ["de", "fr", "it"], "FR": ["fr"], "BE": ["fr", "nl"], "LU": ["fr", "de"], "NL": ["nl"],
    "ES": ["es"], "PT": ["pt"], "IT": ["it"], "PL": ["pl"], "CZ": ["cs"], "SK": ["sk"], "HU": ["hu"], "RO": ["ro"], "BG": ["bg"],
    "GR": ["el"], "HR": ["hr"], "SI": ["sl"], "RS": ["sr"], "SE": ["sv"], "NO": ["no"], "DK": ["da"], "FI": ["fi"], "EE": ["et"],
    "LV": ["lv"], "LT": ["lt"], "UA": ["uk"], "TR": ["tr"], "IL": ["he"],
    "MX": ["es"], "AR": ["es"], "CO": ["es"], "CL": ["es"], "BR": ["pt"],
    "JP": ["ja"], "KR": ["ko"], "TW": ["zh"], "PH": ["en"], "ID": ["id"], "SG": ["en"], "MY": ["en", "ms"],
}
EUROPE = {"GB", "IE", "DE", "AT", "CH", "FR", "BE", "LU", "NL", "ES", "PT", "IT", "PL", "CZ", "SK", "HU", "RO", "BG", "GR", "HR",
          "SI", "RS", "SE", "NO", "DK", "FI", "EE", "LV", "LT", "UA"}
# The app's languages and the countries' languages: the names each book carries
NAME_LANGS = sorted({l for ls in COUNTRIES.values() for l in ls} | {"en", "de"})
DAYS = 7
TOP = 20
BATCH = 200
# The languages whose readers are counted (every country's language above, the big ones first – each is one list of candidates)
COUNT_LANGS = ["en", "de", "fr", "es", "it", "pt", "nl", "pl", "sv", "da", "no", "fi", "cs", "hu", "ro", "el", "tr", "uk", "ja", "ko",
               "zh", "he", "id", "sk", "bg", "hr", "sl", "sr", "et", "lv", "lt", "hi", "ms"]
EUROPE_LANGS = {"de", "fr", "es", "it", "pt", "nl", "pl", "sv", "da", "no", "fi", "cs", "hu", "ro", "el", "uk", "sk", "bg", "hr", "sl",
                "sr", "et", "lv", "lt"}
MONTHS = 6          # monthly most-read lists that name candidates
RECENT = 7          # daily most-read lists that name candidates (their first 500)
PER_LIST = 1000     # (the lists' own length)
FAMOUS = 40         # a book in this many Wikipedias is a candidate in each of them
# ⏱ A run always ends in time and keeps what it learned (15 Dec 2026: the first run, with nothing remembered, asked Wikidata about
# ~200,000 titles and ran into the job's limit, and a cut-off job saves nothing). Asking stops at ASK_MIN, counting at COUNT_MIN
# (minutes after the start); what was not asked is asked by the next run, the big languages come first, so each day fills the gaps.
START = time.time()
# The second run (15 Dec) showed the order matters as much as the limits: counting ran to 123 min, the countries took the rest, and
# the facts (names, films) got no minute at all. So each step has its own slot: asking until 60, counting until 90, the countries'
# own lists until 105, the facts (best-placed books first) until 145, the covers until 155 – the job's limit is 170.
ASK_MIN = float(os.environ.get("BOOK_ASK_MIN", "60"))
COUNT_MIN = float(os.environ.get("BOOK_COUNT_MIN", "90"))
COUNTRY_MIN = float(os.environ.get("BOOK_COUNTRY_MIN", "105"))
FACTS_MIN = float(os.environ.get("BOOK_FACTS_MIN", "145"))
END_MIN = float(os.environ.get("BOOK_END_MIN", "155"))


def minutes():
    return (time.time() - START) / 60
# Books: literary work, written work, novel, book, book series, novel series, comics, comic book series, graphic novel, manga, light novel
BOOKS = "wd:Q7725634 wd:Q47461344 wd:Q8261 wd:Q571 wd:Q277759 wd:Q1667921 wd:Q1004 wd:Q14406742 wd:Q725377 wd:Q21198342 wd:Q747381"
# Never in the charts: scriptures and religious texts, texts that are themselves history's crimes, songs and music (a carol is no book)
# Surely a book: the classes above without "written work" – a book that is only a written work and has no author is left out
# (16 Dec 2026: the QR code, Netflix, a constitution, a newspaper and a video extension stood in the lists as "written works")
SURE = " ".join(c for c in BOOKS.split() if c != "wd:Q47461344")
NOT = "wd:Q179461 wd:Q1640824 wd:Q9174 wd:Q7366 wd:Q2188189 wd:Q105543609"
NOT_TITLES = re.compile(r"(?i)^(mein kampf|bible|bibel|quran|koran|torah|tora)\b")
# Children's and young adult literature (genre): the only ones on a child's seat
KIDS = {"Q131539", "Q1233720", "Q8275050", "Q4167836"}
# The facts' version: a book whose facts were asked with an older version is asked again (2: "mul" names, songs two steps up;
# 3: only sure books, the films of a series' parts and film series)
FACTS_V = 3


def get(url, accept="application/json", data=None, tries=3, raw=False):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept": accept})
            if data is not None:
                req.add_header("Content-Type", "application/x-www-form-urlencoded")
            with urllib.request.urlopen(req, timeout=90) as r:
                body = r.read()
                return body if raw else json.loads(body.decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return None
            time.sleep(4 * (i + 1))
        except Exception:
            time.sleep(4 * (i + 1))
    return None


def namespaced(raw):
    """A namespace page ("Special:Search"), not an article – a title's colon has a space after it (the player's rule)."""
    i = raw.find(":")
    if i < 0:
        return False
    ns = raw[:i]
    return len(ns) < 12 and " " not in ns and raw[i + 1:i + 2] != " "


def tag(lang):
    return "nb" if lang == "no" else lang


def esc(s):
    return s.replace("\\", "\\\\").replace('"', '\\"')


QLEVER_PREFIXES = """PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
PREFIX wikibase: <http://wikiba.se/ontology#>
"""


def sparql(q, tries=3, qlever=False):
    """Wikidata's own query service; [qlever]: the University of Freiburg's QLever copy of Wikidata (weekly, very fast on questions
    over all items – the famous books' classes, which Wikidata's own service never answered on 15 Dec 2026)."""
    if qlever:
        doc = get("https://qlever.cs.uni-freiburg.de/api/wikidata?" + urllib.parse.urlencode({"query": QLEVER_PREFIXES + q}),
                  accept="application/sparql-results+json", tries=tries)
    else:
        doc = get("https://query.wikidata.org/sparql", accept="application/sparql-results+json",
                  data=urllib.parse.urlencode({"query": q}).encode("utf-8"), tries=tries)
    if doc is None:
        return None
    return [{k: v.get("value", "") for k, v in b.items()} for b in doc.get("results", {}).get("bindings", [])]


def days_back(n):
    today = datetime.datetime.utcnow().date()
    return [today - datetime.timedelta(days=d) for d in range(1, n + 1)]


def week_of(country, days, langs):
    """Readers per (language, article) in [country] over [days] – phones only, the country's languages and English."""
    views = collections.Counter()
    for d in days:
        url = f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top-per-country/{country}/mobile-web/{d:%Y}/{d:%m}/{d:%d}"
        doc = get(url)
        try:
            arts = doc["items"][0]["articles"]
        except Exception:
            continue
        for a in arts:
            proj = a.get("project", "")
            if not proj.endswith(".wikipedia"):
                continue
            lang = proj.split(".")[0]
            if lang not in langs:
                continue
            title = (a.get("article") or "").replace("_", " ")
            if not title or title in ("Main Page", "-") or namespaced(title):
                continue
            v = a.get("views_ceil") or a.get("views") or 0
            try:
                views[(lang, title)] += int(v)
            except Exception:
                pass
        time.sleep(0.2)
    return views


def classify(pairs, cache):
    """Which (language, article) are books – Wikidata's answer, kept in [cache] between runs (None: not a book)."""
    todo = collections.defaultdict(list)
    for lang, title in pairs:
        if f"{lang}|{title}" not in cache:
            todo[lang].append(title)
    for lang, titles in todo.items():
        for i in range(0, len(titles), BATCH):
            if minutes() > ASK_MIN:
                break             # (time's up – the rest is asked by the next run)
            batch = titles[i:i + BATCH]
            q = f"""
                SELECT ?t ?item WHERE {{
                  VALUES ?t {{ {" ".join('"' + esc(t) + '"@' + tag(lang) for t in batch)} }}
                  ?a schema:name ?t ; schema:isPartOf <https://{lang}.wikipedia.org/> ; schema:about ?item .
                  ?item wdt:P31/wdt:P279? ?cls . VALUES ?cls {{ {BOOKS} }}
                  FILTER NOT EXISTS {{ ?item wdt:P31/wdt:P279? ?bad . VALUES ?bad {{ {NOT} }} }}
                }}"""
            rows = sparql(q)
            if rows is None:
                continue          # (not asked this time – next run)
            found = {r["t"]: r["item"].rsplit("/", 1)[-1] for r in rows if r.get("t") and r.get("item")}
            for t in batch:
                cache[f"{lang}|{t}"] = found.get(t)
            time.sleep(0.3)
    return {p: cache.get(f"{p[0]}|{p[1]}") for p in pairs}


# 🎬 what counts as "the film": films and series (Wikidata P31) – the book's adaptations (P144 on the film) and, the other way
# round, the film a book was written after (P144 on the book: novelisations)
FILM_KINDS = {"Q11424": "film", "Q202866": "film", "Q29168811": "film", "Q506240": "film", "Q24862": "film", "Q24856": "film",
              "Q5398426": "series", "Q1259759": "series", "Q581714": "series", "Q117467246": "series"}


def films_of(batch, got):
    """Each book's films (at most three): the film it was written after first, then its adaptations, newest first.
    Two plain questions (the adaptations: P144 on the film; the film a book was written after: P144 on the book) – one question
    with a UNION gave nothing in the second run (15 Dec 2026), and a failure now stands in the log."""
    items = " ".join("wd:" + x for x in batch)
    kinds = " ".join("wd:" + k for k in FILM_KINDS)
    rows = []
    for way, link in (("of", "?film wdt:P144 ?item ."), ("from", "?item wdt:P144 ?film ."),
                      ("part", "?item wdt:P527 ?part . ?film wdt:P144 ?part .")):
        q = f"""
            SELECT ?item ?film ?t ?date ?n WHERE {{
              VALUES ?item {{ {items} }}
              {link}
              ?film wdt:P31 ?t . VALUES ?t {{ {kinds} }}
              OPTIONAL {{ ?film wdt:P577 ?date . }}
              OPTIONAL {{ ?film wikibase:sitelinks ?n . }}
            }}"""
        part = sparql(q, tries=2)
        if part is None and way == "part":
            part = []             # (a series' parts are a bonus – the book's own films stand without them)
        elif part is None:
            print(f"  films ({way}): Wikidata did not answer – asked again next run", flush=True)
            return False
        for r in part:
            r["dir"] = way
        rows += part
    found = {}
    for r in rows:
        qid = r["item"].rsplit("/", 1)[-1]
        fid = r["film"].rsplit("/", 1)[-1]
        if qid not in got:
            continue
        f = found.setdefault(qid, {}).setdefault(fid, {"id": fid, "kind": FILM_KINDS.get(r["t"].rsplit("/", 1)[-1], "film"),
                                                         "year": 0, "from": r.get("dir") == "from", "names": {}, "n": 0})
        if str(r.get("n", "")).isdigit():
            f["n"] = max(f["n"], int(r["n"]))
        d = r.get("date", "")
        if d[:4].isdigit():
            y = int(d[:4])
            f["year"] = y if not f["year"] else min(f["year"], y)
    # the film the book came from first, then the adaptations people know (in the most Wikipedias – Pride and Prejudice 2005
    # before Fire Island, the Harry Potter series before a fan film), newest first among equals; one with an article in fewer
    # than two Wikipedias (a fan film, a loose take) or in less than a sixth of the best one's (a fan film beside the Harry
    # Potter films) is left out
    def pick(fs):
        fs = sorted(fs.values(), key=lambda x: (not x["from"], -x["n"], -x["year"]))
        best = max([x["n"] for x in fs if not x["from"]] or [0])
        return [x for x in fs if x["from"] or x["n"] >= max(2, best // 6)][:3]
    picked = {qid: pick(fs) for qid, fs in found.items()}
    ids = sorted({x["id"] for fs in picked.values() for x in fs})
    if ids:
        q2 = f"""
            SELECT ?film ?lab (LANG(?lab) AS ?l) WHERE {{
              VALUES ?film {{ {" ".join("wd:" + x for x in ids)} }}
              ?film rdfs:label ?lab . FILTER(LANG(?lab) IN ({", ".join('"' + tag(l) + '"' for l in NAME_LANGS + ["mul"])}))
            }}"""
        names = {}
        for r in sparql(q2) or []:
            l = "no" if r.get("l") == "nb" else r.get("l", "")
            names.setdefault(r["film"].rsplit("/", 1)[-1], {})[l] = r["lab"]
        for fs in picked.values():
            for x in fs:
                x["names"] = names.get(x["id"], {})
    for qid in got:
        got[qid]["films"] = [{k: v for k, v in x.items() if k != "n"} for x in picked.get(qid, []) if x["names"]]
    return True


def facts(qids, cache):
    """Names, author, year, kids' book, Open Library id – for the books that made a chart (kept between runs for a week)."""
    now = time.time()
    todo = [q for q in qids if not cache.get(q) or now - cache[q].get("at", 0) > 7 * 86400 or cache[q].get("fv") != FACTS_V]
    asked = 0
    for i in range(0, len(todo), 60):
        if minutes() > FACTS_MIN:
            print(f"facts: time's up after {asked} of {len(todo)} – the rest next run", flush=True)
            break                 # (the rest next run)
        batch = todo[i:i + 60]
        q = f"""
            SELECT ?item ?author ?date ?genre ?ol ?bad WHERE {{
              VALUES ?item {{ {" ".join("wd:" + x for x in batch)} }}
              OPTIONAL {{ ?item wdt:P31/wdt:P279?/wdt:P279? ?bad . VALUES ?bad {{ {NOT} }} }}
              OPTIONAL {{ ?item wdt:P50 ?a . ?a rdfs:label ?author . FILTER(LANG(?author) IN ("en", "mul")) }}
              OPTIONAL {{ ?item wdt:P577 ?date . }}
              OPTIONAL {{ ?item wdt:P136 ?genre . }}
              OPTIONAL {{ ?item wdt:P648 ?ol . }}
            }}"""
        rows = sparql(q)
        if rows is None:
            continue
        got = {}
        for r in rows:
            qid = r["item"].rsplit("/", 1)[-1]
            f = got.setdefault(qid, {"names": {}, "authors": [], "year": 0, "kids": False, "ol": "", "at": now, "fv": FACTS_V})
            if r.get("bad"):
                f["bad"] = True
            a = r.get("author")
            if a and a not in f["authors"]:
                f["authors"].append(a)
            d = r.get("date", "")
            if d[:4].isdigit():
                y = int(d[:4])
                f["year"] = y if not f["year"] else min(f["year"], y)
            g = r.get("genre", "").rsplit("/", 1)[-1]
            if g in KIDS:
                f["kids"] = True
            if r.get("ol") and not f["ol"]:
                f["ol"] = r["ol"]
        # the names in the countries' languages, with their language
        q2 = f"""
            SELECT ?item ?lab (LANG(?lab) AS ?l) WHERE {{
              VALUES ?item {{ {" ".join("wd:" + x for x in batch)} }}
              ?item rdfs:label ?lab . FILTER(LANG(?lab) IN ({", ".join('"' + tag(l) + '"' for l in NAME_LANGS + ["mul"])}))
            }}"""
        for r in sparql(q2) or []:
            qid = r["item"].rsplit("/", 1)[-1]
            if qid in got:
                l = "no" if r.get("l") == "nb" else r.get("l", "")
                got[qid]["names"][l] = r["lab"]
        # surely a book? (a class of SURE some steps up) – one that is only a "written work" and has no author is no book
        q3 = f"""
            SELECT DISTINCT ?item WHERE {{
              VALUES ?item {{ {" ".join("wd:" + x for x in batch)} }}
              ?item wdt:P31/wdt:P279* ?g . VALUES ?g {{ {SURE} }}
            }}"""
        sure = sparql(q3, tries=2)
        if sure is None:
            sure = sparql(q3, tries=2, qlever=True)
        if sure is not None:
            sure = {r["item"].rsplit("/", 1)[-1] for r in sure}
            for qid, f in got.items():
                if qid not in sure and not f["authors"]:
                    f["bad"] = True
        films_of(batch, got)
        for qid, f in got.items():
            old = cache.get(qid, {})
            f["cover"], f["cover_at"] = old.get("cover", ""), old.get("cover_at", 0)
            cache[qid] = f
        asked += len(batch)
        time.sleep(1.0)
    with_films = sum(1 for q in qids if (cache.get(q) or {}).get("films"))
    print(f"facts: {asked} asked, {with_films} of {len(qids)} books with a film or series ({minutes():.0f} min)", flush=True)
    return cache


def cover(f):
    """A cover: Open Library's (Wikidata's Open Library id, else Open Library's search by name and author), else Google Books' –
    one try each. The third run (15 Dec 2026) spent 115 minutes here: Google answered GitHub's machines "too many" and every book
    waited three times; Open Library's search comes first since and finds most."""
    ol = f.get("ol", "")
    if ol.endswith("W"):
        doc = get(f"https://openlibrary.org/works/{ol}.json", tries=1)
        ids = [c for c in (doc or {}).get("covers", []) if isinstance(c, int) and c > 0]
        if ids:
            return f"https://covers.openlibrary.org/b/id/{ids[0]}-M.jpg"
    name = f["names"].get("en") or f["names"].get("mul") or next(iter(f["names"].values()), "")
    if name:
        args = {"title": name, "limit": 1, "fields": "cover_i"}
        if f["authors"]:
            args["author"] = f["authors"][0]
        doc = get("https://openlibrary.org/search.json?" + urllib.parse.urlencode(args), tries=1)
        try:
            c = int(doc["docs"][0]["cover_i"])
            if c > 0:
                return f"https://covers.openlibrary.org/b/id/{c}-M.jpg"
        except Exception:
            pass
        q = 'intitle:"' + name + '"' + (' inauthor:"' + f["authors"][0] + '"' if f["authors"] else "")
        doc = get("https://www.googleapis.com/books/v1/volumes?" + urllib.parse.urlencode(
            {"q": q, "maxResults": 1, "printType": "books", "fields": "items(volumeInfo/imageLinks)"}), tries=1)
        try:
            u = doc["items"][0]["volumeInfo"]["imageLinks"]["thumbnail"]
            return u.replace("http://", "https://").replace("&edge=curl", "")
        except Exception:
            pass
    return "-"


def top_list(lang, y, m, d):
    """A language's most-read list (phones) of a day, or of a month with d == "all-days"."""
    doc = get(f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top/{lang}.wikipedia.org/mobile-web/{y}/{m}/{d}")
    try:
        arts = doc["items"][0]["articles"]
    except Exception:
        return []
    out = []
    for a in arts[:PER_LIST]:
        t = (a.get("article") or "").replace("_", " ")
        if t and t not in ("Main Page", "-") and not namespaced(t):
            out.append(t)
    return out


def candidates(lang, today):
    """The titles that may be books in [lang]: the monthly and daily most-read lists, and the well-known books of that language."""
    names = set()
    first = today.replace(day=1)
    for i in range(1, MONTHS + 1):
        mo = (first - datetime.timedelta(days=1)) if i == 1 else (mo.replace(day=1) - datetime.timedelta(days=1))
        names.update(top_list(lang, f"{mo:%Y}", f"{mo:%m}", "all-days"))
        time.sleep(0.1)
    for d in days_back(RECENT):
        names.update(top_list(lang, f"{d:%Y}", f"{d:%m}", f"{d:%d}")[:500])
        time.sleep(0.1)
    return names


def famous_all(cache):
    """The well-known books (FAMOUS or more Wikipedias) and their article names in each counted language – classics are read every
    day without a peak. Asked once a week and kept in [cache]: the second run (15 Dec 2026) asked one heavy question per language,
    Wikidata never answered it, and each language lost four minutes waiting. Now one light question per book class, then the names
    in batches; a question that fails is asked again next run, the last answer stays meanwhile."""
    old = cache.get("@famous") or {}
    if old.get("names") and time.time() - old.get("at", 0) < 7 * 86400:
        return old["names"]
    ids, missing = set(old.get("ids", [])), []
    for cls in BOOKS.split():
        q = f"""
            SELECT ?item WHERE {{
              ?item wdt:P31 {cls} ; wikibase:sitelinks ?n . FILTER(?n >= {FAMOUS})
            }}"""
        rows = sparql(q, tries=1)
        if rows is None:
            rows = sparql(q, tries=2, qlever=True)
        if rows is None:
            missing.append(cls)
            continue
        ids.update(r["item"].rsplit("/", 1)[-1] for r in rows if r.get("item"))
        time.sleep(0.5)
    if missing:
        print(f"famous books: no answer for {' '.join(missing)} – asked again tomorrow, the other classes are used", flush=True)
    if not ids:
        return old.get("names", {})
    sites = " ".join(f"<https://{l}.wikipedia.org/>" for l in COUNT_LANGS)
    names = collections.defaultdict(dict)
    ids = sorted(ids)
    for i in range(0, len(ids), 150):
        batch = " ".join("wd:" + x for x in ids[i:i + 150])
        rows = sparql(f"""
            SELECT ?item ?t ?site WHERE {{
              VALUES ?item {{ {batch} }}
              FILTER NOT EXISTS {{ ?item wdt:P31/wdt:P279? ?bad . VALUES ?bad {{ {NOT} }} }}
              ?a schema:about ?item ; schema:isPartOf ?site ; schema:name ?t . VALUES ?site {{ {sites} }}
            }}""", tries=2)
        if rows is None:
            print("famous books: the names did not come – the last list stays", flush=True)
            return old.get("names", {})
        for r in rows:
            lang = r.get("site", "").split("//")[-1].split(".")[0]
            if r.get("t") and lang:
                names[lang][r["t"]] = r["item"].rsplit("/", 1)[-1]
        time.sleep(0.5)
    # a list with a class missing is asked again the next day (six days early), a whole one after a week
    cache["@famous"] = {"at": time.time() - (6 * 86400 if missing else 0), "names": names, "ids": sorted(ids)}
    print(f"famous books: {len(ids)} books, asked anew ({minutes():.0f} min)", flush=True)
    return names


def readers(lang, title, start, end):
    """[title]'s readers on phones in [lang] from [start] to [end] (YYYYMMDD) – 0 once counting time is up."""
    if minutes() > COUNT_MIN:
        return 0
    art = urllib.parse.quote(title.replace(" ", "_"), safe="")
    doc = get(f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{lang}.wikipedia.org/mobile-web/user/{art}/daily/{start}00/{end}00",
              tries=2)
    try:
        return sum(int(i.get("views", 0)) for i in doc["items"])
    except Exception:
        return 0


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "family/books"
    cdir = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(__file__), ".book-cache")
    os.makedirs(out, exist_ok=True)
    os.makedirs(cdir, exist_ok=True)
    cpath, fpath = os.path.join(cdir, "classes.json"), os.path.join(cdir, "facts.json")
    classes = json.load(open(cpath)) if os.path.exists(cpath) else {}
    book_facts = json.load(open(fpath)) if os.path.exists(fpath) else {}
    days = days_back(DAYS)
    week = f"{days[-1]:%Y-%m-%d}..{days[0]:%Y-%m-%d}"

    # 1. which books, per language (the lists' titles asked of Wikidata, remembered; the well-known ones directly)
    today = datetime.datetime.utcnow().date()
    start, end = f"{days[-1]:%Y%m%d}", f"{days[0]:%Y%m%d}"
    by_lang = {}
    well_known = famous_all(classes)
    json.dump(classes, open(cpath, "w"))
    # a quick look that the films question works (Pride and Prejudice has several) – one line in every run's log
    probe = {"Q170583": {"names": {}}}
    if films_of(["Q170583"], probe):
        print(f"film check: Pride and Prejudice → {len(probe['Q170583'].get('films', []))} films", flush=True)
    for lang in COUNT_LANGS:
        if minutes() > COUNT_MIN:
            print(f"{lang}: not counted this time ({minutes():.0f} min)")
            continue
        names = candidates(lang, today)
        books = {t: q for (l, t), q in classify([(lang, t) for t in names], classes).items() if q and not NOT_TITLES.match(t)}
        for t, q in well_known.get(lang, {}).items():
            if not NOT_TITLES.match(t):
                books.setdefault(t, q)
                classes[f"{lang}|{t}"] = q
        json.dump(classes, open(cpath, "w"))
        # 2. how much each is read now (phones, seven days) – a book with several articles counts once
        tally = collections.Counter()
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=8) as pool:
            for (t, q), n in zip(books.items(), pool.map(lambda tq: readers(lang, tq[0], start, end), books.items())):
                tally[q] += n
        by_lang[lang] = tally
        print(f"{lang}: {len(names)} names, {len(books)} books, read {sum(tally.values())} times ({minutes():.0f} min)", flush=True)

    # a country: its languages' readers, plus five times what stood in that very country's own lists this week
    per_country = {}
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=6) as pool:     # (one country after the other took 27 minutes in the second run)
        weeks = dict(zip(COUNTRIES, pool.map(lambda cc: week_of(cc, days, set(COUNTRIES[cc]) | {"en"})
                                             if minutes() < COUNTRY_MIN else collections.Counter(), COUNTRIES)))
    for cc, langs in COUNTRIES.items():
        tally = collections.Counter()
        for l in langs:
            tally.update(by_lang.get(l, {}))
        v = weeks.get(cc) or collections.Counter()
        own = classify(list(v.keys()), classes)
        for p, n in v.items():
            q = own.get(p)
            if q and not NOT_TITLES.match(p[1]):
                tally[q] += 5 * n
        per_country[cc] = tally
        print(f"{cc}: {len([1 for _, n in tally.items() if n > 0])} books")
    json.dump(classes, open(cpath, "w"))

    scopes = dict(per_country)
    scopes["EU"] = sum((t for l, t in by_lang.items() if l in EUROPE_LANGS), collections.Counter())
    scopes["WORLD"] = sum(by_lang.values(), collections.Counter())
    best = {}
    for t in scopes.values():
        for place, (q, _) in enumerate(t.most_common(TOP + 10)):
            best[q] = min(best.get(q, place), place)
    top_ids = sorted(best, key=lambda q: (best[q], q))      # the best-placed books first – they matter most if time runs out
    print(f"countries done ({minutes():.0f} min)", flush=True)
    facts(top_ids, book_facts)
    shown = []          # the books the files will show (TOP per scope, without what is no book), best-placed first
    for t in scopes.values():
        k = 0
        for q, n in t.most_common(TOP + 10):
            f = book_facts.get(q, {})
            if k >= TOP or n <= 0:
                break
            if f.get("names") and not f.get("bad"):
                k += 1
                if q not in shown:
                    shown.append(q)
    shown.sort(key=lambda q: (best.get(q, 99), q))
    looked = found = 0
    for qid in shown:
        f = book_facts[qid]
        if minutes() > END_MIN:
            print(f"covers: time's up – the rest next run", flush=True)
            break
        c = f.get("cover", "")
        if c == "" or (c == "-" and time.time() - f.get("cover_at", 0) > 7 * 86400):
            f["cover"], f["cover_at"] = cover(f), time.time()
            looked += 1
            found += f["cover"] != "-"
            time.sleep(0.2)
    with_cover = sum(1 for q in shown if book_facts[q].get("cover", "-") not in ("", "-"))
    print(f"covers: {looked} looked for, {found} found – {with_cover} of {len(shown)} shown books have one ({minutes():.0f} min)",
          flush=True)
    json.dump(book_facts, open(fpath, "w"))

    made = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%MZ")
    for scope, tally in scopes.items():
        path = os.path.join(out, f"{scope}.json")
        before = {}
        if os.path.exists(path):
            try:
                old = json.load(open(path))
                if old.get("week") != week:
                    before = {b["id"]: b["rank"] for b in old.get("books", [])}
                else:
                    before = {b["id"]: b.get("was", 0) for b in old.get("books", [])}
            except Exception:
                pass
        rows = []
        for rank, (qid, n) in enumerate(tally.most_common(TOP + 10), start=1):
            if len(rows) >= TOP:
                break
            f = book_facts.get(qid, {})
            names = f.get("names", {})
            if not names or n <= 0 or f.get("bad"):
                continue
            c = f.get("cover", "")
            rows.append({"rank": len(rows) + 1, "id": qid, "names": names, "author": ", ".join(f.get("authors", [])[:2]),
                         "year": f.get("year", 0), "cover": "" if c == "-" else c, "readers": n, "kids": f.get("kids", False),
                         "was": before.get(qid, 0), **({"films": f["films"]} if f.get("films") else {})})
        doc = {"v": 1, "scope": scope, "week": week, "made": made, "books": rows,
               "source": "Wikimedia pageviews (phones) and Wikidata; covers Open Library / Google Books"}
        json.dump(doc, open(path, "w"), ensure_ascii=False, separators=(",", ":"))
    print("scopes:", len(scopes))


if __name__ == "__main__":
    main()
