"""Project the joined portfolio into filterable, independently usable listings."""
from __future__ import annotations

from urllib.parse import urljoin

import front

SUBJECTS = {
    "maths": "Mathematics", "physics": "Physics", "computing": "Computer science",
    "verification": "Proofs and checks", "coding": "Software development",
    "models": "Model behaviour", "ai-policy": "AI policy", "medicine": "Medicine", "finance": "Finance",
    "communication": "Explanation and video", "overview": "Across the portfolio",
}
WORK_TYPES = {
    "result": "Research result", "experiment": "Experiment", "audit": "Audit",
    "method": "Method", "tool": "Software tool", "collection": "Collection",
    "reader": "Annotated reader", "map": "Interactive map", "publication": "Publication",
}
MATERIALS = {
    "research": "Research paper", "outline": "Proof outline", "comparison": "Paired papers",
    "standard": "Technical standard", "reference": "Reference guide", "exposition": "Exposition",
    "essays": "Paired essays", "benchmark": "Benchmark study", "survey": "Survey",
}
# Each format in a listing resolves to a single table in the full index.
GROUPS = {
    "projects": ("work", "project", "Projects"), "short": ("videos", "short", "Short videos"),
    "long": ("videos", "long", "Full videos"), "earlier": ("videos", "earlier", "Earlier videos"),
    "readers": ("library", "reader", "Readers"), "papers": ("library", "paper", "Library papers"),
    "maps": ("destinations", "map", "Maps"), "tools": ("destinations", "tool", "Online tools"),
    "collections": ("destinations", "collection", "Collections"),
    "studies": ("destinations", "study", "Study reports"),
    "publications": ("destinations", "publication", "Publications"),
    "repositories": ("destinations", "repository", "Repositories"),
}


def unique(values):
    return list(dict.fromkeys(values))


def check_subjects(key, subjects):
    if not subjects or not isinstance(subjects, list) or subjects != unique(subjects) or set(subjects) - SUBJECTS.keys():
        raise ValueError(f"Missing, repeated or unknown subjects for {key}")


def describe(index, guide):
    """Bind subject, type, first action and available formats to their actual records."""
    works, library, destinations = index["work"], index["library"], index["destinations"]
    for key, paper in library.items():
        check_subjects(key, paper["subjects"])
        if paper["material"] not in MATERIALS or not paper["start"].strip():
            raise ValueError(f"Incomplete reading guidance for {key}")
    for slug, work in works.items():
        check_subjects(slug, work["subjects"])
        first = work["first"]
        if (work["work_type"] not in WORK_TYPES or not first["action"].strip()
                or not all(work.get(field, "").strip() for field in ("overview", "claim", "limit"))):
            raise ValueError(f"Incomplete work profile for {slug}")
        steps = work["steps"]
        target = next((s for s in steps if s["id"] == first["step"]), None)
        if target is None:
            raise ValueError(f"Unknown starting step for {slug}")
        # Keep front.json immutable. The action always opens the selected stop.
        work["first"] = dict(first, href=destinations[target["destination"]]["href"], route=target["route"])
        direct = unique(link["destination"] for step in steps for link in (step, *step["more"]))
        formats = [destinations[key]["kind"] for key in direct]
        work["maps"] = unique([destinations[k].get("canonical", k) for k in direct if destinations[k]["kind"] == "map"]
                              + [mid for pid in work["library_ids"] for mid in library[pid]["maps"]])
        if work["maps"]:
            formats.append("map")
        work["videos"] = [k for k, v in index["videos"].items() if slug in v["projects"]]
        for rid in work["videos"]:
            video = index["videos"][rid]
            formats.append(video["format"])
            if video["transcript"]["href"]:
                formats.append("transcript")
        work["repositories"] = [k for k in direct if destinations[k]["kind"] == "repository"]
        if work["run_guide"]:
            formats.append("run-guide")
        work["formats"] = unique(f for f in formats if f not in {"reference", "link", "video", "website"})
    for key, video in index["videos"].items():
        video["subjects"] = unique(s for slug in video["projects"] for s in works[slug]["subjects"])
        if not video["subjects"]:
            video["subjects"] = guide["subjects"][key]
    for key, dest in destinations.items():
        if key in index["videos"]:
            dest["subjects"] = index["videos"][key]["subjects"]
        elif dest.get("library_id"):
            dest["subjects"] = library[dest["library_id"]]["subjects"]
        else:
            dest["subjects"] = unique(s for slug in dest["projects"] for s in works[slug]["subjects"])
            if not dest["subjects"]:
                dest["subjects"] = guide["subjects"][key]
        if key in guide["descriptions"]:
            dest["summary"] = guide["descriptions"][key]
        if dest["kind"] == "map" and dest.get("library_id"):
            paper = library[dest["library_id"]]
            dest.setdefault("summary", paper["start"])
            dest.setdefault("return_href", paper["return_href"])
        check_subjects(key, dest["subjects"])
    for key, subjects in guide["subjects"].items():
        check_subjects(key, subjects)
        if (index["videos"].get(key) or destinations.get(key, {})).get("subjects") != subjects:
            raise ValueError(f"Stale subject assignment for {key}")
    if guide["descriptions"].keys() - destinations.keys():
        raise ValueError("A destination description names an unknown resource")
    index["vocabulary"] = {"subjects": SUBJECTS, "work_types": WORK_TYPES, "materials": MATERIALS}


def listing(index):
    """One small row per browse option. Full records remain in portfolio.json."""
    rows, formats = [], {}
    if GROUPS.keys() != index["browse"].keys():
        raise ValueError("Every browse list needs a declared format")
    for group, (table, fmt, label) in GROUPS.items():
        formats[fmt] = {"label": label, "table": table}
        for key in index["browse"][group]:
            item = index[table][key]
            row = dict(key=f"{table}/{key}", id=key, format=fmt, subjects=item["subjects"], href=item["href"], has=[])
            image = None
            if table == "work":
                image = item.get("tile_poster")
                row.update(title=item["name"], summary=item["overview"], work_type=item["work_type"],
                           has=item["formats"], action=item["first"]["action"], action_href=item["first"]["href"])
                if item["run_guide"]:
                    row["run_guide"] = item["run_guide"]
            elif table == "library":
                row.update(title=item["title"], summary=item["start"], material=item["material"],
                           authors=item["authors"], return_href=item["return_href"],
                           has=[k for k, value in (("map", item["maps"]), ("search", item["search"])) if value]
                           + unique(index["videos"][rid]["format"] for rid in item["videos"]))
                image = next((d["picture"] for d in index["destinations"].values()
                              if d.get("library_id") == key and d["kind"] == "reader" and d.get("picture")), None)
            elif table == "videos":
                image = item["poster"]
                row.update(title=item["title"], summary=item["summary"], seconds=item["seconds"],
                           has=["transcript"] if item["transcript"]["href"] else [])
            else:
                image = item.get("picture")
                title = item["label"]
                if item.get("context") and (fmt == "study" or item.get("qualify_label")):
                    title = item["context"] + " · " + title
                row.update(title=title, summary=item.get("summary"))
                if fmt == "repository":
                    row.update(repository_kind=item["repository_kind"])
                if item.get("return_href"):
                    row["return_href"] = item["return_href"]
            if not row["title"] or not row["summary"]:
                raise ValueError(f"Missing browse description for {key}")
            if image:
                row["image"] = "/" + image["src"].lstrip("/")
            rows.append(row)
    if len(rows) != len({row["key"] for row in rows}):
        raise ValueError("Duplicate browse key")
    return {"schema": "will-cook-browse/1", "updated": index["updated"], "home": index["home"],
            "formats": formats, **index["vocabulary"], "items": rows}


def select(data, *, subject=None, format=None, work_type=None, has=None):
    return [r for r in data["items"] if (not subject or subject in r["subjects"])
            and (not format or r["format"] == format) and (not work_type or r.get("work_type") == work_type)
            and (not has or has in r.get("has", []))]


def inventory(index, data):
    """Keep the human handoff tied to the exact records a frontend receives."""
    lines = ["# What the portfolio contains", "",
             "Generated by [the site build](../scripts/build_hub.py). Edit the [sources in the guide](portfolio.md).",
             "Links point to the intended public addresses. The index describes this build, including any pending releases.", "",
             "## Work and starting points", "",
             "A project may have several formats. The first link opens its overview. The next link opens a concrete example.",
             "Reading pages keep their original addresses and appear under the library in the browsing index.", ""]
    def link(title, href):
        return f'[{title}]({urljoin(front.HOME, href)})'

    for kind, label in WORK_TYPES.items():
        lines.extend([f"### {label}", ""])
        for work in index["work"].values():
            if work["work_type"] != kind:
                continue
            first = work["first"]
            lines += [f'**{link(work["name"], work["href"])}** · ' + " / ".join(SUBJECTS[s] for s in work["subjects"]),
                      "", work["overview"] + " " + link(first["action"], first["href"]), "",
                      work["claim"], "", work["limit"], ""]
            if work["run_guide"]:
                lines.extend([link("Replay instructions", work["run_guide"]), ""])
            for field in ("by", "theirs", "mine", "credit"):
                if work.get(field):
                    lines.extend([work[field], ""])
    for fmt, group in data["formats"].items():
        if fmt == "project":
            continue
        items = select(data, format=fmt)
        lines.extend([f'## {group["label"]} ({len(items)})', ""])
        for item in items:
            row = index[group["table"]][item["id"]]
            name = link(item["title"], item["href"])
            if group["table"] == "videos":
                seconds = item["seconds"]
                name += f" ({seconds // 60}:{seconds % 60:02d})"
                text = row["transcript"]
                name += " · " + (link(text["scope"].replace("_", " "), text["href"]) if text["href"] else "No verified transcript")
            elif group["table"] == "library":
                name += " · " + MATERIALS[row["material"]] + " · " + ", ".join(row["authors"])
            elif fmt == "repository":
                name += " · " + item["repository_kind"].replace("_", " ")
            lines.extend([f'- {name} — {item["summary"]}'])
        lines.append("")
    return "\n".join(lines)
