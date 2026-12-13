"""Build the public, presentation-independent index from the existing site owners.

Only the explicit sync command reads a sibling checkout. The site build and CI
use the reviewed public extract and work offline. See docs/portfolio.md.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import ipaddress
import json
from pathlib import Path
import re
from urllib.parse import unquote, urljoin, urlsplit

import browse as views
import catalogue_v3 as catalogue
import front

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = "content/public-sources.json"
LIBRARY = front.LIBRARY
FILM_SITE = "/practical-formal-verification/"
SCOPES = {"edited_reading_transcript", "selected_source_machine_transcript"}
SURFACES = {"reader", "map", "tool", "example", "collection", "study", "publication"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def encode(data):
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def checked_url(value):
    parsed = urlsplit(value)
    host = parsed.hostname or ""
    decoded = unquote(parsed.path)
    try:
        private = not ipaddress.ip_address(host).is_global
    except ValueError:
        private = host == "localhost" or host.endswith((".localhost", ".local"))
    if (not ((parsed.scheme == "https" and host and not private and parsed.username is None)
             or (value.startswith("/") and not value.startswith("//")))
            or "\\" in decoded or ".." in decoded.split("/") or decoded.startswith("//")
            or any(c.isspace() or ord(c) < 32 for c in value)):
        raise ValueError(f"Not a public web address: {value!r}")
    return value


def keyed(rows, key="id"):
    result = {}
    for row in rows:
        name = row[key]
        if not name or name in result:
            raise ValueError(f"Missing or duplicate {key}: {name!r}")
        result[name] = row
    return result


def library_rows(doc):
    if doc["schema"] != "library-catalog/3":
        raise ValueError("Unknown library schema")
    rows = keyed(doc["papers"])
    for pid, row in rows.items():
        local = row["here"]
        href = checked_url(row["href"])
        if (type(local) is not bool or not re.fullmatch(r"[a-z0-9-]+", pid) or row["format"] not in {"reader", "paper"}
                or local != href.startswith(LIBRARY) or (local and href != f"{LIBRARY}{pid}/")
                or (not local and not href.startswith("https://"))
                or not row["title"] or not row["authors"]):
            raise ValueError(f"Invalid library record: {pid}")
        if row["search"] and (not local or row["search"] != f"{LIBRARY}_index/search/{pid}.json"):
            raise ValueError(f"Invalid search scope for {pid}")
        for item in row.get("versions", []) + row.get("pages", []):
            checked_url(item["href"])
    return rows


def youtube_id(url):
    match = re.fullmatch(r"https://www\.youtube\.com/watch\?v=([A-Za-z0-9_-]{11})", url)
    if not match:
        raise ValueError(f"Expected a YouTube watch address: {url}")
    return match[1]


def extract(library: Path, transcripts: Path, sites):
    """Project public fields only, checking each source against its actual file."""
    from html.parser import HTMLParser

    class Anchors(HTMLParser):
        def __init__(self):
            super().__init__()
            self.ids, self.links = set(), set()

        def handle_starttag(self, tag, attrs):
            self.ids.add(dict(attrs).get("id"))
            if tag == "a":
                self.links.add(dict(attrs).get("href"))

    page = Anchors()
    page.feed((library / "index.html").read_text(encoding="utf-8"))
    doc = read(library / "catalog.json")
    papers = []
    for pid, row in library_rows(doc).items():
        if pid not in page.ids or row["href"] not in page.links:
            raise ValueError(f"Library home does not reach {pid}")
        if row["here"] and not (library / pid / "index.html").is_file():
            raise ValueError(f"Missing reader {pid}")
        if row["search"] and read(library / "_index/search" / (pid + ".json"))["paper"] != pid:
            raise ValueError(f"Wrong library search file for {pid}")
        paper = {k: row[k] for k in ("id", "format", "title", "authors", "sentence", "here",
                                      "href", "search", "tier", "kind", "credits", "subjects", "material", "start")}
        paper["versions"] = [{k: v[k] for k in ("label", "href", "role", "id", "action") if k in v}
                             for v in row.get("versions", [])]
        if row["here"] and (library / pid / "map/index.html").is_file():
            paper["map"] = row["href"] + "map/"
        papers.append(paper)
    released = {youtube_id(loc["url"]) for r in sites["resources"] if r["type"] == "video"
                if (loc := catalogue.public_location(r, "youtube"))}
    texts = {}
    index = read(transcripts / "index.json")
    if index["schema"] != "plectis_film_transcript_index_v1":
        raise ValueError("Unknown transcript schema")
    for row in index["films"]:
        video = youtube_id(row["url"])
        if video not in released:
            continue  # Same title or project never establishes an edition match.
        if (video in texts or row["scope"] not in SCOPES
                or not re.fullmatch(r"transcripts/[a-z0-9-]+\.txt", row["path"])):
            raise ValueError(f"Invalid transcript metadata for {video}")
        payload = (transcripts / Path(row["path"]).name).read_bytes()
        if sha256(payload).hexdigest() != row["sha256"]:
            raise ValueError(f"Transcript hash mismatch for {video}")
        texts[video] = {**{k: row[k] for k in ("scope", "sha256", "edition_sha256", "scope_note")},
                        "href": FILM_SITE + row["path"], "video_href": row["url"]}
    return {"library": {"schema": doc["schema"], "papers": papers}, "transcripts": texts}


def video_index(sites, root, sources, book):
    """A recorded cut and a published upload have different clocks."""
    cuts = {p.stem: p for p in (root / "content/transcripts").glob("*.md")}
    external = dict(sources["transcripts"])
    videos = {}
    for r in sites["resources"]:
        if r["type"] != "video" or not (loc := catalogue.public_location(r, "youtube")):
            continue
        rid = r["id"]
        video = youtube_id(loc["url"])
        text = external.pop(video, None)
        if text is not None and (set(text) != {"scope", "href", "sha256", "edition_sha256", "scope_note", "video_href"}
                or text["video_href"] != loc["url"]
                or text["scope"] not in SCOPES or not re.fullmatch(
                r"/practical-formal-verification/transcripts/[a-z0-9-]+\.txt", text["href"])
                or any(not re.fullmatch("[0-9a-f]{64}", text[k]) for k in ("sha256", "edition_sha256"))):
            raise ValueError(f"Invalid release transcript for {rid}")
        path = cuts.pop(r["slug"], None)
        if path:
            data = path.read_bytes()
            match = re.search(r"^(short|long) film `([\w-]+)`, (\d+) s as cut\. Machine transcript",
                              data.decode(), re.M)
            if not match or match.groups()[:2] != (r["format"], r["slug"]) or text:
                raise ValueError(f"Ambiguous or mismatched recorded cut: {rid}")
            text = {"scope": "machine_cut", "href": "/" + path.relative_to(root).as_posix(),
                    "cut_seconds": int(match[3]), "sha256": sha256(data).hexdigest(),
                    "scope_note": "Machine transcript of the recorded cut. Wording and timing may differ from the upload."}
        videos[rid] = dict(title=r["title"], format=r["format"], href=loc["url"], youtube_id=video,
                           seconds=loc["duration_seconds"], edition=catalogue.edition_state(sites, rid),
                           summary=r.get("takeaway", r["description"]), chapters=r.get("chapters", []),
                           poster=book.poster(r["slug"], loc.get("thumbnail_stem")),
                           transcript=text or {"scope": "unavailable", "href": None},
                           leads_to=[x["to"] for x in catalogue.rels(sites, "leads_to", start=rid)],
                           projects=[], routes=[])
    if cuts or external:
        raise ValueError(f"Unmatched transcript sources: {sorted(cuts)} {sorted(external)}")
    keyed(videos.values(), "youtube_id")
    return videos


def build(sites, root=ROOT, sources=None):
    sources = sources if sources is not None else read(root / SNAPSHOT)
    for resource in sites["resources"]:
        for publication in resource.get("publications", []):
            if publication.get("url") and publication["state"] != "published":
                raise ValueError(f"Unpublished URL for {resource['id']}")
    book = front.Book(sites, root)
    raw = front.load(root)
    model = front.resolve(raw, book)
    if book.place("site:library")["href"] != urljoin(front.HOME, LIBRARY):
        raise ValueError("Library mount changed")
    papers = library_rows(sources["library"])
    videos = video_index(sites, root, sources, book)
    by_url = {v["href"]: rid for rid, v in videos.items()}
    library = {}
    for pid, row in papers.items():
        if set(row) - {"id", "format", "title", "authors", "sentence", "here", "href", "search",
                       "tier", "kind", "credits", "versions", "map", "subjects", "material", "start"} or any(
                set(v) != ({"href", "label", "role", "id", "action"} if v.get("role") == "map"
                           else {"href", "label"}) for v in row["versions"]):
            raise ValueError(f"Unexpected library fields for {pid}")
        library[pid] = {**row, "return_href": LIBRARY + "#" + pid, "projects": [],
                        "videos": [by_url[v["href"]] for v in row["versions"] if v["href"] in by_url]}
    bands = keyed(raw["bands"] + raw["additional_bands"])
    work = {}
    browse = {k: [] for k in ("projects", "short", "long", "earlier", "readers", "papers",
                              "maps", "tools", "collections", "studies", "publications", "repositories")}
    for pid, row in library.items():
        browse["readers" if row["format"] == "reader" else "papers"].append(pid)
    for rid, row in videos.items():
        browse["earlier" if row["edition"] == "earlier" else row["format"]].append(rid)
    destinations = {}
    addresses = {}

    def visit(slug, stop, target, role, route):
        href = checked_url(target["href"])
        rid = target.get("res")
        key = addresses.setdefault(href, rid or f"{slug}/{stop['id']}/{role}/{sha256(href.encode()).hexdigest()[:10]}")
        if key in destinations and destinations[key]["href"] != href:
            raise ValueError(f"Two destinations for {key}")
        dest = destinations.setdefault(key, {"href": href, "label": target["label"], "kind": role,
                                             "resource": rid, "projects": []})
        if role == "reader":
            pid = stop.get("library_id")
            if pid not in library or library[pid]["format"] != "reader":
                raise ValueError(f"Reader missing from the library: {slug}#{stop['id']}")
            row = library[pid]
            allowed = [row["href"], *(v["href"] for v in row["versions"])]
            if (raw["reader_aliases"].get(rid) != pid
                    and not any(urljoin(front.HOME, link).partition("?")[0] == href.partition("?")[0]
                                for link in allowed)):
                raise ValueError(f"Reader URL does not match {pid}: {href}")
            dest["library_id"] = pid
            dest["return_href"] = row["return_href"]
        if role == "repository":
            dest["label"] = urlsplit(href).path.strip("/")
        if slug not in dest["projects"]:
            dest["projects"].append(slug)
        if rid in videos:
            v = videos[rid]
            if slug not in v["projects"]:
                v["projects"].append(slug)
            if stop.get("library_id"):
                v.setdefault("library_ids", []).append(stop["library_id"])
            if route not in v["routes"]:
                v["routes"].append(route)
        if role in {"map", "tool", "collection", "study", "publication", "repository"}:
            group = {"repository": "repositories", "study": "studies"}.get(role, role + "s")
            if key not in browse[group]:
                browse[group].append(key)
        return key

    for entry in model["entries"] + model["additional"]:
        slug = entry["slug"]
        if slug in work or entry["band"] not in bands or not re.fullmatch("[a-z0-9-]+", slug):
            raise ValueError(f"Duplicate or invalid work: {slug}")
        section = entry.get("section", "projects")
        if section not in {"projects", "reading"}:
            raise ValueError(f"Unknown section: {section}")
        if section == "projects":
            browse["projects"].append(slug)
        href = "/" + entry["path"]
        steps, linked, guides = [], [], []
        for sid, stop in keyed(entry["stops"]).items():
            role = stop["kind"]
            if role == "site":
                role = stop.get("surface")
                if role not in SURFACES:
                    raise ValueError(f"Classify the interface at {slug}#{sid}")
            if role == "code":
                role = "repository"
            route = href if "#" in href else href + "#" + sid
            key = visit(slug, stop, stop, role, route)
            if entry.get("run_guide") == sid:
                guides.append(key)
            step = dict(id=sid, kind=role, label=stop["label"], detail=stop["detail"],
                        destination=key, route=route, more=[])
            if stop.get("picture"):
                step["picture"] = stop["picture"]
            if role == "reader":
                pid = stop.get("library_id")
                step["library_id"] = pid
                if pid not in linked:
                    linked.append(pid)
                    library[pid]["projects"].append(slug)
            for extra in stop["more"]:
                res = book.resources.get(extra.get("res"), {})
                extra_role = extra.get("surface") or res.get("type", "reference")
                if extra.get("surface") and extra_role not in SURFACES - {"reader"}:
                    raise ValueError(f"Invalid related destination at {slug}#{sid}")
                dst = visit(slug, stop, extra, extra_role, route)
                if extra.get("run_guide"):
                    guides.append(dst)
                step["more"].append({"destination": dst, "label": extra["label"]})
            steps.append(step)
        if len(guides) > 1 or (entry.get("run_guide") and not guides):
            raise ValueError(f"Ambiguous or missing replay instructions for {slug}")
        if section == "reading" and not linked:
            raise ValueError(f"Reading page without a reader: {slug}")
        work[slug] = {**{k: entry[k] for k in ("name", "band", "line", "claim", "limit", "by",
                      "theirs", "mine", "credit", "aliases", "tile_poster", "loops",
                      "work_type", "subjects", "overview", "first") if k in entry},
                      "section": section, "href": href, "library_ids": linked, "steps": steps,
                      "run_guide": destinations[guides[0]]["href"] if guides else None,
                      "primary": (entry.get("primary") or {}).get("href") or destinations[steps[0]["destination"]]["href"]}
    # Keep older repositories and contributions navigable without promoting them to projects.
    for res in sites["resources"]:
        if res["type"] != "repository" or not catalogue.public_location(res, "github"):
            continue
        rid = res["id"]
        url = checked_url(book.place(rid)["href"])
        dest = destinations.setdefault(rid, {"href": url, "label": urlsplit(url).path.strip("/"),
                                             "kind": "repository", "resource": rid, "projects": []})
        if dest["href"] != url or addresses.setdefault(url, rid) != rid:
            raise ValueError(f"Repository identity mismatch for {rid}")
        dest.update(repository_kind=res["repository_kind"], summary=res["description"])
        if res.get("upstream"):
            dest["upstream"] = checked_url(res["upstream"])
        if rid not in browse["repositories"]:
            browse["repositories"].append(rid)
    for rid, pid in raw["reader_aliases"].items():
        if destinations.get(rid, {}).get("library_id") != pid:
            raise ValueError(f"Unresolved reader alias: {rid}")
    for interface in model["interfaces"]:
        target = destinations[addresses[interface["href"]]]
        target["label"] = interface["label"]
        if interface.get("line"):
            target["summary"] = interface["line"]
        if interface.get("picture"):
            target["picture"] = interface["picture"]
    for pid, row in library.items():
        maps = [v for v in row["versions"] if v.get("role") == "map"]
        if row.get("map"):
            if row["map"] != f"{LIBRARY}{pid}/map/" or not row["here"]:
                raise ValueError(f"Invalid map for {pid}")
            maps.append({"href": row["map"], "label": row["title"]})
        row["maps"] = []
        for item in maps:
            url = urljoin(front.HOME, item["href"])
            if "id" in item and (not re.fullmatch(r"[a-z0-9-]+", item["id"]) or not item["action"]):
                raise ValueError(f"Invalid external map for {pid}")
            new_key = "map:" + pid + (":" + item["id"] if "id" in item else "")
            key = addresses.setdefault(url, new_key)
            dest = destinations.setdefault(key, {"href": url, "label": item["label"], "kind": "map",
                                                 "projects": row["projects"], "resource": None})
            if item.get("action"):
                dest.update(summary=item["action"], qualify_label=True)
            if dest["kind"] != "map" or dest.get("library_id", pid) != pid or key in row["maps"]:
                raise ValueError(f"Ambiguous map for {pid}")
            dest["library_id"] = pid
            row["maps"].append(key)
            if key not in browse["maps"]:
                browse["maps"].append(key)
        for rid in row["videos"]:
            videos[rid].setdefault("library_ids", []).append(pid)
    for key, pid in raw["map_aliases"].items():
        if key not in browse["maps"] or pid not in library or len(library[pid]["maps"]) != 1:
            raise ValueError(f"Unresolved map alias: {key}")
        canonical = library[pid]["maps"][0]
        if key == canonical:
            raise ValueError(f"Map aliases itself: {key}")
        destinations[key].update(canonical=canonical, library_id=pid)
        browse["maps"].remove(key)
    for item in model["entries"]:
        for stop in item["stops"]:
            if stop.get("watched") and stop["watched"] not in {x.get("res") for x in stop["more"]}:
                raise ValueError(f"Missing watched video at {item['slug']}#{stop['id']}")
    for version in ("short", "long"):
        videos[raw["intro"][version]["res"]]["routes"].append("/" if version == "short" else "/#map")
    # A project may gain new readers after a film was recorded. Keep its examples explicit.
    for rid, ids in raw["video_reading"].items():
        if rid not in videos or not ids or any(pid not in library for pid in ids):
            raise ValueError(f"Invalid video reading list for {rid}")
        videos[rid].setdefault("library_ids", []).extend(ids)
    for rid, v in videos.items():
        v["library_ids"] = list(dict.fromkeys(v.get("library_ids", [])))
        for pid in v["library_ids"]:
            if rid not in library[pid]["videos"]:
                library[pid]["videos"].append(rid)
        if not v["routes"]:
            if v["edition"] != "earlier":
                raise ValueError(f"Unplaced video: {rid}")
            v["routes"].append("/all.html#film-" + book.resources[rid]["slug"])
        if v["edition"] == "current":
            for continuation in v["leads_to"]:
                if continuation not in destinations and continuation not in videos:
                    raise ValueError(f"Missing continuation: {continuation}")
    for dest in destinations.values():
        if dest["kind"] in {"study", "map"} and dest["projects"]:
            dest.setdefault("context", work[dest["projects"][0]]["name"])
            if dest["kind"] == "map" and not dest.get("library_id") and not dest.get("picture"):
                dest["qualify_label"] = True
    result = {"schema": "will-cook-portfolio/1", "updated": sites["updated"],
            "home": {"library": LIBRARY, "cv": model["intro"]["cv"]["href"], "register": "/all.html",
                     "intro": {k: model["intro"][k]["res"] for k in ("short", "long")},
                     "featured": [e["slug"] for e in model["entries"] if e.get("start")]},
            "topics": {k: v["name"] for k, v in bands.items()}, "browse": browse, "work": work,
            "library": library, "videos": videos, "destinations": destinations}
    views.describe(result, raw["guide"])
    return result


def search(index, query, root=ROOT, transcripts=None):
    """Return one source line per matching record. Read only verified public text."""
    needle = query.strip().casefold()
    if not needle:
        raise ValueError("Enter a phrase to search for")
    for group in ("work", "library", "destinations", "videos"):
        for key, row in index[group].items():
            fields = ("name", "line", "overview", "claim", "limit", "title", "sentence", "start", "label", "summary")
            lines = [row.get(field, "") for field in fields] + row.get("authors", [])
            if group == "work":
                lines.append(row["first"]["action"])
            hit = next((line for line in lines if line and needle in line.casefold()), None)
            if hit:
                yield {"group": group, "id": key, "href": row["href"], "match": hit}
            if group != "videos":
                continue
            text = row["transcript"]
            if text["scope"] == "machine_cut":
                path = root / text["href"].lstrip("/")
            elif text["scope"] in SCOPES and transcripts:
                path = transcripts / Path(text["href"]).name
            else:
                continue
            payload = path.read_bytes()
            if sha256(payload).hexdigest() != text["sha256"]:
                raise ValueError(f"Transcript hash mismatch for {key}")
            for number, line in enumerate(payload.decode().splitlines(), 1):
                if needle in line.casefold():
                    yield {"group": "transcript", "id": key, "scope": text["scope"],
                           "href": text["href"], "line": number, "match": line.strip()}
                    break


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, help="Public library checkout containing catalog.json")
    parser.add_argument("--transcripts", type=Path, help="Public transcript folder containing index.json")
    parser.add_argument("--write", action="store_true", help="Refresh reviewed public inputs before rebuilding")
    parser.add_argument("--search", help="Find a phrase in descriptions and available transcripts (JSON lines)")
    parser.add_argument("--subject", choices=views.SUBJECTS)
    parser.add_argument("--format", choices=[x[1] for x in views.GROUPS.values()])
    parser.add_argument("--work-type", choices=views.WORK_TYPES)
    parser.add_argument("--has", help="Required associated format, e.g. repository or transcript")
    args = parser.parse_args()
    sites = read(ROOT / "sites.json")
    if args.library or args.write or (args.transcripts and args.search is None):
        if not (args.library and args.transcripts):
            parser.error("Pass both source directories for a refresh or parity check")
        sources = extract(args.library, args.transcripts, sites)
        result = build(sites, sources=sources)
        views.listing(result)
        if args.write:
            (ROOT / SNAPSHOT).write_text(encode(sources), encoding="utf-8")
        elif sources != read(ROOT / SNAPSHOT):
            raise SystemExit("Public inputs changed. Inspect the source editions before refreshing.")
    else:
        result = build(sites)
    if any((args.subject, args.format, args.work_type, args.has)):
        if args.search is not None:
            parser.error("Use either a phrase search or structured filters")
        for row in views.select(views.listing(result), subject=args.subject, format=args.format,
                                work_type=args.work_type, has=args.has):
            print(json.dumps(row, ensure_ascii=False))
        return
    if args.search is not None:
        for hit in search(result, args.search, transcripts=args.transcripts):
            print(json.dumps(hit, ensure_ascii=False))
        return
    print(f"{len(result['work'])} work records • {len(result['library'])} library entries • "
          f"{len(result['videos'])} videos")
    print("No transcript:", ", ".join(k for k,v in result["videos"].items() if not v["transcript"]["href"]))


if __name__ == "__main__":
    main()
