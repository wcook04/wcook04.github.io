"""The home page's shelves: everything a visitor can open, sorted by what it is.

The portfolio index (scripts/portfolio.py) already separates projects, things to read,
maps and tools, videos and repositories. This module prints one shelf for each, in that
order, from the index alone, so the home page and the index cannot disagree. Every row
carries its subjects in `data-s`; the page's script uses them for the subject filter, and
without the script every row is simply shown. A list longer than its first screenful
continues behind a native <details>, so nothing is unreachable without JavaScript.
"""
from __future__ import annotations

import re
from html import escape as e

# (heading, lede) per library tier, in reading order. The tiers are the library's own.
LIBRARY_TIERS = (
    ("research", "Other researchers’ papers", "Their text, with the Lean beside it."),
    ("companion", "Explanations", "Shorter accounts I wrote of other people’s proofs."),
    ("essays", "Essays", "Essays on frontier AI, with notes beside each sentence."),
    ("studies", "Benchmark studies", "What a benchmark’s grader accepts and what it misses."),
    ("own", "My research", "Papers on eight Erdős problems. Lean checks the proofs. Not peer reviewed."),
)
REPOSITORY_KINDS = (
    ("own", "My repositories"),
    ("contribution_fork", "Contributions to other people’s projects"),
    ("earlier", "Earlier work"),
    ("retired", "Earlier work"),
)
FIRST = {"short": 8, "long": 6, "own": 8, "research": 6}


def count_word(n: int) -> str:
    return ("none", "one", "two", "three", "four", "five", "six")[n] if n < 7 else str(n)


def clock(seconds: int | None) -> str:
    return f"{seconds // 60}:{seconds % 60:02d}" if seconds else ""


def off(href: str) -> str:
    return ' target="_blank" rel="noopener noreferrer"' if href.startswith("http") and not href.startswith("https://wcook04.github.io/") else ""


def subjects(item: dict) -> str:
    return f' data-s="{e(" ".join(item.get("subjects", [])))}"'


def picture(pic: dict | None, sizes: str) -> str:
    if not pic:
        return ""
    srcset = ", ".join(f"/{src} {w}w" for w, src in pic["set"])
    return f'<img src="/{e(pic["src"])}" srcset="{e(srcset)}" sizes="{e(sizes)}" alt="" loading="lazy" decoding="async">'


SHOTS = None   # set by render(): the folder of captured previews, scripts/capture_shelf.py


def shot(key: str) -> dict | None:
    """The preview captured for a row that the index gives no picture: assets/front/shelf/<name>-640.webp."""
    import re
    name = re.sub(r"[^a-z0-9]+", "-", key.lower()).strip("-")
    base = f"assets/front/shelf/{name}"
    if SHOTS is None or not (SHOTS / f"{name}-640.webp").is_file():
        return None
    sizes = [(w, f"{base}-{w}.webp") for w in (640, 1280) if (SHOTS / f"{name}-{w}.webp").is_file()]
    return {"src": sizes[0][1], "set": sizes}


CARD = "(min-width: 1181px) 24vw, (min-width: 641px) 46vw, 92vw"


def rows_of(n: int, most: int) -> list[int]:
    """How many cards stand on each row so that every row is full: 5 cards at most 4 a row are 2 then 3."""
    if n <= 0:
        return []
    count = -(-n // most)
    base, extra = divmod(n, count)
    return [base] * (count - extra) + [base + 1] * extra


def fit(cls: str, items: list[str], caps: tuple[int, int, int, int] = (4, 4, 3, 2)) -> str:
    """A list whose rows are always full. caps: the most cards a row holds on a wide screen, a laptop,
    a tablet and a phone. Each card's class says how many share its row at each size (w3 a3 b2 c2);
    front.css turns that into a width, and front.js recounts when a subject hides some cards."""
    out = []
    spans = [[k for k in rows_of(len(items), cap) for _ in range(k)] for cap in caps]
    for i, item in enumerate(items):
        names = " ".join(f"{letter}{spans[j][i]}" for j, letter in enumerate("wabc"))
        out.append(item.replace('<li class="', f'<li class="{names} ', 1))
    solo = " fit--solo" if len(items) == 1 else ""
    return f'<ul class="{cls} fit{solo}" role="list" data-fit="{",".join(map(str, caps))}">{"".join(out)}</ul>'


def more(rows: list[str], first: int, noun: str, cls: str, caps: tuple[int, int, int, int] = (4, 4, 3, 2)) -> str:
    """The first few rows, then the rest behind one control that says how many it holds."""
    if len(rows) <= first + 3:   # a fold that hides one or two rows costs more than it saves
        first = len(rows)
    head, rest = rows[:first], rows[first:]
    out = fit(cls, head, caps) if head else ""
    if rest:
        out += (f'<details class="more"><summary><span class="more__show">Show the {"other " if head else ""}{len(rest)} {e(noun)}</span>'
                f'<span class="more__hide">Show fewer</span></summary>{fit(cls, rest, caps)}</details>')
    return out


def shelf(sid: str, title: str, note: str, body: str, *, aliases: tuple[str, ...] = (), extra: str = "") -> str:
    old = "".join(f'<span class="anchor" id="{e(a)}"></span>' for a in aliases)
    return (f'<section class="shelf shelf--{e(sid)} wrap" id="{e(sid)}" aria-labelledby="{e(sid)}-title" data-shelf>{old}'
            f'<div class="shelf__head"><h2 class="shelf__title" id="{e(sid)}-title">{e(title)}</h2>'
            f'<p class="shelf__note">{note}</p>{extra}</div>{body}'
            f'<p class="shelf__none" hidden>Nothing here on this subject.</p></section>')


# ---------------------------------------------------------------- the doors and the subject filter
def doors(index: dict) -> str:
    browse = index["browse"]
    reading = len(browse["readers"]) + len(browse["papers"])
    explore = len(browse["maps"]) + len(browse["tools"]) + len(browse["collections"])
    rows = (
        ("#map", "Projects", len(browse["projects"])),
        ("#library", "Library", reading),
        ("#maps", "Maps and tools", explore),
        ("#videos", "Videos", len(browse["short"]) + len(browse["long"])),
        ("#code", "Code", len(browse["repositories"])),
    )
    items = "".join(f'<li><a class="door" href="{href}"><span class="door__name">{e(name)}</span>'
                    f'<span class="vh">, </span><span class="door__n">{n}</span></a></li>' for href, name, n in rows)
    # The subject buttons stay folded until this is pressed, so the first screen has five links and not fifteen.
    ask = ('<button type="button" class="doors__sift" id="sift-open" aria-expanded="false" aria-controls="sift" hidden>'
           '<span class="doors__siftw">Filter by subject</span></button>')
    return (f'<nav class="doors wrap" aria-label="What is on this page"><ul class="doors__list" role="list">{items}</ul>{ask}</nav>'
            + sift(index))


def sift(index: dict) -> str:
    """One row of subjects. It filters every shelf at once. The script shows its button, since it does nothing without it."""
    used = {s for table in ("work", "library", "videos", "destinations") for item in index[table].values() for s in item.get("subjects", [])}
    names = index["vocabulary"]["subjects"]
    buttons = '<button type="button" class="sift__b" data-subject="" aria-pressed="true">Everything</button>' + "".join(
        f'<button type="button" class="sift__b" data-subject="{e(key)}" aria-pressed="false">{e(label)}</button>'
        for key, label in names.items() if key in used and key != "overview")
    return (f'<div class="sift" id="sift" hidden><div class="wrap sift__in" role="group" aria-label="Show one subject">'
            f'<span class="sift__label">Show</span>{buttons}</div></div>')


# ---------------------------------------------------------------- the newest work
def newest(index: dict, model: dict) -> str:
    """The newest work, large, straight under the shelf links (Will, 14 December 2026: "have [them] higher up").
    front.json intro.newest names each by its index row; a work can also link to its other steps."""
    spec = model["intro"].get("newest")
    if not spec:
        return ""
    labels = index["vocabulary"]["subjects"]
    cards = []
    for item in spec["items"]:
        links = []
        meta = "Website"
        if "work" in item:
            row = index["work"][item["work"]]
            name, line, href, subs = row["name"], row["line"], row["primary"], row["subjects"]
            steps = {step["id"]: step for step in row["steps"]}
            if kind(href):
                meta = next(step["label"] for step in steps.values()
                            if index["destinations"][step["destination"]]["href"] == href)
            for key in item.get("links", []):
                step = steps[key]
                url = index["destinations"][step["destination"]]["href"]
                links.append(f'<a href="{e(url)}"{off(url)}>{e(step["label"])}</a>')
        else:
            row = index["library"][item["library"]]
            name, line, href, subs = row["title"], row.get("sentence", ""), row["href"], row["subjects"]
        name, line = item.get("name", name), item.get("line", line)
        pic = shot(item["picture"])
        actions = f'<span class="book__acts">{"".join(links)}</span>' if links else ""
        about = " and ".join(labels[s] for s in subs)
        cards.append(f'<li class="leads__item new__item" data-s="{e(" ".join(subs))}"><a class="lead lead--new" href="{e(href)}"{off(href)}>'
                     f'<span class="tile__pic lead__pic">{picture(pic, "(min-width: 1181px) 24vw, (min-width: 861px) 48vw, 92vw")}</span>'
                     f'<span class="lead__band">{e(about)}</span><span class="vh">: </span>'
                     f'<span class="lead__name">{e(name)}</span><span class="vh">: </span>'
                     f'<span class="lead__line">{e(line)}</span><span class="lead__meta">{e(meta)}</span></a>{actions}</li>')
    return (f'<section class="new" id="new" aria-labelledby="new-title" data-group><div class="wrap">'
            f'<div class="starts__head"><h2 class="new__title" id="new-title">{e(spec["title"])}</h2>'
            f'<p class="starts__note">{e(spec["note"])}</p></div>'
            f'{fit("leads", cards, (4, 4, 2, 1))}</div></section>')


# ---------------------------------------------------------------- where a card opens
def kind(href: str) -> str:
    """What a card opens when it is not one of the websites: said on the card, so the click is no surprise."""
    if "youtube.com" in href or "youtu.be" in href:
        return "Video on YouTube"
    if href.lower().endswith(".pdf"):
        return "Paper, PDF"
    if href.startswith("https://github.com/"):
        return "Code on GitHub"
    return ""


def opens(href: str) -> str:
    return f'<span class="vh">. </span><span class="tile__to">{e(kind(href))}</span>' if kind(href) else ""


def straight(html: str, path: str, item: dict, *, lead: bool = False) -> str:
    """A card on the home page opens the thing itself (Will, 14 December 2026): the website, or the video, paper or
    repository where a project has no website. Its page on this site is a second, smaller link under the card."""
    to = item["primary"]
    html = html.replace(f'href="/{e(path)}"', f'href="{e(to)}"{off(to)}', 1)
    if lead:
        return re.sub(r'<span class="lead__meta">[^<]*</span>', f'<span class="lead__meta">{e(kind(to) or "Website")}</span>', html, count=1)
    more = (f'<a class="tile__more" href="/{e(path)}" aria-label="Videos, papers and code for {e(item["name"])}">'
            f'Videos, papers and code</a>')
    return html.replace("</a></li>", f'{opens(to)}</a>{more}</li>', 1)


# ---------------------------------------------------------------- projects
def projects(index: dict, model: dict, tile, lead_card) -> str:
    intro, work = model["intro"], index["work"]
    about = {b["id"]: b for b in model["bands"]}
    listed = index["browse"]["projects"]
    cards = "".join(straight(lead_card(x), x["path"], work[x["slug"]], lead=True)
                    .replace('<li class="leads__item"', f'<li class="leads__item"{subjects(work[x["slug"]])}', 1)
                    for x in model["entries"] if x.get("start"))
    bands, n, small = [], 0, []   # small: neighbouring groups of one or two projects share one row

    def flush():
        if len(small) == 1:
            bands.append(small[0][1])
        elif small:
            bands.append('<div class="bandrow">' + "".join(html.replace('<section class="band ', f'<section class="band band--n{count} ', 1)
                                                         for count, html in small) + "</div>")
        small.clear()
    for band, name in index["topics"].items():
        slugs = [s for s in listed if work[s]["band"] == band]
        info = about.get(band, {})
        if not slugs:
            # The group has only reading pages now; its old address still lands on the shelf.
            bands.append(f'<span class="anchor" id="band-{e(band)}"></span>')
            continue
        n += 1
        tiles = []
        for slug in slugs:
            entry = model["by_slug"].get(slug)
            if entry:
                html = straight(tile(entry, here=False, home=True), entry["path"], work[slug])
            else:
                item = work[slug]
                pic = shot("work-" + slug)
                pic = f'<span class="tile__pic">{picture(pic, CARD)}</span>' if pic else ""
                html = (f'<li class="tiles__item"><a class="tile tile--extra" href="{e(item["primary"])}"{off(item["primary"])} data-entry="{e(slug)}">{pic}'
                        f'<span class="tile__name">{e(item["name"])}</span><span class="vh">: </span>'
                        f'<span class="tile__line">{e(item["line"])}</span>{opens(item["primary"])}</a></li>')
            tiles.append(html.replace('<li class="tiles__item"', f'<li class="tiles__item"{subjects(work[slug])}', 1))
        said = f'<p class="band__about">{e(info["about"])}</p>' if info.get("about") else ""
        aside = f'<p class="band__note">{e(info["note"])}</p>' if info.get("note") else ""
        few = len(tiles) <= 2
        caps = (len(tiles), len(tiles), len(tiles), 2) if few else (5, 4, 3, 2)
        html = (f'<section class="band band--{e(band)}" aria-labelledby="band-{e(band)}" data-group>'
                f'<div class="band__head"><h4 class="band__name" id="band-{e(band)}"><span class="band__n">{n}</span> {e(name)}</h4>{said}{aside}</div>'
                f'{fit("tiles", tiles, caps)}</section>')
        if few and sum(c for c, _ in small) + len(tiles) <= 5:   # five small cards still read on one row
            small.append((len(tiles), html))
        else:
            flush()
            if few:
                small.append((len(tiles), html))
            else:
                bands.append(html)
    flush()
    # Reading pages left the project list for the library. Their old tile addresses land on the library row.
    body = (f'<div class="starts" id="start" data-group><div class="starts__head"><h3 class="starts__title">{e(intro["start_title"])}</h3>'
            f'<p class="starts__note">{e(intro["start_note"])}</p></div><ul class="leads" role="list">{cards}</ul></div>'
            f'<h3 class="map__all" id="all">All {len(listed)}, by group</h3><div class="bands">{"".join(bands)}</div>')
    note = f'{len(listed)} projects. A picture opens the website, or the video, paper or code where there is no website. The link under it lists that project’s videos, papers and code.'
    return shelf("map", "Projects", e(note), body, aliases=("projects", "explore", "films"))


# ---------------------------------------------------------------- library
def book(key: str, item: dict, *, pic: dict | None = None, material: str = "", lead: bool = False, aliases: str = "") -> str:
    links = [f'<a href="{e(v["href"])}"{off(v["href"])}>{e(v["label"])}</a>' for v in item.get("versions", [])]
    if item.get("map") and not any(v["href"] == item["map"] for v in item.get("versions", [])):
        links.append(f'<a href="{e(item["map"])}"{off(item["map"])}>Argument map</a>')
    acts = f'<span class="book__acts">{"".join(links)}</span>' if len(links) > 1 else ""
    pic = f'<span class="book__pic{" book__pic--page" if item["format"] == "paper" else ""}">{picture(pic, "(min-width: 861px) 44vw, 92vw" if lead else CARD)}</span>' if pic else ""
    said = f'<span class="book__line">{e(item["sentence"])}</span>' if lead else ""
    return (f'<li class="book{" book--lead" if lead else ""}" id="lib-{e(key)}"{subjects(item)}>{aliases}'
            f'<a class="book__open" href="{e(item["href"])}"{off(item["href"])}>{pic}<span class="book__title">{e(item["title"])}</span></a>'
            f'<span class="book__by">{e(names(item["authors"]))}<span class="book__kind">{e(material)}</span></span>'
            f'{said}{acts}</li>')


def names(authors: list[str]) -> str:
    """A long author list is cut after three names and says how many it leaves out; the reader prints all of them."""
    return ", ".join(authors) if len(authors) <= 4 else f'{", ".join(authors[:3])} and {len(authors) - 3} others'


def library(index: dict, model: dict) -> str:
    lib, dest, materials = index["library"], index["destinations"], index["vocabulary"]["materials"]
    readers = {d["library_id"]: d.get("picture") for d in dest.values() if d.get("library_id") and d["kind"] == "reader"}
    # Old tile addresses of reading pages that are no longer in the project list.
    listed = set(index["browse"]["projects"])
    old: dict[str, str] = {}
    for entry in model["entries"]:
        if entry["slug"] in listed:
            continue
        spans = "".join(f'<span class="anchor" id="p-{e(a)}"></span>' for a in entry.get("aliases", []))
        ids = index["work"][entry["slug"]].get("library_ids") or []
        old[ids[0] if ids else ""] = old.get(ids[0] if ids else "", "") + spans
    order = index["browse"]["readers"] + index["browse"]["papers"]

    def row(k: str, lead: bool = False) -> str:
        return book(k, lib[k], pic=shot("lib-" + k) or readers.get(k), material=materials.get(lib[k]["material"], ""), lead=lead, aliases=old.pop(k, ""))

    # The lead papers stand open, with any reader front.json asks to keep beside them (Will, 14 December 2026:
    # the Frontier Essay Reader "higher up"). A reader kept open is not repeated in its own group.
    kept = [k for k in model["intro"].get("library_open", []) if k in lib]
    opened = [k for k in order if lib[k]["tier"] == "lead"] + kept
    leads = "".join(row(k, True) for k in opened)
    groups = [f'<div class="reads reads--lead" data-group><ul class="books books--lead books--n{len(opened)}" role="list">{leads}</ul></div>'] if leads else []
    small = []   # neighbouring groups of one or two papers share one row, as small project groups do

    def flush():
        if len(small) == 1:
            groups.append(small[0][1])
        elif small:
            groups.append('<div class="bandrow bandrow--reads">' + "".join(
                html.replace('<div class="reads"', f'<div class="reads reads--n{count}"', 1) for count, html in small) + "</div>")
        small.clear()

    for tier, title, lede in LIBRARY_TIERS:
        rows = [row(k) for k in order if lib[k]["tier"] == tier and k not in kept]
        if not rows:
            continue
        few = len(rows) <= 2
        html = (f'<div class="reads" data-group><div class="reads__head"><h3 class="reads__title">{e(title)}</h3>'
                f'<p class="reads__note">{e(lede)}</p></div>{fit("books", rows, (len(rows),) * 3 + (2,) if few else (4, 4, 3, 2))}</div>')
        if few and sum(c for c, _ in small) + len(rows) <= 4:
            small.append((len(rows), html))
        else:
            flush()
            if few:
                small.append((len(rows), html))
            else:
                groups.append(html)
    flush()

    def report(k: str) -> str:
        d = dest[k]
        project = index["work"][d["projects"][0]]["name"] if d.get("projects") else d["label"]
        title = d.get("context") or project
        kind = "" if d["label"].startswith("Open ") or d["label"] == title else f'<span class="book__by">{e(d["label"])}</span>'
        pic = shot(k) or d.get("picture")
        pic = f'<span class="book__pic">{picture(pic, CARD)}</span>' if pic else ""
        return (f'<li class="book"{subjects(d)}><a class="book__open" href="{e(d["href"])}"{off(d["href"])}>{pic}'
                f'<span class="book__title">{e(title)}</span></a>{kind}</li>')

    reports = [report(k) for k in index["browse"]["studies"] + index["browse"]["publications"]]
    if reports:
        groups.append(f'<div class="reads" data-group><div class="reads__head"><h3 class="reads__title">Study reports</h3>'
                      f'<p class="reads__note">Written results of my own experiments, and the weekly markets issue.</p></div>'
                      f'{fit("books", reports)}</div>')
    stray = "".join(old.values())
    searchable = sum(1 for k in order if lib[k].get("search"))
    note = (f'{len(order)} papers and essays. In {len(index["browse"]["readers"])} of them you click a sentence and its statement in Lean, a program that checks proofs, '
            f'or its source opens beside the text.')
    extra = (f'<p class="shelf__tools"><a href="{e(index["home"]["library"])}">Search the statements and Lean names in {searchable} papers</a></p>')
    # The two lead papers stand open; every other paper, essay and report is one fold, so the
    # library's 30-odd rows do not push the maps, videos and code down the page (Will, 13 December 2026).
    rest = len(order) + len(reports) - len(opened)
    body = groups[0] if leads else ""
    tail = "".join(groups[1:] if leads else groups)
    if tail:
        body += (f'<details class="more more--all"><summary><span class="more__show">Show the other {rest} papers, essays and study reports</span>'
                 f'<span class="more__hide">Show only the first {count_word(len(opened))}</span></summary>{tail}</details>')
    return shelf("library", "Library", e(note), stray + body, aliases=("reading",), extra=extra)


# ---------------------------------------------------------------- maps and tools
def explore(index: dict) -> str:
    dest, browse = index["destinations"], index["browse"]
    keys = browse["maps"] + browse["tools"] + browse["collections"]
    pics = {k: shot(k) or dest[k].get("picture") for k in keys}
    shown = [k for k in keys if dest[k].get("picture")]
    inside = [k for k in keys if not dest[k].get("picture")]

    def name(d: dict) -> str:
        return d["label"] if not d.get("qualify_label") or not d.get("context") else f'{d["context"]} · {d["label"]}'

    def plate(k: str) -> str:
        pic = f'<span class="tile__pic plate__pic">{picture(pics[k], CARD)}</span>' if pics[k] else ""
        return (f'<li class="plate"{subjects(dest[k])}><a class="plate__open" href="{e(dest[k]["href"])}"{off(dest[k]["href"])}>{pic}'
                f'<span class="plate__name">{e(name(dest[k]))}</span><span class="vh">: </span>'
                f'<span class="plate__line">{e(dest[k]["summary"])}</span></a></li>')

    body = f'<div data-group>{fit("plates plates--lead", [plate(k) for k in shown])}</div>'
    if inside:
        body += (f'<div class="reads" data-group><div class="reads__head"><h3 class="reads__title">Argument maps inside the readers</h3>'
                 f'<p class="reads__note">Each draws one paper’s results and what each one depends on.</p></div>'
                 f'{more([plate(k) for k in inside], 0, "argument maps", "plates plates--small")}</div>')
    note = f"{len(keys)} maps and tools. Each opens full screen. Select a result or a file on a map to see what it depends on."
    return shelf("maps", "Maps and tools", e(note), body, aliases=("interfaces",))


# ---------------------------------------------------------------- videos
def videos(index: dict) -> str:
    vids, browse = index["videos"], index["browse"]

    def film(key: str) -> str:
        v = vids[key]
        nxt = next((vids[k] for k in v.get("leads_to", []) if k in vids), None)
        extra = []
        if nxt:
            extra.append(f'<a href="{e(nxt["href"])}"{off(nxt["href"])} aria-label="Full video of {e(v["title"])}, {e(clock(nxt["seconds"]))}">Full video, {e(clock(nxt["seconds"]))}</a>')
        if v["transcript"].get("href"):
            extra.append(f'<a href="{e(v["transcript"]["href"])}" aria-label="Transcript of {e(v["title"])}">Transcript</a>')
        if v.get("routes"):
            extra.append(f'<a href="{e(v["routes"][0])}" aria-label="Project page for {e(v["title"])}">Project</a>')
        return (f'<li class="film"{subjects(v)}><a class="film__open" href="{e(v["href"])}"{off(v["href"])}>'
                f'<span class="tile__pic film__pic">{picture(v.get("poster"), "(min-width: 1181px) 24vw, (min-width: 641px) 46vw, 92vw")}'
                f'<span class="film__len">{e(clock(v["seconds"]))}</span></span>'
                f'<span class="film__title">{e(v["title"])}</span></a>'
                f'<span class="film__more">{"".join(extra)}</span></li>')

    def row(key: str) -> str:
        v = vids[key]
        script = (f'<span class="film__more"><a href="{e(v["transcript"]["href"])}" aria-label="Transcript of {e(v["title"])}">Transcript</a></span>'
                  if v["transcript"].get("href") else "")
        return (f'<li class="film film--small"{subjects(v)}><a class="film__open" href="{e(v["href"])}"{off(v["href"])}>'
                f'<span class="tile__pic film__pic">{picture(v.get("poster"), CARD)}'
                f'<span class="film__len">{e(clock(v["seconds"]))}</span></span>'
                f'<span class="film__title">{e(v["title"])}</span></a>{script}</li>')

    short = more([film(k) for k in browse["short"]], FIRST["short"], "short videos", "films")
    full = more([row(k) for k in browse["long"]], 5, "full videos", "films films--small", (5, 4, 3, 2))
    body = (f'<div data-group><h3 class="reads__title vh">Short videos</h3>{short}</div>'
            f'<div class="reads" data-group><div class="reads__head"><h3 class="reads__title">Full videos</h3>'
            f'<p class="reads__note">The same projects at full length, from ten minutes to half an hour.</p></div>{full}</div>')
    if browse["earlier"]:
        body += (f'<details class="more more--quiet" data-group><summary><span class="more__show">Show {len(browse["earlier"])} earlier versions</span>'
                 f'<span class="more__hide">Hide the earlier versions</span></summary>'
                 f'{fit("films films--small", [row(k) for k in browse["earlier"]], (5, 4, 3, 2))}</details>')
    note = f'{len(browse["short"])} short videos of about two minutes and {len(browse["long"])} full ones. They open on YouTube.'
    return shelf("videos", "Videos", e(note), body)


# ---------------------------------------------------------------- code
def code(index: dict) -> str:
    dest, keys = index["destinations"], index["browse"]["repositories"]
    groups, seen = [], set()
    for kind, title in REPOSITORY_KINDS:
        if title in seen:
            continue
        seen.add(title)
        kinds = {k for k, t in REPOSITORY_KINDS if t == title}
        rows = []
        for key in keys:
            d = dest[key]
            if d["repository_kind"] not in kinds:
                continue
            up = f' <span class="line__from">from {e(d["upstream"])}</span>' if isinstance(d.get("upstream"), str) else ""
            poster = next((index["work"][p].get("tile_poster") for p in d.get("projects", []) if p in index["work"] and index["work"][p].get("tile_poster")), None) or next(
                (shot("work-" + p) for p in d.get("projects", []) if shot("work-" + p)), None)
            thumb = f'<span class="tile__pic line__pic">{picture(poster, "150px")}</span>' if poster else '<span class="line__pic line__pic--none" aria-hidden="true"></span>'
            rows.append(f'<li class="line line--repo"{subjects(d)}>{thumb}<a href="{e(d["href"])}"{off(d["href"])} translate="no">{e(d["label"].split("/", 1)[-1])}</a>'
                        f'<span class="line__said">{e(d["summary"])}{up}</span></li>')
        if not rows:
            continue
        if kind == "own":
            groups.append(f'<div data-group><h3 class="reads__title vh">{e(title)}</h3>{more(rows, FIRST["own"], "repositories", "lines lines--two", (2, 2, 2, 1))}</div>')
        else:
            groups.append(f'<details class="more more--quiet" data-group><summary><span class="more__show">{e(title)}, {len(rows)}</span>'
                          f'<span class="more__hide">Hide {e(title[0].lower() + title[1:])}</span></summary>'
                          f'<ul class="lines lines--two" role="list">{"".join(rows)}</ul></details>')
    note = f"{len(keys)} repositories on GitHub, with the source of each website, the Lean proofs and the scripts each study ran."
    return shelf("code", "Code", e(note), "".join(groups))


def render(index: dict, model: dict, tile, lead_card, root=None) -> str:
    global SHOTS
    SHOTS = root / "assets" / "front" / "shelf" if root is not None else None
    return "".join((newest(index, model), projects(index, model, tile, lead_card), library(index, model), explore(index), videos(index), code(index)))
