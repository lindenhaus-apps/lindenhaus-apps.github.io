"""
Cream list: well-known films and series from Wikidata (CC0), for ratings and the Box shelves.

Runs in GitHub Actions once a week (workflow "Refresh cream list") and writes
app/src/main/assets/cream.bin, which ships inside the app. No own server, no API key.

⚠ ONE FILE IN TWO PLACES – change both in the same session: lindenhaus-player tools/cream/make_cream.py (the list inside
the app) and lindenhaus-apps.github.io tools/lists/make_cream.py (the website's daily shelf list, which every app takes a
day after an update and uses instead of its own). The website's copy fell behind for weeks (found 16 Dec 2026): its list
had no part numbers, no universes, no running times, no "mul" titles and arbitrary sagas – so Shrek lost "part 1 of 4",
Spider-Man's films got mixed and Cat TV's world programme lost its films' minutes, a day after every update.

Per title: Wikidata number, year, sitelinks (= in how many Wikipedia languages it has an article:
how well-known it is worldwide), IMDb and TMDb ids, English and German title, Rotten Tomatoes and
Metacritic scores, box office (USD), Oscars, flags (animated, family, christmas and the genres,
see GENRE_WORDS) and the series
it belongs to. Usage: python3 make_cream.py <out.json.gz>
"""
import gzip, json, re, sys, time, urllib.parse, urllib.request, datetime

ENDPOINT = "https://query.wikidata.org/sparql"
UA = "LindenhausPlayer-CreamList/1.0 (https://lindenhaus-apps.github.io; build script)"
MIN_SL = 18          # films known in at least this many Wikipedia languages
MIN_SL_SERIES = 25
# 🎨 animated series (and their kinds – anime television series – one subclass down) count from 12 languages: with 25 only 24
# animated series were in the list and the Drawing Room's anime and cartoon series rows stayed nearly empty (22 Dec 2026)
MIN_SL_SERIES_ANIMATED = 12
SERIES_MIN = f"IF(?type = wd:Q581714, {MIN_SL_SERIES_ANIMATED}, {MIN_SL_SERIES})"

# (wd:Q20650540 anime film since 22 Dec 2026: Spirited Away, My Neighbor Totoro, Your Name are anime films, not "films" – they
# were missing from the list altogether, and the Drawing Room found five Ghibli films)
FILM_TYPES = "wd:Q11424 wd:Q24869 wd:Q29168811 wd:Q202866 wd:Q506240 wd:Q20650540"
SERIES_TYPES = "wd:Q5398426 wd:Q581714 wd:Q1259759"

def run(q, tries=5):
    data = urllib.parse.urlencode({"query": q, "format": "json"}).encode()
    time.sleep(3)   # be gentle with the public query service
    for i in range(tries):
        try:
            req = urllib.request.Request(ENDPOINT, data=data, headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)["results"]["bindings"]
        except Exception as e:
            print("  query failed (%s), retry %d" % (e, i + 1), flush=True)
            time.sleep(20 * (i + 1))
    return []

def qid(b, k="item"):
    v = b.get(k, {}).get("value", "")
    m = re.search(r"Q(\d+)$", v)
    return int(m.group(1)) if m else None

def val(b, k):
    return b.get(k, {}).get("value")

# Genre letters (lower case; a f x h y m were there before and keep their meaning):
# c comedy · d drama · r romance · t thriller/mystery · k crime · s science fiction · y fantasy
# h horror · b action · v adventure · u documentary · w war/history · e western · q music
# f family · a animation · o sport · x christmas · l reality/talk · g true story (biographical, true crime, docudrama)
# 🎨 how it is animated (22 Dec 2026, the app's Animation page – Nathan: "studio ghibli content … some kind of animation box … anime
# content"): j computer-animated (3D) · i hand-drawn (traditional, 2D) · z stop-motion (clay, puppets) · n anime
GENRE_WORDS = [
    ("c", r"comed|sitcom|parody|satir|slapstick|mockumentary|sketch"),
    ("d", r"drama|melodrama|soap opera|tragedy"),
    ("r", r"\bromanc|\bromantic"),
    ("t", r"thriller|suspense|mystery|neo-noir|film noir|whodunit"),
    ("k", r"crime|heist|gangster|detective|police|legal|mafia|procedural|caper|courtroom"),
    ("s", r"science fiction|sci-fi|cyberpunk|space opera|dystopi|post-apocalyptic|time travel|alien invasion|tech noir"),
    ("y", r"fantasy|sword and sorcery|fairy tale|supernatural|magic"),
    ("h", r"horror|slasher|zombie|vampire|splatter|ghost|monster"),
    ("b", r"action|martial arts|superhero|spy|disaster|kung fu|wuxia|swashbuckler"),
    ("v", r"adventure"),
    ("u", r"documentar|docudrama|nature"),
    ("w", r"\bwar\b|historical|history|biographical|biopic|period drama|epic film|sword-and-sandal"),
    ("e", r"western"),
    ("q", r"musical|music|dance|concert"),
    ("f", r"family|children"),
    ("a", r"animat|anime|cartoon|stop-motion"),
    ("j", r"computer[- ]animat|computer animation|\bcgi\b|\b3-?d animat"),
    ("i", r"traditional(ly)?[- ]animat|traditional animation|hand-drawn|\bcel\b|\b2-?d animat"),
    ("z", r"stop[- ]motion|claymation|clay animation|puppet anim|puppetoon"),
    ("n", r"\banime\b"),
    ("o", r"\bsport"),
    ("x", r"christmas"),
    ("l", r"reality|talk show|game show|variety|talent show|cooking"),
    ("g", r"biograph|biopic|true crime|docudrama|based on (a )?true|based on real"),
]
GENRE_RES = [(k, re.compile(w, re.I)) for k, w in GENRE_WORDS]

# 🏛 animation studios by their English name (Wikidata P272) → the key the app knows (Cream.Entry.studio); the order decides
# when a title names two (Disney's "Walt Disney Pictures" only where the house itself is not named)
STUDIOS = [
    ("ghibli", r"studio ghibli|topcraft"),
    ("pixar", r"\bpixar"),
    ("disney", r"walt disney animation|walt disney feature animation|walt disney productions|disneytoon"),
    ("dreamworks", r"dreamworks animation|pacific data images"),
    ("illumination", r"\billumination\b"),
    ("aardman", r"\baardman"),
    ("laika", r"\blaika\b"),
    ("sony", r"sony pictures animation|sony pictures imageworks"),
    ("bluesky", r"blue sky studios"),
    ("cartoonsaloon", r"cartoon saloon"),
    ("shinkai", r"comix ?wave"),
    ("chizu", r"studio chizu"),
    ("ponoc", r"studio ponoc"),
    ("kyoani", r"kyoto animation"),
    ("toei", r"toei animation"),
    ("anime", r"\bmadhouse\b|production i\.?g|\bsunrise\b|studio 4°c|\bbones\b|\bmappa\b|ufotable|wit studio|tms entertainment|trigger|science saw"),
    ("warner", r"warner bros\.? (feature )?animation|warner animation group"),
    ("disney", r"walt disney pictures"),
]
# the same houses as Wikipedia names them in its categories ("Pixar animated films", "Films directed by Makoto Shinkai")
STUDIO_CATS = [
    # (Ghibli's films stand under their directors more often than under the studio – 4 of about 20 found by the studio alone)
    ("ghibli", r"^studio ghibli|^films directed by (hayao miyazaki|isao takahata|goro miyazaki|hiromasa yonebayashi|yoshifumi kondo)"),
    ("pixar", r"^pixar (animated )?films"),
    ("disney", r"^walt disney animation studios|^disney animated features canon|^walt disney productions animated"),
    ("dreamworks", r"^dreamworks animation (animated )?films"),
    ("illumination", r"^illumination \(company\) (animated )?films"),
    ("aardman", r"^aardman animations"),
    ("laika", r"^laika \(company\)"),
    ("sony", r"^sony pictures animation"),
    ("bluesky", r"^blue sky studios"),
    ("cartoonsaloon", r"^cartoon saloon"),
    ("shinkai", r"^films directed by makoto shinkai"),
    ("chizu", r"^films directed by mamoru hosoda|^studio chizu"),
    ("ponoc", r"^studio ponoc"),
    ("kyoani", r"^kyoto animation"),
    ("toei", r"^toei animation (animated )?films"),
    ("warner", r"^warner bros\.? animation|^warner animation group"),
]
STUDIO_CAT_RES = [(k, re.compile(w, re.I)) for k, w in STUDIO_CATS]
# how it is made, by the categories' words
KIND_CATS = [
    ("j", r"computer-animated|computer animated"),
    ("i", r"traditionally animated|hand-drawn|rotoscop"),
    ("z", r"stop-motion|stop motion|clay animation|claymation|puppet films"),
    ("n", r"\banime\b|japanese animated"),
]
KIND_CAT_RES = [(k, re.compile(w, re.I)) for k, w in KIND_CATS]

def animation_of(cats):
    """The animation letters (a with each kind) and the studio a title's English categories name."""
    letters, studio = "", None
    for c in cats:
        for k, rx in KIND_CAT_RES:
            if rx.search(c) and k not in letters: letters += k
        for k, rx in STUDIO_CAT_RES:
            if rx.search(c) and (studio is None or STUDIO_ORDER.index(k) < STUDIO_ORDER.index(studio)): studio = k
    if letters: letters += "a"
    return letters, studio

WIKI = "https://en.wikipedia.org/w/api.php"

def wiki_categories(titles, tries=4):
    """Fifty articles' visible categories (names without "Category:"), following Wikipedia's continuation."""
    out = {}
    params = {"action": "query", "prop": "categories", "titles": "|".join(titles), "cllimit": "max", "clshow": "!hidden",
              "format": "json", "formatversion": "2", "redirects": "1"}
    cont = {}
    while True:
        data = None
        for i in range(tries):
            try:
                req = urllib.request.Request(WIKI + "?" + urllib.parse.urlencode({**params, **cont}), headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=60) as r: data = json.load(r)
                break
            except Exception as e:
                print("  wikipedia failed (%s), retry %d" % (e, i + 1), flush=True)
                time.sleep(10 * (i + 1))
        if data is None: return out
        q = data.get("query", {})
        # (a redirected or normalised name: back to the name Wikidata gave)
        back = {}
        for m in q.get("normalized", []) + q.get("redirects", []): back[m["to"]] = back.get(m["from"], m["from"])
        for page in q.get("pages", []):
            name = back.get(page.get("title"), page.get("title"))
            for c in page.get("categories", []) or []:
                out.setdefault(name, []).append(c["title"].split(":", 1)[-1])
        if "continue" not in data: return out
        cont = data["continue"]
        time.sleep(0.3)

STUDIO_ORDER = []
for _k, _ in STUDIOS:
    if _k not in STUDIO_ORDER: STUDIO_ORDER.append(_k)
for _k, _ in STUDIO_CATS:
    if _k not in STUDIO_ORDER: STUDIO_ORDER.append(_k)
STUDIO_RES = [(k, re.compile(w, re.I)) for k, w in STUDIOS]

def studio_of(label):
    for k, rx in STUDIO_RES:
        if rx.search(label): return k
    return None

def genre_letters(label):
    return "".join(k for k, rx in GENRE_RES if rx.search(label))

_PATH = "wdt:P31"

def base(types, min_sl):
    # (series: what they are or one kind below it – "anime television series" is a kind of "animated series")
    return f"VALUES ?type {{ {types} }} ?item {_PATH} ?type ; wikibase:sitelinks ?sl . FILTER(?sl >= {min_sl})"

def collect(types, min_sl, label):
    items = {}
    print(f"{label}: base", flush=True)
    for b in run(f"""SELECT ?item (MAX(?sl) AS ?s) (MIN(YEAR(?d)) AS ?y) (SAMPLE(?imdb) AS ?i) (SAMPLE(?tmdb) AS ?t) WHERE {{
        {base(types, min_sl)}
        OPTIONAL {{ ?item wdt:{'P577' if label == 'films' else 'P580'} ?d }} OPTIONAL {{ ?item wdt:P345 ?imdb }} OPTIONAL {{ ?item wdt:{'P4947' if label == 'films' else 'P4983'} ?tmdb }}
      }} GROUP BY ?item"""):
        q = qid(b)
        if q is None: continue
        items[q] = dict(sl=int(float(val(b, "s") or 0)), y=int(float(val(b, "y"))) if val(b, "y") else None,
                        imdb=val(b, "i"), tmdb=val(b, "t"))
    print(f"  {len(items)} titles", flush=True)
    # (Wikidata's "mul" label – the title in every language – replaces the English and German labels where
    # they said the same: since then "The Dark Knight", "Pulp Fiction" or "Oppenheimer" had neither and fell out
    # of the list, and "The Godfather" kept only "Der Pate" – Nathan, 18 Nov 2026: "movies which are very famous
    # and good critiques just dont have any". The "mul" label stands in for a missing one.)
    for lang in ("en", "de", "mul"):
        print(f"{label}: labels {lang}", flush=True)
        for b in run(f"""SELECT ?item ?l WHERE {{ {base(types, min_sl)} ?item rdfs:label ?l . FILTER(LANG(?l) = "{lang}") }}"""):
            q = qid(b)
            if q in items: items[q][lang] = val(b, "l")
    print(f"{label}: review scores", flush=True)
    for b in run(f"""SELECT ?item ?score ?by ?method WHERE {{ {base(types, min_sl)}
        ?item p:P444 ?st . ?st ps:P444 ?score ; pq:P447 ?by . VALUES ?by {{ wd:Q105584 wd:Q150248 }}
        OPTIONAL {{ ?st pq:P459 ?method }} }}"""):
        q = qid(b)
        if q not in items: continue
        s, by, method = val(b, "score") or "", qid(b, "by"), qid(b, "method")
        if by == 105584:
            m = re.match(r"\s*(\d{1,3})\s*%", s)
            # Tomatometer (critics) wins over the audience score
            if m and (method in (None, 108403393) or "rt" not in items[q]):
                items[q]["rt"] = int(m.group(1))
        elif by == 150248:
            m = re.match(r"\s*(\d{1,3})\s*/\s*100", s)
            if m: items[q]["mc"] = int(m.group(1))
    if label == "films":
        print("films: box office", flush=True)
        for b in run(f"""SELECT ?item (MAX(?a) AS ?box) WHERE {{ {base(types, min_sl)}
            ?item p:P2142 ?st . ?st psv:P2142 ?v . ?v wikibase:quantityAmount ?a ; wikibase:quantityUnit wd:Q4917 }} GROUP BY ?item"""):
            q = qid(b)
            if q in items and val(b, "box"): items[q]["box"] = int(float(val(b, "box")) / 1_000_000)
        # ⏱ the running time in minutes (CatChoir's world programme times its films by it); the shortest cut where there are several
        print("films: running time", flush=True)
        for b in run(f"""SELECT ?item (MIN(?a) AS ?m) WHERE {{ {base(types, min_sl)}
            ?item p:P2047 ?st . ?st psv:P2047 ?v . ?v wikibase:quantityAmount ?a ; wikibase:quantityUnit wd:Q7727 }} GROUP BY ?item"""):
            q = qid(b)
            if q in items and val(b, "m"):
                m = int(float(val(b, "m")))
                if 40 <= m <= 300: items[q]["min"] = m
        print("films: oscars", flush=True)
        for b in run(f"""SELECT ?item (COUNT(DISTINCT ?aw) AS ?n) WHERE {{ {base(types, min_sl)}
            ?item wdt:P166 ?aw . ?aw wdt:P31 wd:Q19020 }} GROUP BY ?item"""):
            q = qid(b)
            if q in items: items[q]["osc"] = int(val(b, "n") or 0)
    print(f"{label}: genres", flush=True)
    flags = {"Q202866": "a", "Q29168811": "a", "Q20650540": "an", "Q1361932": "f", "Q1762165": "x", "Q200092": "h", "Q157394": "y", "Q1342372": "m"}
    for b in run(f"""SELECT ?item ?g WHERE {{ {base(types, min_sl)}
        {{ ?item wdt:P136 ?g }} UNION {{ ?item wdt:P31 ?g }} VALUES ?g {{ {' '.join('wd:' + k for k in flags)} }} }}"""):
        q = qid(b)
        g = (val(b, "g") or "").rsplit("/", 1)[-1]
        if q in items and g in flags:
            items[q]["fl"] = "".join(sorted(set(items[q].get("fl", "") + flags[g])))
    # Genres by their English name (Wikidata P136), as letters next to the flags above, so moods
    # ("Purr laughs", "Wet whiskers" …) find films even where the provider's lists are named after
    # platforms ("Netflix", "4K") instead of genres. The app reads the letters (Cream.Entry.genres).
    print(f"{label}: genre names", flush=True)
    for b in run(f"""SELECT ?item ?gl WHERE {{ {base(types, min_sl)}
        ?item wdt:P136 ?g . ?g rdfs:label ?gl . FILTER(LANG(?gl) IN ("en", "mul")) }}"""):
        q = qid(b)
        if q not in items: continue
        letters = genre_letters(val(b, "gl") or "")
        if letters:
            items[q]["fl"] = "".join(sorted(set(items[q].get("fl", "") + letters)))
    # 🎨 how it is made, where Wikidata says it in what a title is (P31 "anime film", "computer-animated film", "stop-motion
    # animated film") rather than in its genre – the animation letters only (j i z n, and a)
    # (animation made in Japan is anime – P495 country of origin Japan; a light question)
    japan = set()
    for b in run(f"""SELECT DISTINCT ?item WHERE {{ {base(types, min_sl)} ?item wdt:P495 wd:Q17 . }}"""):
        q = qid(b)
        if q in items:
            japan.add(q)
            if "a" in items[q].get("fl", ""): items[q]["fl"] = "".join(sorted(set(items[q]["fl"] + "n")))
    # 🎨 how it is animated and the house that made it, from the English Wikipedia's categories ("2010s American computer-animated
    # films", "Traditionally animated films", "Stop-motion animated films", "Studio Ghibli animated films", "Pixar animated films" …):
    # Wikidata says it for few titles and its label questions over the whole list time out (22 Dec 2026: 3D found for one film, the
    # studio question 500). Asked only for the animated, family and Japanese titles: their articles' names in chunks from Wikidata,
    # then their categories, fifty articles a question.
    print(f"{label}: animation from Wikipedia's categories", flush=True)
    cand = [q for q, d in items.items() if any(c in d.get("fl", "") for c in "af") or q in japan]
    titles = {}
    for i in range(0, len(cand), 250):
        chunk = " ".join(f"wd:Q{q}" for q in cand[i:i + 250])
        for b in run(f"""SELECT ?item ?t WHERE {{ VALUES ?item {{ {chunk} }}
            ?a schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> ; schema:name ?t . }}"""):
            q = qid(b)
            if q in items and val(b, "t"): titles[val(b, "t")] = q
    print(f"  {len(cand)} titles asked, {len(titles)} English articles", flush=True)
    names = list(titles)
    for i in range(0, len(names), 50):
        for art, cats in wiki_categories(names[i:i + 50]).items():
            q = titles.get(art)
            if q is None: continue
            d = items[q]
            letters, studio = animation_of(cats)
            if letters: d["fl"] = "".join(sorted(set(d.get("fl", "") + letters)))
            if studio and (not d.get("studio") or STUDIO_ORDER.index(studio) < STUDIO_ORDER.index(d["studio"])): d["studio"] = studio
    for k in STUDIO_ORDER:
        n = sum(1 for d in items.values() if d.get("studio") == k)
        if n: print(f"  {k}: {n}", flush=True)
    for k, what in (("a", "animated"), ("j", "3D"), ("i", "hand-drawn"), ("z", "stop-motion"), ("n", "anime")):
        print(f"  {what}: {sum(1 for d in items.values() if k in d.get('fl', ''))}", flush=True)
    # 🗞 a true story (letter g, the "True tails" row): a drama whose main subject (P921) or source (P144) is a real person –
    # Narcos (Pablo Escobar), Griselda, The Serpent; documentaries keep their own letter u and stay out of that row
    print(f"{label}: true stories", flush=True)
    for b in run(f"""SELECT DISTINCT ?item WHERE {{ {base(types, min_sl)}
        {{ ?item wdt:P921 ?p }} UNION {{ ?item wdt:P144 ?p }} ?p wdt:P31 wd:Q5 . }}"""):
        q = qid(b)
        if q in items:
            items[q]["fl"] = "".join(sorted(set(items[q].get("fl", "") + "g")))
    # free posters: the poster file on Wikimedia Commons (only freely licensed files live there –
    # mostly old films and some studios' own releases); the app shows them as covers without a provider
    print(f"{label}: posters", flush=True)
    for b in run(f"""SELECT ?item (SAMPLE(?p) AS ?poster) WHERE {{ {base(types, min_sl)} ?item wdt:P3383 ?p . }} GROUP BY ?item"""):
        q, p = qid(b), val(b, "poster")
        if q in items and p: items[q]["poster"] = urllib.parse.unquote(p.rsplit("/", 1)[-1])
    # 🎞 sagas (P179 "part of the series"): asked title by title in chunks – the one big question came back empty every
    # week (Wikidata's time limit), so no film had its saga (found 19 Nov 2026). Every series of a film is kept: the
    # smallest one with at least two of our titles is its saga (The Avengers, The Hunger Games), the biggest its universe
    # (the Marvel Cinematic Universe); the part's number from P1545 where Wikidata has it.
    print(f"{label}: series", flush=True)
    rows = []
    keys = sorted(items)
    for i in range(0, len(keys), 300):
        chunk = " ".join("wd:Q%d" % x for x in keys[i:i + 300])
        for b in run(f"""SELECT ?item ?ser ?ord WHERE {{ VALUES ?item {{ {chunk} }} ?item p:P179 ?st . ?st ps:P179 ?ser .
            OPTIONAL {{ ?st pq:P1545 ?ord }} }}"""):
            q, sq = qid(b), qid(b, "ser")
            if q in items and sq: rows.append((q, sq, val(b, "ord")))
    members = {}
    for q, sq, _ in rows: members.setdefault(sq, set()).add(q)
    ids = sorted(members)
    # how many parts each series has in all of Wikidata (not only the well-known ones in our list)
    size = {}
    for i in range(0, len(ids), 200):
        chunk = " ".join("wd:Q%d" % x for x in ids[i:i + 200])
        for b in run(f"""SELECT ?ser (COUNT(DISTINCT ?f) AS ?n) WHERE {{ VALUES ?ser {{ {chunk} }} ?f wdt:P179 ?ser .
            VALUES ?t {{ {types} }} ?f wdt:P31 ?t }} GROUP BY ?ser"""):
            sq = qid(b, "ser")
            if sq: size[sq] = int(float(val(b, "n") or 0))
    names = {}
    for i in range(0, len(ids), 400):
        chunk = " ".join("wd:Q%d" % x for x in ids[i:i + 400])
        for b in run(f"""SELECT ?ser ?l (LANG(?l) AS ?lang) WHERE {{ VALUES ?ser {{ {chunk} }} ?ser rdfs:label ?l . FILTER(LANG(?l) IN ("en", "mul")) }}"""):
            # (English first; "mul" where there is no English one)
            if val(b, "lang") == "en" or qid(b, "ser") not in names: names[qid(b, "ser")] = val(b, "l")
    of = {}
    for q, sq, o in rows: of.setdefault(q, {})[sq] = o
    def n(sq): return max(size.get(sq, 0), len(members.get(sq, ())))
    # 🧩 A saga carries its name: the series whose name the film's title carries most wins (Spider-Man: No Way Home →
    # "Spider-Man", the MCU's, not "The Amazing Spider-Man", which carries only half its name); without a name in common
    # a series where at least half of its other films share a word of the title. A studio's list or "phase" (list of Pixar
    # films, DreamWorks Animation feature films, the MCU's Phase Six, BBC's 100 Greatest Films) is never a saga – no saga
    # is better than a wrong one ("Part 43 of 46"); among equals the smallest wins (the MCU's Spider-Man films before every
    # Spider-Man film). Nathan, 16 Dec 2026: "spiderman movie series are not all the same".
    def fit(q, sq):
        mine = words(items[q])
        f = name_fit(mine, names.get(sq, ""))
        if f: return f
        others = [m for m in members.get(sq, ()) if m != q]
        return 0.4 if mine and others and 2 * sum(1 for m in others if mine & words(items[m])) >= len(others) else 0.0
    for q, sers in of.items():
        named = [sq for sq in sers if sq in names and not listy(names[sq])]
        if not named: continue
        withtwo = [sq for sq in named if n(sq) >= 2] or named
        saga = min(withtwo, key=lambda sq: (-fit(q, sq), n(sq), sq))
        items[q]["ser"] = names[saga]
        items[q]["_sq"] = saga
        o = sers.get(saga)
        if o and re.fullmatch(r"\d{1,3}", o.strip()): items[q]["part"] = int(o.strip())
        else:
            # no number in Wikidata (Shrek): the order they came out, where every part of the saga is in our list
            mem = sorted(members.get(saga, ()), key=lambda m: (items[m].get("y") or 9999, m))
            years = [items[m].get("y") for m in mem]
            if len(mem) >= 2 and len(mem) == n(saga) and None not in years and len(set(years)) == len(years):
                items[q]["part"] = mem.index(q) + 1
        if n(saga) >= 2: items[q]["parts"] = n(saga)
        big = max(named, key=lambda sq: (n(sq), -sq))
        if big != saga and n(big) > n(saga) and n(big) >= 3: items[q]["uni"] = names[big]
    # 🏷 two series, one name (the Hills Have Eyes of 1977 and its remakes of 2006, the animated and the live-action How to
    # Train Your Dragon): the app finds a saga's films by its name, so the series with the most films here keeps it and
    # every other one carries its first year – "The Hills Have Eyes (2006)" – instead of mixing both litters
    bysq = {}
    for q, d in items.items():
        if d.get("_sq"): bysq.setdefault(d["_sq"], []).append(q)
    byname = {}
    for sq, qs in bysq.items(): byname.setdefault(names[sq], []).append(sq)
    for name, sqs in byname.items():
        if len(sqs) < 2: continue
        sqs.sort(key=lambda sq: (-len(bysq[sq]), min((items[m].get("y") or 9999) for m in bysq[sq]), sq))
        for sq in sqs[1:]:
            first = min((items[m].get("y") or 9999) for m in bysq[sq])
            for m in bysq[sq]: items[m]["ser"] = f"{name} ({first})" if first < 9999 else f"{name} ({sq})"
    for d in items.values(): d.pop("_sq", None)
    # one number twice in one saga (Toy Story 3 and Buzz Lightyear of Star Command: The Adventure, both "3"): the film whose
    # title carries the saga's name keeps it, the side story goes without
    seen = {}
    for q, d in items.items():
        if d.get("ser") and d.get("part"): seen.setdefault((d["ser"], d["part"]), []).append(q)
    for (name, _), qs in seen.items():
        if len(qs) < 2: continue
        qs.sort(key=lambda m: (-name_fit(words(items[m]), name), items[m].get("y") or 9999, m))
        for m in qs[1:]: items[m].pop("part", None)
    # 🔢 the gaps: a part without its number between numbered ones gets the number its place by year gives (Frozen before
    # Frozen 2 → 1), where that number is free; a number past the saga's count (part 14 of 7 – a grouping that counts
    # differently) is dropped rather than shown wrong
    sagas = {}
    for q, d in items.items():
        if d.get("ser"): sagas.setdefault(d["ser"], []).append(q)
    for qs in sagas.values():
        mem = sorted(qs, key=lambda m: (items[m].get("y") or 9999, m))
        years = [items[m].get("y") for m in mem]
        if None not in years and len(set(years)) == len(years):
            for i, m in enumerate(mem):
                if items[m].get("part"): continue
                taken = {items[x].get("part") for x in mem if items[x].get("part")}
                after = next((j for j in range(i + 1, len(mem)) if items[mem[j]].get("part")), None)
                before = next((j for j in range(i - 1, -1, -1) if items[mem[j]].get("part")), None)
                guess = items[mem[after]]["part"] - (after - i) if after is not None else (
                    items[mem[before]]["part"] + (i - before) if before is not None else None)
                top = items[m].get("parts")
                if guess and guess >= 1 and guess not in taken and (top is None or guess <= top): items[m]["part"] = guess
        for m in qs:
            d = items[m]
            if d.get("part") and d.get("parts") and d["part"] > d["parts"]: d.pop("part")
    print(f"  {sum(1 for d in items.values() if d.get('ser'))} {label} in a saga, {len(ids)} series", flush=True)
    return items

_SMALL = set("the a an and of in on at to for from with vs part chapter episode movie film films saga series trilogy universe "
              "cinematic franchise collection der die das und ein eine le la les el los las il des du de del".split())

_LISTY = re.compile(r"^list of\b|\bfeature films?\b|\bproductions\b|\bphase\b|\bgreatest\b|\b1001?\b|\btop \d|\bfilmography\b", re.I)

def listy(name):
    """A list, not a saga: a studio's films, a phase, a critics' best-of (list of Pixar films, BBC's 100 Greatest Films …)."""
    return bool(_LISTY.search(name or ""))

def name_fit(mine, name):
    """How much of a series' name the film's title carries: 1.0 for Spider-Man in Spider-Man: No Way Home, 0.5 for
    The Amazing Spider-Man; 0 where they share nothing."""
    ws = words({"en": name})
    return len(mine & ws) / len(ws) if ws and mine else 0.0

def words(d):
    """The words of a title that name it (Spider-Man → spiderman): small words, numbers and roman numerals left out."""
    out = set()
    for title in (d.get("en"), d.get("mul"), d.get("de")):
        if not title: continue
        s = re.sub(r"(?<=\w)[-'’](?=\w)", "", title.lower())
        for w in re.findall(r"[^\W_]+", s):
            if len(w) >= 3 and w not in _SMALL and not w.isdigit() and not re.fullmatch(r"[ivxlc]+", w): out.add(w)
    return out

def pack(items):
    out = []
    for q, d in sorted(items.items(), key=lambda kv: -kv[1]["sl"]):
        # (a missing English or German title: the "mul" one, the title in every language)
        if d.get("mul"):
            d.setdefault("en", d["mul"]); d.setdefault("de", d["mul"])
        if not d.get("en") and not d.get("de"): continue
        imdb = d.get("imdb")
        out.append([q, d.get("y"), d["sl"], int(imdb[2:]) if imdb and imdb.startswith("tt") and imdb[2:].isdigit() else None,
                    int(d["tmdb"]) if d.get("tmdb", "") and str(d.get("tmdb")).isdigit() else None,
                    d.get("en"), d.get("de") if d.get("de") != d.get("en") else None,
                    d.get("rt"), d.get("mc"), d.get("box"), d.get("osc"), d.get("fl"), d.get("ser"), d.get("poster"),
                    d.get("part"), d.get("parts"), d.get("uni"), d.get("min"), d.get("studio")])
    return out

def main():
    films = collect(FILM_TYPES, MIN_SL, "films")
    global _PATH
    _PATH = "wdt:P31/wdt:P279?"
    series = collect(SERIES_TYPES, SERIES_MIN, "series")
    _PATH = "wdt:P31"
    doc = {"v": 1, "made": datetime.date.today().isoformat(), "source": "Wikidata (CC0)",
           "fields": ["qid", "year", "sitelinks", "imdb", "tmdb", "en", "de", "rt", "mc", "box_musd", "oscars", "flags", "series", "poster", "part", "parts", "universe", "minutes", "studio"],
           "films": pack(films), "series": pack(series)}
    for k in ("films", "series"):
        rows = doc[k]
        def share(i): return sum(1 for r in rows if r[i] is not None) * 100 // max(1, len(rows))
        print(f"{k}: {len(rows)} titles · year {share(1)}% · imdb {share(3)}% · tmdb {share(4)}% · de {share(6)}% · rt {share(7)}% · mc {share(8)}% · box {share(9)}% · oscars {share(10)}% · flags {share(11)}% · series {share(12)}% · posters {share(13)}%")
    if len(doc["films"]) < 2000:
        print("too few films, keeping the old list"); sys.exit(1)
    # a step that used to bring thousands and brought (almost) nothing: Wikidata failed – the old list stays, and the run is
    # red, so it is seen (the sagas were empty for weeks without anybody noticing)
    films = doc["films"]
    # (German titles too: on 22 Dec 2026 the German labels' question failed and a list with 4 % German titles went out – a German
    # provider's "Die Eiskönigin" then matched nothing in the list)
    for i, what, least in ((5, "English titles", 2000), (6, "German titles", 4000), (7, "critics' scores", 3000), (12, "sagas", 400), (11, "genres", 3000)):
        n = sum(1 for r in films if r[i] is not None)
        if n < least:
            print(f"only {n} films with {what} (at least {least} expected) – keeping the old list"); sys.exit(1)
    raw = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode()
    # (mtime=0: the same list gives the same bytes – the website's shelf then sends nothing new)
    with gzip.GzipFile(sys.argv[1], "wb", compresslevel=9, mtime=0) as f: f.write(raw)
    print(f"written {sys.argv[1]}: {len(raw)//1024} KB raw")

if __name__ == "__main__":
    main()
