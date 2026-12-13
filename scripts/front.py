"""The home page and the project pages.

The home page is the map the full introduction draws, five groups of projects,
with the projects made since then added to their groups. Every project has its own page at work/<slug>/, and every project page
opens the same way: a strip of levels from a short video on the left down to
the proof or the code on the right.

Words and order come from front.json. Addresses and video lengths come from
sites.json through each stop's `res`, so the two files cannot drift. Pictures
are this repository's own files under assets/front/. Nothing is embedded from
another host; the short introduction plays from a file in this repository.
The pages are complete without JavaScript: every stop and tile is a link, and
the stop a visitor arrived from is marked with CSS `:target`. See docs/front.md.
"""
from __future__ import annotations

import json
import re
from html import escape as e
from pathlib import Path

HOME = "https://wcook04.github.io/"
LIBRARY = "/library/"
CSP = ("default-src 'self'; base-uri 'none'; object-src 'none'; form-action 'none'; script-src 'self'; "
       "style-src 'self'; img-src 'self' data:; media-src 'self'; font-src 'self'; connect-src 'none'; "
       "frame-src 'none'; child-src 'none'")
# The home page frames one thing: the introduction, in YouTube's own player, once the visitor presses Play.
CSP_HOME = CSP.replace("frame-src 'none'; child-src 'none'", "frame-src https://www.youtube.com; child-src https://www.youtube.com")
VIDEO_KINDS = ("short", "long")
NAMED_KINDS = ("code", "issue")   # shown by the repository's own name, since every GitHub page looks alike at this size


def clock(seconds: int | None) -> str:
    return f"{seconds // 60}:{seconds % 60:02d}" if seconds else ""


def spoken(seconds: int | None) -> str:
    if not seconds:
        return ""
    minutes, rest = divmod(seconds, 60)
    parts = [f"{minutes} minute{'s' if minutes != 1 else ''}"] if minutes else []
    if rest:
        parts.append(f"{rest} second{'s' if rest != 1 else ''}")
    return " ".join(parts)


WORDS = {"title", "description", "h1", "lede", "second", "label", "alt", "map_title", "map_note", "name", "line", "names",
         "claim", "limit", "credit", "by", "theirs", "mine", "detail", "detail_prefix", "page_title", "card_alt", "about", "start_title", "start_note", "all_title"}


def typeset(value, key: str = ""):
    """front.json is typed with straight apostrophes; the pages print typographic ones."""
    if isinstance(value, dict):
        return {k: typeset(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [typeset(v, key) for v in value]
    if isinstance(value, str) and (key in WORDS or key in {"short", "long", "site", "paper", "proof", "code", "study", "issue"}):
        return value.replace("'", "\u2019")
    return value


NUMBERS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
           "eighteen nineteen twenty twenty-one twenty-two twenty-three twenty-four twenty-five twenty-six twenty-seven "
           "twenty-eight twenty-nine thirty").split()


def count_word(n: int) -> str:
    """How many projects there are, as the pages say it."""
    return NUMBERS[n] if n < len(NUMBERS) else str(n)


def load(root: Path) -> dict:
    """front.json, with {count} and {Count} in the introduction's words replaced by the number of projects."""
    front = typeset(json.loads((root / "front.json").read_text(encoding="utf-8")))
    word = count_word(len(front["entries"]))
    front["intro"] = {k: v.replace("{count}", word).replace("{Count}", word.capitalize()) if isinstance(v, str) else v
                      for k, v in front["intro"].items()}
    front["count_word"] = word
    return front


class Book:
    """Addresses and lengths from sites.json, pictures from this repository."""

    def __init__(self, canonical: dict, root: Path):
        self.resources = {r["id"]: r for r in canonical["resources"]}
        self.root = root

    def has(self, rel: str) -> bool:
        return (self.root / rel).is_file()

    def place(self, rid: str) -> dict:
        r = self.resources[rid]
        pubs = [p for p in r.get("publications", []) if p.get("state") == "published" and p.get("url")]
        if not pubs:
            raise ValueError(f"{rid} has no published destination")
        pub = next((p for p in pubs if p.get("preferred")), pubs[0])
        return {"href": pub["url"], "seconds": pub.get("duration_seconds"), "title": r.get("title", ""),
                "type": r["type"], "slug": r.get("slug", ""), "stem": pub.get("thumbnail_stem") or r.get("poster")}

    def poster(self, slug: str, stem: str | None = None) -> dict | None:
        """A video's still: the picture cut for this page, else the catalogue's thumbnail."""
        base = f"assets/front/posters/{slug}"
        if self.has(base + "-480.webp"):
            sizes = [(w, f"{base}-{w}.webp") for w in (480, 960, 1600) if self.has(f"{base}-{w}.webp")]
            return {"src": sizes[0][1], "set": sizes}
        if stem and self.has(stem + "-640.webp"):
            sizes = [(w, f"{stem}-{w}.webp") for w in (640, 1280) if self.has(f"{stem}-{w}.webp")]
            return {"src": sizes[0][1], "set": sizes}
        return None

    def plate(self, name: str | None, fallback: str | None = None) -> dict | None:
        """A website, paper, proof or repository as a picture of the real page."""
        base = f"assets/front/plates/{name}" if name else None
        if base and self.has(base + "-640.webp"):
            sizes = [(w, f"{base}-{w}.webp") for w in (640, 1280) if self.has(f"{base}-{w}.webp")]
            return {"src": sizes[0][1], "set": sizes}
        if fallback and self.has(fallback):
            return {"src": fallback, "set": [(720, fallback)]}
        return None

    def loop(self, slug: str) -> dict | None:
        small, large = f"assets/front/loops/{slug}-s.mp4", f"assets/front/loops/{slug}-l.mp4"
        return {"s": small, "l": large} if self.has(small) and self.has(large) else None


def resolve(front: dict, book: Book) -> dict:
    """front.json with every stop's address, length, label and picture filled in."""
    kinds = front["kinds"]
    bands = {b["id"]: b for b in front["bands"]}

    def link(item: dict) -> dict:
        if item.get("res"):
            place = book.place(item["res"])
            label = item["label"]
            if place["type"] == "video" and place["seconds"]:
                label = f"{label}, {clock(place['seconds'])}"
            return {"label": label, "href": place["href"], "res": item["res"], "surface": item.get("surface")}
        return {"label": item["label"], "href": item["href"], "res": None, "run_guide": item.get("run_guide")}

    entries = []
    for entry in front["entries"]:
        stops = []
        for stop in entry["stops"]:
            place = book.place(stop["res"]) if stop.get("res") else None
            kind = stop["kind"]
            label = stop.get("label") or kinds[kind]
            detail = stop.get("detail", "")
            picture = None
            if kind in VIDEO_KINDS:
                detail = stop.get("detail_prefix", "") + clock(place["seconds"])
                picture = book.poster(place["slug"], place["stem"])
            elif kind not in NAMED_KINDS:
                picture = book.plate(stop.get("plate"), stop.get("fallback"))
            href = place["href"] if place else stop["href"]
            stops.append({"surface": stop.get("surface"), "library_id": stop.get("library_id"),
                          "id": stop["id"], "kind": kind, "label": label, "detail": detail, "href": href,
                          "res": stop.get("res"), "picture": picture, "video": kind in VIDEO_KINDS,
                          "watched": stop.get("watched"), "named": named(href) if kind in NAMED_KINDS else None,
                          "more": [link(m) for m in stop.get("more", [])]})
        lead = next((s for s in stops if s["video"]), None)
        primary = None
        if entry.get("primary"):
            # The thing itself (the website, the study, the repository): one of this project's own stops, so its address cannot drift.
            target = next(s for s in stops if s["id"] == entry["primary"]["stop"])
            primary = {"label": entry["primary"]["label"], "href": target["href"]}
        entries.append({**entry, "stops": stops, "band_name": bands[entry["band"]]["name"], "band_n": bands[entry["band"]]["n"],
                        "poster": book.poster(entry["loop"]), "loops": book.loop(entry["loop"]),
                        # A tile may have its own, tighter cut of the picture, so one object still reads at tile size.
                        "tile_poster": book.poster(entry.get("tile") or entry["loop"]),
                        "path": f"work/{entry['slug']}/", "lead": lead, "primary": primary})
    for i, entry in enumerate(entries):   # the map's order is the order a visitor steps through
        entry["prev"] = entries[i - 1] if i else None
        entry["next"] = entries[i + 1] if i + 1 < len(entries) else None
    intro = dict(front["intro"])
    for key in ("short", "long"):
        intro[key] = {**intro[key], **book.place(intro[key]["res"])}
    intro["poster"] = book.poster(intro["idle"]["loop"])
    by_slug = {entry["slug"]: entry for entry in entries}
    interfaces = []
    for item in front["interfaces"]:
        project = by_slug[item["project"]]
        stop = next(stop for stop in project["stops"] if stop["id"] == item["stop"])
        if stop["kind"] != "site" or (item.get("line") and not stop["picture"]):
            raise ValueError(f'{item["label"]}: expected a website with a real screenshot for a featured interface')
        interfaces.append({**item, "href": stop["href"], "picture": stop["picture"]})
    additional = []
    for item in front["additional"]:
        stops = [{**stop, **book.place(stop["res"]), "detail": "", "more": []} for stop in item["stops"]]
        additional.append({**item, "stops": stops, "path": f"all.html#project-{item['slug']}"})
    return {"intro": intro, "bands": front["bands"], "entries": entries, "by_slug": by_slug,
            "additional": additional,
            "interfaces": interfaces, "videos": front["videos"], "terms": front.get("terms", {}),
            "count_word": front["count_word"]}


def named(href: str) -> tuple[str, str]:
    """A repository or issue is shown by its own name: ("wcook04/", "safety-core") or ("NVIDIA/auto-ontology", "#431")."""
    parts = href.split("github.com/", 1)[-1].strip("/").split("/")
    if len(parts) >= 4 and parts[2] == "issues":
        return f"{parts[0]}/{parts[1]}", "#" + parts[3]
    return parts[0] + "/", parts[1] if len(parts) > 1 else ""


def glosses(entry: dict, terms: dict) -> list[str]:
    """One plain sentence for each term this page uses and a newcomer may not know."""
    words = " ".join([entry["claim"], entry["limit"], entry.get("credit", ""), entry.get("theirs", ""), entry.get("mine", "")] +
                     [f'{s["label"]} {s["detail"]}' for s in entry["stops"]])
    return [text for term, text in terms.items() if re.search(rf"\b{re.escape(term)}\b", words)]


# ------------------------------------------------------------------ markup

def whole(text: str) -> str:
    """Escaped text in which a hyphenated word never breaks across lines."""
    return re.sub(r"\b[\w']+(?:-[\w']+)+\b", lambda m: f'<span class="nb">{m.group(0)}</span>', e(text))


def off(href: str) -> str:
    """Links that leave this host open in a new tab; this host's own pages do not."""
    return ' target="_blank" rel="noopener noreferrer"' if href.startswith("http") and not href.startswith(HOME) else ""


def img(picture: dict | None, *, sizes: str, alt: str = "", eager: bool = False, soon: bool = False, cls: str = "") -> str:
    """eager: the page's main picture. soon: on the first screen, so not lazy. Otherwise loaded when scrolled to."""
    if not picture:
        return ""
    srcset = ", ".join(f"/{path} {width}w" for width, path in picture["set"])
    lazy = (' decoding="sync" fetchpriority="high"' if eager else ' decoding="async"' if soon
            else ' decoding="async" loading="lazy"')
    klass = f' class="{cls}"' if cls else ""
    return (f'<img{klass} src="/{e(picture["src"])}" srcset="{e(srcset)}" sizes="{e(sizes)}" alt="{e(alt)}" '
            f'width="16" height="9"{lazy}>')


def head(hub, *, title: str, description: str, canonical: str, picture: str | None, alt: str = "", structured: str = "", frames: bool = False) -> str:
    v = hub.versioned
    card = (f'\n  <meta property="og:image" content="{e(HOME + picture)}">'
            f'\n  <meta property="og:image:width" content="1200">\n  <meta property="og:image:height" content="630">'
            f'\n  <meta property="og:image:alt" content="{e(alt)}">'
            f'\n  <meta name="twitter:card" content="summary_large_image">'
            f'\n  <meta name="twitter:image" content="{e(HOME + picture)}">') if picture else ""
    data = f'\n  <script type="application/ld+json">{structured}</script>' if structured else ""
    return f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="format-detection" content="telephone=no">
  <!-- Nothing loads from another host, except the introduction on the home page, which plays in YouTube's player. -->
  <meta http-equiv="Content-Security-Policy" content="{CSP_HOME if frames else CSP}">
  <title>{e(title)}</title>
  <meta name="description" content="{e(description)}">
  <meta name="robots" content="index, follow">
  <link rel="canonical" href="{e(canonical)}">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Will Cook">
  <meta property="og:title" content="{e(title)}">
  <meta property="og:description" content="{e(description)}">
  <meta property="og:url" content="{e(canonical)}">{card}
  <meta name="color-scheme" content="dark">
  <meta name="theme-color" content="#1c1526">
  <link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
  <link rel="icon" href="/favicon.ico" sizes="16x16 32x32 48x48">
  <link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
  <link rel="preload" href="/assets/fonts/front-serif.woff2" as="font" type="font/woff2" crossorigin>
  <link rel="preload" href="/assets/fonts/barlow-condensed-700.woff" as="font" type="font/woff" crossorigin>
  <link rel="preload" href="/assets/fonts/barlow-400.woff" as="font" type="font/woff" crossorigin>
  <link rel="help" href="/llms.txt" type="text/plain" title="Guide for agents">
  <link rel="alternate" href="/catalogue.json" type="application/json" title="Catalogue as a graph">
  <script src="{v("/assets/front-init.js")}"></script>
  <link rel="stylesheet" href="{v("/assets/front.css")}">
  <script src="{v("/assets/front.js")}" defer></script>{data}
</head>'''


def header(*, home: bool, project: bool = False) -> str:
    """The same header on every page. Projects always opens the map on the home page, so it means one thing everywhere."""
    current = ' aria-current="page"' if home else ""
    there = "" if home else "/"
    inside = ' aria-current="true"' if project else ""
    return f'''<a class="skip" href="#main">Skip to the content</a>
  <header class="top">
    <div class="wrap top__in">
      <a class="brand" href="/"{current}><img src="/assets/favicon.svg" alt="" width="28" height="28"><span translate="no">Will Cook</span></a>
      <nav class="top__nav" aria-label="Main">
        <a href="{there}#map"{inside}>Projects</a>
        <a href="{there}#library">Library</a>
        <a href="{there}#maps">Maps</a>
        <a href="{there}#videos">Videos</a>
        <a href="{there}#code">Code</a>
        <a href="{there}#about">About</a>
      </nav>
    </div>
  </header>'''


def footer() -> str:
    return '''<footer class="foot wrap">
    <a href="/all.html">Every video, paper, website and repository on one page</a>
    <a href="/library/">Search inside the library’s papers</a>
    <a href="/all.html#terms">Glossary</a>
    <a href="https://github.com/wcook04/wcook04.github.io" target="_blank" rel="noopener noreferrer">This site’s source</a>
  </footer>'''


def tile(entry: dict, *, here: bool, home: bool, plain: bool = False, kicker: str = "", rel: str = "") -> str:
    """One project as a link: a small picture, its name and its line. plain: no picture (the index under a project page)."""
    ids = "".join(f'<span class="anchor" id="p-{e(a)}"></span>' for a in entry.get("aliases", [])) if home else ""
    loop = f' data-loop="/{e(entry["loops"]["s"])}"' if entry.get("loops") and not plain else ""
    current = ' aria-current="page"' if here else ""
    mark = '<span class="tile__here">You are here</span>' if here else ""
    # One small line under the tile's line: the websites it covers, or whose work it is built on.
    small = entry.get("names") or entry.get("by")
    names = f'<span class="tile__names">{e(small)}</span>' if small else ""
    klass = "tile" + (" tile--plain" if plain else "") + (" tile--step" if kicker else "")
    pic = "" if plain else f'<span class="tile__pic">{img(entry["tile_poster"], sizes="(min-width: 861px) 150px, 34vw")}{mark}</span>'
    said = f'<span class="tile__kicker">{e(kicker)}</span><span class="vh">: </span>' if kicker else ""
    flag = mark if plain else ""
    return (f'<li class="tiles__item">{ids}<a class="{klass}" href="/{e(entry["path"])}"{current}{loop}{rel} data-entry="{e(entry["slug"])}">'
            f'{pic}{said}<span class="tile__name">{e(entry["name"])}</span><span class="vh">: </span>'
            f'<span class="tile__line">{e(entry["line"])}</span>{names}{flag}</a></li>')


def lead_card(entry: dict) -> str:
    """A project the introduction uses as an example, shown large: the place a newcomer can start."""
    loop = f' data-loop="/{e(entry["loops"]["s"])}"' if entry.get("loops") else ""
    first = entry["lead"]
    meta = f'<span class="lead__meta">{e(first["label"])}, {e(first["detail"])}</span>' if first else ""
    return (f'<li class="leads__item"><a class="lead" href="/{e(entry["path"])}"{loop} data-entry="{e(entry["slug"])}">'
            f'<span class="tile__pic lead__pic">{img(entry["poster"], sizes="(min-width: 861px) 30vw, 92vw", soon=True)}</span>'
            f'<span class="lead__band">{e(entry["band_name"])}</span><span class="vh">: </span>'
            f'<span class="lead__name">{e(entry["name"])}</span><span class="vh">: </span>'
            f'<span class="lead__line">{e(entry["line"])}</span>{meta}</a></li>')


def project_map(model: dict, *, current: str | None, title: str, note: str) -> str:
    """Home: three places to start, then every project by group with pictures. A project page: the same projects as a plain index."""
    home = current is None
    level = "h4" if home else "h3"
    bands = []
    for band in model["bands"]:
        tiles = "".join(tile(x, here=x["slug"] == current, home=home, plain=not home) for x in model["entries"] if x["band"] == band["id"])
        about = f'<p class="band__about">{e(band["about"])}</p>' if home and band.get("about") else ""
        aside = f'<p class="band__note">{e(band["note"])}</p>' if home and band.get("note") else ""
        # A group's heading opens that group on the home page from anywhere; on the home page it is the anchor itself.
        name = f'<span class="band__n">{band["n"]}</span> {e(band["name"])}'
        if not home:
            name = f'<a href="/#band-{e(band["id"])}">{name}</a>'
        bands.append(f'<section class="band band--{e(band["id"])}" aria-labelledby="band-{e(band["id"])}">'
                     f'<div class="band__head"><{level} class="band__name" id="band-{e(band["id"])}">{name}</{level}>{about}{aside}</div>'
                     f'<ul class="tiles" role="list">{tiles}</ul></section>')
    lead = f'<p class="map__note">{e(note)}</p>' if note else ""
    old = '<span class="anchor" id="projects"></span><span class="anchor" id="explore"></span><span class="anchor" id="films"></span>' if home else ""
    starts = ""
    if home:
        intro = model["intro"]
        cards = "".join(lead_card(x) for x in model["entries"] if x.get("start"))
        starts = (f'<div class="starts" id="start"><div class="starts__head"><h3 class="starts__title">{e(intro["start_title"])}</h3>'
                  f'<p class="starts__note">{e(intro["start_note"])}</p></div><ul class="leads" role="list">{cards}</ul></div>'
                  f'<h3 class="map__all" id="all">{e(intro["all_title"])}</h3>')
    return (f'<section class="map{"" if home else " map--index"} wrap" id="map" aria-labelledby="map-title">{old}'
            f'<div class="map__head"><h2 class="map__title" id="map-title">{e(title)}</h2>{lead}</div>{starts}'
            f'<div class="bands">{"".join(bands)}</div></section>')


def stop_markup(stop: dict) -> str:
    kind = stop["kind"]
    if stop.get("named"):
        owner, name = stop["named"]
        picture = f'<span class="stop__named"><span class="stop__owner">{e(owner)}</span><span class="stop__repo">{e(name)}</span></span>'
    elif stop["picture"]:
        picture = img(stop["picture"], sizes="(min-width: 900px) 15vw, 30vw", soon=True)
    else:
        picture = f'<span class="stop__named"><span class="stop__repo">{e(stop["label"])}</span></span>'
    play = '<span class="stop__play" aria-hidden="true"></span>' if stop["video"] else ""
    more = ""
    if stop["more"]:
        more = '<ul class="stop__more" role="list">' + "".join(
            f'<li><a href="{e(m["href"])}"{off(m["href"])}>{e(m["label"])}</a></li>' for m in stop["more"]) + "</ul>"
    flag = "You watched this" if stop["video"] else "In the video"
    return (f'<li class="stop stop--{e(kind)}{" stop--video" if stop["video"] else ""}" id="{e(stop["id"])}">'
            f'<span class="stop__flag stop__flag--here">{flag}</span><span class="stop__flag stop__flag--next">Next</span>'
            f'<a class="stop__main" href="{e(stop["href"])}"{off(stop["href"])}>'
            f'<span class="stop__pic">{picture}{play}</span>'
            f'<span class="stop__kind">{e(stop["label"])}</span><span class="vh">, </span>'
            f'<span class="stop__detail">{e(stop["detail"])}{" on YouTube" if stop["video"] else ""}</span></a>{more}</li>')


def card_of(slug: str, book: Book) -> str | None:
    """The picture a link to this page unfurls with: 1200 by 630, PNG (some readers refuse WebP)."""
    path = f"assets/front/cards/{slug}.png"
    return path if book.has(path) else None


def render_interfaces(model: dict) -> str:
    """Direct website links, using the same screenshots as the project pages."""
    cards, links = [], []
    for item in model["interfaces"]:
        href, label = e(item["href"]), e(item["label"])
        if item.get("line"):
            picture = img(item["picture"], sizes="(min-width: 861px) 30vw, 92vw")
            cards.append(f'<li class="leads__item"><a class="lead interface__link" href="{href}"{off(item["href"])}>'
                         f'<span class="lead__name">{label}</span><span class="tile__pic">{picture}</span>'
                         f'<span class="lead__line">{e(item["line"])}</span></a></li>')
        else:
            links.append(f'<li><a href="{href}"{off(item["href"])}>{label}</a></li>')
    demos = "".join(f'<li><a href="/{e(model["by_slug"][slug]["path"])}">{label}</a></li>'
                    for slug, label in (("codemap", "CodeMap demo"), ("agent-trace", "Agent Trace demo")))
    return f'''<section class="interfaces wrap" id="interfaces" aria-labelledby="interfaces-title">
      <div class="map__head"><h2 class="map__title" id="interfaces-title">Open the interfaces</h2></div>
      <ul class="leads interfaces__cards" role="list">{"".join(cards)}</ul>
      <h3 class="interfaces__subtitle">More interfaces</h3>
      <ul class="interfaces__links" role="list">{"".join(links)}</ul>
      <h3 class="interfaces__subtitle">Finance and model experiments</h3>
      <ul class="interfaces__links" role="list">{"".join(f'<li><a href="/{e(x["path"])}">{e(x["name"])}</a></li>' for x in model["additional"])}</ul>
      <h3 class="interfaces__subtitle">Local tools on video</h3>
      <ul class="interfaces__links" role="list">{demos}</ul>
    </section>'''


def render_home(model: dict, registry: dict, hub, structured: str, book: Book, index: dict) -> str:
    import shelves
    intro = model["intro"]
    owner = registry["owner"]
    short, long = intro["short"], intro["long"]
    cv = intro["cv"]
    if not book.has(cv["href"].lstrip("/")):
        raise ValueError("The public CV PDF is missing")
    cv_link = f'<a href="{e(cv["href"])}">{e(cv["label"])}</a>'
    funnel = model["by_slug"]["funnel"]
    funnel_stops = {stop["id"]: stop for stop in funnel["stops"]}
    found = re.search(r"[?&]v=([A-Za-z0-9_-]{11})", short["href"])
    if not found:
        raise ValueError("the short introduction has no YouTube address to embed")
    embed = f"https://www.youtube.com/embed/{found.group(1)}?autoplay=1&rel=0"
    idle_clip = "assets/front/loops/hero-l.mp4"
    loop_attrs = f' data-idle="/{idle_clip}"' if book.has(idle_clip) else ""
    narrow = "".join(f'<source media="(max-width: 1180px)" srcset="/assets/front/posters/hero-n-480.webp 480w, /assets/front/posters/hero-n-960.webp 960w" sizes="(min-width: 861px) 56vw, 100vw">'
                     for _ in [0] if book.has("assets/front/posters/hero-n-480.webp") and book.has("assets/front/posters/hero-n-960.webp"))
    contact = "".join(f'<li><a href="{e(c["href"])}"{off(c["href"])}>{e(c["label"])}</a></li>' for c in owner["contact"])
    # The hero has already said what he does; this part says what he is looking for and how to reach him.
    asks = [typeset(text, "lede") for text in owner.get("invitation", [])]
    lead = e(asks[0]) if asks else ""
    invitation = "".join(f"<p>{e(text)}</p>" for text in asks[1:])
    aliases = '<span class="anchor" id="p-intro"></span><span class="anchor" id="work"></span>'
    return f'''{head(hub, title=intro["title"], description=intro["description"], canonical=HOME, picture=card_of("home", book), alt=intro.get("card_alt", ""), structured=structured, frames=True)}
<body class="home">
  {header(home=True)}
  <main id="main">
    <section class="stage stage--home wrap" aria-labelledby="say">
      <div class="stage__text">{aliases}
        <h1 class="say" id="say">{whole(intro["h1"])}</h1>
        <p class="lede">{e(intro["lede"])}</p>
        <ul class="stage__routes" role="list">
          <li>{cv_link}</li>
        </ul>
        <div class="home-funnel">
          <h2>How a proof becomes papers and a video</h2>
          <ul class="stage__routes" role="list">
            <li><a href="{e(funnel_stops["short"]["href"])}"{off(funnel_stops["short"]["href"])}>Watch the funnel, {e(funnel_stops["short"]["detail"])}</a></li>
            <li><a href="{e(funnel_stops["long"]["href"])}"{off(funnel_stops["long"]["href"])}>Full film, {e(funnel_stops["long"]["detail"])}</a></li>
            <li><a href="{e(funnel_stops["example"]["href"])}">Open the example</a></li>
          </ul>
        </div>
      </div>
      <div class="stage__show">
        <div class="player" id="player" data-embed="{e(embed)}" data-embed-title="{e(short["label"])}, {e(clock(short["seconds"]))}"{loop_attrs}>
          <div class="player__screen"><picture>{narrow}{img(intro.get("poster"), sizes="(min-width: 900px) 58vw, 100vw", alt=intro["idle"]["alt"], eager=True, cls="player__poster")}</picture></div>
          <div class="player__bar">
            <a class="play" href="{e(short["href"])}"{off(short["href"])} data-play><span class="play__mark" aria-hidden="true"></span><span class="play__what">Play {e(short["label"])}</span><span class="play__len">{e(clock(short["seconds"]))}</span></a>
            <a class="quiet" href="{e(long["href"])}"{off(long["href"])}>{e(long["label"])}, {e(clock(long["seconds"]))}</a>
          </div>
        </div>
      </div>
    </section>
    {shelves.doors(index)}
    {shelves.render(index, model, tile, lead_card, book.root)}
    <section class="about wrap" id="about" aria-labelledby="about-title">
      <span class="anchor" id="contact"></span>
      <h2 class="about__title" id="about-title">About</h2>
      <div class="about__body">
        <div class="about__words">
          <p class="say say--small">{lead}</p>
          {invitation}
        </div>
        <div class="about__reach">
          <ul class="about__contact" role="list"><li>{cv_link}</li>{contact}</ul>
          <p class="about__more"><a href="/all.html#about">Contributions to other people’s projects, and earlier work</a></p>
        </div>
      </div>
    </section>
  </main>
  {footer()}
</body>
</html>
'''


def render_entry(model: dict, entry: dict, hub, book: Book) -> str:
    stops = "".join(stop_markup(s) for s in entry["stops"])
    credit = f'<p class="credit">{e(entry["credit"])}</p>' if entry.get("credit") else ""
    # Whose work this is, said before anything is claimed about it: what other people made, then what I made.
    whose = ""
    if entry.get("theirs"):
        whose = (f'<dl class="whose"><div><dt>Their work</dt><dd>{e(entry["theirs"])}</dd></div>'
                 f'<div><dt>My work</dt><dd>{e(entry["mine"])}</dd></div></dl>')
    gloss = "".join(f'<p class="credit credit--term">{e(text)}</p>' for text in glosses(entry, model["terms"]))
    loops = entry.get("loops") or {}
    loop_attrs = f' data-loop-l="/{e(loops["l"])}"' if loops else ""
    count = len(entry["stops"])
    intro = model["intro"]
    before, after = entry["prev"], entry["next"]
    # The same two steps at the top of the page (as words) and at its foot (with pictures).
    step = "".join(f'<a href="/{e(x["path"])}" rel="{rel}"><span class="where__dir">{word}:</span> {e(x["name"])}</a>'
                   for x, rel, word in ((before, "prev", "Previous"), (after, "next", "Next")) if x)
    cards = "".join(tile(x, here=False, home=False, kicker=word, rel=f' rel="{rel}"') if x else '<li class="tiles__item"></li>'
                    for x, rel, word in ((before, "prev", "Previous project"), (after, "next", "Next project")))
    go = ""
    if entry["primary"]:
        href = entry["primary"]["href"]
        go = f'<p class="go"><a class="go__main" href="{e(href)}"{off(href)}>{e(entry["primary"]["label"])}</a></p>'
    return f'''{head(hub, title=entry["page_title"] + " | Will Cook", description=entry["description"], canonical=HOME + entry["path"], picture=card_of(entry["slug"], book), alt=entry.get("card_alt", ""))}
<body class="work" data-entry="{e(entry["slug"])}">
  {header(home=False, project=True)}
  <main id="main">
    <nav class="where wrap" aria-label="Where this page is">
      <p class="where__trail"><a href="/#map">All projects</a><span aria-hidden="true">/</span><a href="/#band-{e(entry["band"])}">{e(entry["band_name"])}</a></p>
      <p class="where__step">{step}</p>
    </nav>
    <article class="stage stage--work wrap" aria-labelledby="name">
      <div class="stage__text">
        <h1 class="name{" name--long" if len(entry["name"]) >= 20 else ""}" id="name">{e(entry["name"])}</h1>
        {whose}<p class="say say--claim">{e(entry["claim"])}</p>
        <p class="limit"><strong class="limit__label">Limits:</strong> {e(entry["limit"])}</p>
        {credit}{gloss}{go}
      </div>
      <div class="stage__show">
        <div class="screen" id="screen"{loop_attrs}>{img(entry["poster"], sizes="(min-width: 900px) 58vw, 100vw", eager=True)}</div>
      </div>
    </article>
    <nav class="levels levels--{count} wrap" aria-labelledby="levels-title">
      <h2 class="levels__title" id="levels-title">{e(entry["name"])}, from the quickest look to the most detail</h2>
      <p class="levels__axis" aria-hidden="true"><span>Quickest</span><span>Most detail</span></p>
      <ol class="strip strip--{count}" role="list">{stops}</ol>
    </nav>
    <nav class="pager wrap" aria-label="Previous and next project">
      <ul class="pager__in" role="list">{cards}</ul>
    </nav>
    <section class="whole wrap" aria-label="About this site">
      <p class="whole__say">{e(intro["h1"])}</p>
      <p class="whole__links"><a href="/">Home page and introduction, {e(clock(intro["short"]["seconds"]))}</a><a href="/#about">About and contact</a></p>
    </section>
    {project_map(model, current=entry["slug"], title=f"All {model['count_word']} projects", note="")}
  </main>
  {footer()}
</body>
</html>
'''


def pages(registry: dict, root: Path, structured: str, hub, index: dict | None = None) -> dict[str, str]:
    """Every page this module owns, by path. The home page's shelves are printed from the portfolio index."""
    book = Book(registry["_canonical_v3"], root)
    model = resolve(load(root), book)
    if index is None:
        import portfolio
        index = portfolio.build(registry["_canonical_v3"], root)
    out = {"index.html": render_home(model, registry, hub, structured, book, index)}
    for entry in model["entries"]:
        out[entry["path"] + "index.html"] = render_entry(model, entry, hub, book)
    return out


def addresses(root: Path) -> list[str]:
    """The pages' public addresses, for the sitemap."""
    return [HOME] + [f"{HOME}work/{x['slug']}/" for x in load(root)["entries"]]
