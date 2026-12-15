#!/usr/bin/env python3
"""
📚 Top Paws – the book charts of Lindenhaus Family's reading corner, once a day for everyone (Nathan, 15 Dec 2026: "are there any book
charts or something online? this must be for the country the persons live in and maybe an international, like europe wide, us wide,
worldwide?").

Official bestseller lists are licensed in most countries, so this is the other honest measure, the one the player's charts already use:
what people in a country **read about** – Wikimedia's most-read articles per country (phones only, the last seven days; computers bring
the bots), kept to books by asking Wikidata (novels, literary works, book series, comics and manga; no scriptures). A book read about in
several languages counts once with all its readers. One small file per scope in family/books/: every country we know, EU (Europe),
WORLD. Each book: its Wikidata id, its names in the app's languages, author, year, a cover (Open Library through Wikidata's Open Library
id, else Google Books), the readers, the place a week before (the trend), and whether it is a children's or young adult book (a child's
seat shows only those). Nothing about anybody comes here; the public project's builds cost nothing.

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
BATCH = 120
# Books: literary work, written work, novel, book, book series, novel series, comics, comic book series, graphic novel, manga, light novel
BOOKS = "wd:Q7725634 wd:Q47461344 wd:Q8261 wd:Q571 wd:Q277759 wd:Q1667921 wd:Q1004 wd:Q14406742 wd:Q725377 wd:Q21198342 wd:Q747381"
# Never a "top paw": scriptures and religious texts, and texts that are themselves history's crimes
NOT = "wd:Q179461 wd:Q1640824 wd:Q9174"
NOT_TITLES = re.compile(r"(?i)^(mein kampf|bible|bibel|quran|koran|torah|tora)\b")
# Children's and young adult literature (genre): the only ones on a child's seat
KIDS = {"Q131539", "Q1233720", "Q8275050", "Q4167836"}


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


def sparql(q):
    doc = get("https://query.wikidata.org/sparql", accept="application/sparql-results+json",
              data=urllib.parse.urlencode({"query": q}).encode("utf-8"))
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
            time.sleep(1.0)
    return {p: cache.get(f"{p[0]}|{p[1]}") for p in pairs}


def facts(qids, cache):
    """Names, author, year, kids' book, Open Library id – for the books that made a chart (kept between runs for a week)."""
    now = time.time()
    todo = [q for q in qids if not cache.get(q) or now - cache[q].get("at", 0) > 7 * 86400]
    for i in range(0, len(todo), 60):
        batch = todo[i:i + 60]
        q = f"""
            SELECT ?item ?author ?date ?genre ?ol WHERE {{
              VALUES ?item {{ {" ".join("wd:" + x for x in batch)} }}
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
            f = got.setdefault(qid, {"names": {}, "authors": [], "year": 0, "kids": False, "ol": "", "at": now})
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
              ?item rdfs:label ?lab . FILTER(LANG(?lab) IN ({", ".join('"' + tag(l) + '"' for l in NAME_LANGS)}))
            }}"""
        for r in sparql(q2) or []:
            qid = r["item"].rsplit("/", 1)[-1]
            if qid in got:
                l = "no" if r.get("l") == "nb" else r.get("l", "")
                got[qid]["names"][l] = r["lab"]
        for qid, f in got.items():
            old = cache.get(qid, {})
            f["cover"] = old.get("cover", "")
            cache[qid] = f
        time.sleep(1.0)
    return cache


def cover(f):
    """A cover: Open Library's (through Wikidata's Open Library id), else Google Books' – once per book."""
    if f.get("cover") is not None and f.get("cover") != "":
        return f["cover"]
    ol = f.get("ol", "")
    if ol.endswith("W"):
        doc = get(f"https://openlibrary.org/works/{ol}.json")
        ids = [c for c in (doc or {}).get("covers", []) if isinstance(c, int) and c > 0]
        if ids:
            return f"https://covers.openlibrary.org/b/id/{ids[0]}-M.jpg"
    name = f["names"].get("en") or next(iter(f["names"].values()), "")
    if name:
        q = 'intitle:"' + name + '"' + (' inauthor:"' + f["authors"][0] + '"' if f["authors"] else "")
        doc = get("https://www.googleapis.com/books/v1/volumes?" + urllib.parse.urlencode(
            {"q": q, "maxResults": 1, "printType": "books", "fields": "items(volumeInfo/imageLinks)"}))
        try:
            u = doc["items"][0]["volumeInfo"]["imageLinks"]["thumbnail"]
            return u.replace("http://", "https://").replace("&edge=curl", "")
        except Exception:
            pass
    return "-"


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

    per_country = {}
    for cc, langs in COUNTRIES.items():
        v = week_of(cc, days, set(langs) | {"en"})
        if not v:
            print(f"{cc}: no list")
            continue
        # (the 600 most-read per language are enough – books are never among the very last)
        keep = []
        for lang in set(l for l, _ in v):
            keep += [p for p, _ in sorted(((p, n) for p, n in v.items() if p[0] == lang), key=lambda x: -x[1])[:600]]
        books = classify(keep, classes)
        tally = collections.Counter()
        for p in keep:
            qid = books.get(p)
            if qid and not NOT_TITLES.match(p[1]):
                tally[qid] += v[p]
        per_country[cc] = tally
        print(f"{cc}: {len(tally)} books")
        json.dump(classes, open(cpath, "w"))

    scopes = dict(per_country)
    scopes["EU"] = sum((t for c, t in per_country.items() if c in EUROPE), collections.Counter())
    scopes["WORLD"] = sum(per_country.values(), collections.Counter())
    top_ids = sorted({q for t in scopes.values() for q, _ in t.most_common(TOP)})
    facts(top_ids, book_facts)
    for qid in top_ids:
        f = book_facts.get(qid)
        if f is not None and f.get("cover", "") == "":
            f["cover"] = cover(f)
            time.sleep(0.3)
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
        for rank, (qid, n) in enumerate(tally.most_common(TOP), start=1):
            f = book_facts.get(qid, {})
            names = f.get("names", {})
            if not names:
                continue
            c = f.get("cover", "")
            rows.append({"rank": len(rows) + 1, "id": qid, "names": names, "author": ", ".join(f.get("authors", [])[:2]),
                         "year": f.get("year", 0), "cover": "" if c == "-" else c, "readers": n, "kids": f.get("kids", False),
                         "was": before.get(qid, 0)})
        doc = {"v": 1, "scope": scope, "week": week, "made": made, "books": rows,
               "source": "Wikimedia pageviews (phones) and Wikidata; covers Open Library / Google Books"}
        json.dump(doc, open(path, "w"), ensure_ascii=False, separators=(",", ":"))
    print("scopes:", len(scopes))


if __name__ == "__main__":
    main()
