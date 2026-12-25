"""Bounded regressions for the v3 catalogue/explorer integration.

These checks protect source identity, live states, complete static access,
the important branching routes and staged-snapshot semantics. Visual layout
and motion are checked in the browser, not duplicated as DOM-shape tests.
"""
from copy import deepcopy
from hashlib import sha256
from unittest.mock import patch
import importlib.util
import json
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("hub_check", ROOT / "scripts/check_hub_site.py")
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)
import portfolio
import browse


class HubTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = CHECK.snapshot(ROOT)
        cls.canonical = json.loads(cls.files["sites.json"])
        cls.glossary = json.loads(cls.files["glossary.json"])
        cls.registry = CHECK.BUILD.load_registry(ROOT)
        cls.view = CHECK.site_view(ROOT)


    def test_portfolio_browse_paths_resolve_and_reader_pages_keep_their_addresses(self):
        idx = json.loads(self.files["portfolio.json"])
        self.assertEqual(idx["schema"], "will-cook-portfolio/1")
        browse, work, library = idx["browse"], idx["work"], idx["library"]
        for name, ids in browse.items():
            table = ("work" if name == "projects" else "library" if name in {"readers", "papers"}
                     else "videos" if name in {"short", "long", "earlier"} else "destinations")
            self.assertEqual(len(ids), len(set(ids)), name)
            self.assertLessEqual(set(ids), idx[table].keys(), name)
        self.assertLessEqual(set(idx["home"]["featured"]), set(browse["projects"]))
        self.assertEqual(set(browse["readers"] + browse["papers"]), set(library))
        self.assertEqual(set(browse["projects"]), {k for k, v in work.items() if v["section"] == "projects"})
        self.assertNotIn("euler-blow-up", browse["projects"])
        self.assertEqual(work["euler-blow-up"]["href"], "/work/euler-blow-up/")
        self.assertIn("riemann-hypothesis", browse["readers"])
        self.assertEqual(len(library["riemann-hypothesis"]["versions"]), 2)
        self.assertEqual(library["riemann-hypothesis"]["return_href"], "/library/#riemann-hypothesis")
        self.assertNotIn("link:lean-exposition-argument-map", browse["maps"])
        self.assertEqual(idx["destinations"]["link:lean-exposition-argument-map"]["canonical"], "map:qaoa-sk")
        self.assertEqual(set(library["vp-vnp"]["maps"]), {"map:vp-vnp:openai", "map:vp-vnp:anthropic"})
        self.assertIn("site:atlas", browse["maps"])
        self.assertLessEqual({"marketfill-audit", "weekly-markets", "month-swap-study"}, set(browse["projects"]))
        self.assertEqual(set(browse["repositories"]), {r["id"] for r in self.canonical["resources"]
            if r["type"] == "repository" and CHECK.CATALOGUE.public_location(r, "github")})
        self.assertEqual(idx["destinations"]["repo:mathlib4"]["repository_kind"], "contribution_fork")
        routes = set()
        for slug, item in work.items():
            self.assertIn(item["band"], idx["topics"])
            for step in item["steps"]:
                routes.add(step["route"])
                for link in [step, *step["more"]]:
                    dest = idx["destinations"][link["destination"]]
                    self.assertIn(slug, dest["projects"])
                if step["kind"] == "reader":
                    paper = library[step["library_id"]]
                    self.assertEqual(paper["format"], "reader")
                    self.assertIn(slug, paper["projects"])
                    self.assertIn(paper["id"], item["library_ids"])
        for rid, video in idx["videos"].items():
            routes.update(video["routes"])
            for pid in video["library_ids"]:
                self.assertIn(rid, library[pid]["videos"])
        pages = {}
        for route in routes:
            name, _, anchor = route.lstrip("/").partition("#")
            path = name + "index.html" if not name or name.endswith("/") else name
            if path not in pages:
                pages[path] = CHECK.Page(self.files[path].decode())
                self.assertIn("/library/", {a.get("href") for a in pages[path].all("a")})
            if anchor:
                self.assertIn(anchor, pages[path].ids, route)

    def test_transcripts_keep_edition_and_timing_and_only_name_the_readers_shown(self):
        idx = json.loads(self.files["portfolio.json"])
        films = idx["videos"]
        self.assertEqual(set(films), set().union(*(idx["browse"][k] for k in ("short", "long", "earlier"))))
        intro = films["film:short-introduction"]
        self.assertEqual((intro["transcript"]["cut_seconds"], intro["seconds"]), (95, 97))
        self.assertEqual(set(films["film:long-lean-readers"]["library_ids"]),
                         {"qaoa-sk", "quartic", "contextual-embeddings"})
        hrefs = {a.get("href") for a in CHECK.Page(self.files["all.html"].decode()).all("a")}
        for rid, film in films.items():
            text = film["transcript"]
            if text["scope"] == "unavailable":
                self.assertIsNone(text["href"])
                continue
            self.assertIn(text["href"], hrefs)
            if text["scope"] == "machine_cut":
                self.assertEqual(sha256(self.files[text["href"].lstrip("/")]).hexdigest(), text["sha256"])
            else:
                self.assertEqual(text["video_href"], film["href"])
        hits = list(portfolio.search(idx, "one file is on the right"))
        self.assertEqual([(h["id"], h["scope"]) for h in hits], [("film:long-lean-readers", "machine_cut")])

    def test_rejects_an_unclassified_stop_wrong_reader_or_dangling_film(self):
        for change, error in (({"surface": None}, "Classify"), ({"library_id": "missing"}, "missing from"),
                              ({"library_id": "vp-vnp"}, "does not match")):
            raw = portfolio.front.load(ROOT)
            stop = next(s for e in raw["entries"] for s in e["stops"] if s.get("library_id") == "euler")
            stop.update(change)
            with patch.object(portfolio.front, "load", return_value=raw), self.assertRaisesRegex(ValueError, error):
                portfolio.build(self.canonical)
        raw = portfolio.front.load(ROOT)
        raw["video_reading"]["film:missing"] = ["quartic"]
        with patch.object(portfolio.front, "load", return_value=raw), self.assertRaisesRegex(ValueError, "video reading"):
            portfolio.build(self.canonical)

    def test_refuses_unpublished_or_unmatched_sources(self):
        for url in ("javascript:void(0)", "//host", "/%2e%2e/private", "https://localhost/file", "file:///file"):
            with self.assertRaises(ValueError):
                portfolio.checked_url(url)
        bad = deepcopy(self.canonical)
        next(r for r in bad["resources"] if r["id"] == "repo:weekly-markets")["publications"][0]["state"] = "draft"
        with self.assertRaisesRegex(ValueError, "Unpublished URL"):
            portfolio.build(bad)
        sources = json.loads(self.files[portfolio.SNAPSHOT])
        sources["library"]["papers"].append(sources["library"]["papers"][0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            portfolio.build(self.canonical, sources=sources)
        sources = json.loads(self.files[portfolio.SNAPSHOT])
        text = next(iter(sources["transcripts"].values()))
        text["video_href"] = "https://www.youtube.com/watch?v=AAAAAAAAAAA"
        with self.assertRaisesRegex(ValueError, "Invalid release transcript"):
            portfolio.build(self.canonical, sources=sources)
        sources = json.loads(self.files[portfolio.SNAPSHOT])
        sources["transcripts"]["AAAAAAAAAAA"] = sources["transcripts"].pop(next(iter(sources["transcripts"])))
        with self.assertRaisesRegex(ValueError, "Unmatched transcript"):
            portfolio.build(self.canonical, sources=sources)

    def test_sync_requires_the_correct_upload_hash_and_library_anchor(self):
        sources = json.loads(self.files[portfolio.SNAPSHOT])
        video, text = next(iter(sources["transcripts"].items()))
        paper = next(p for p in sources["library"]["papers"] if not p["here"])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "index.html").write_text(f'<a id="{paper["id"]}" href="{paper["href"]}">Read</a>')
            (root / "catalog.json").write_text(json.dumps({"schema": "library-catalog/3", "papers": [paper]}))
            source = {**text, "url": text["video_href"], "path": "transcripts/example.txt",
                      "sha256": sha256(b"verified").hexdigest()}
            index = {"schema": "plectis_film_transcript_index_v1",
                     "films": [source, {**source, "url": "https://www.youtube.com/watch?v=AAAAAAAAAAA"}]}
            (root / "index.json").write_text(json.dumps(index))
            (root / "example.txt").write_bytes(b"verified")
            self.assertEqual(list(portfolio.extract(root, root, self.canonical)["transcripts"]), [video])
            (root / "example.txt").write_bytes(b"other")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                portfolio.extract(root, root, self.canonical)
            (root / "index.html").write_text("")
            with self.assertRaisesRegex(ValueError, "does not reach"):
                portfolio.extract(root, root, self.canonical)

    def test_browse_is_self_describing_and_every_item_resolves_to_a_detail(self):
        data = json.loads(self.files["browse.json"])
        graph = json.loads(self.files["portfolio.json"])
        self.assertEqual(data, browse.listing(graph))
        self.assertEqual(len(data["items"]), len({r["key"] for r in data["items"]}))
        self.assertEqual(len(data["items"]), sum(map(len, graph["browse"].values())))
        for row in data["items"]:
            table = data["formats"][row["format"]]["table"]
            self.assertEqual(row["key"], table + "/" + row["id"])
            self.assertEqual(graph[table][row["id"]]["href"], row["href"])
            self.assertTrue(row["title"] and row["summary"] and row["subjects"])
            self.assertLessEqual(set(row["subjects"]), data["subjects"].keys())
            if row.get("image"):
                self.assertIn(row["image"].lstrip("/"), self.files)
        self.assertIn("map:vp-vnp:anthropic", {r["id"] for r in browse.select(data, subject="maths", format="map")})
        self.assertEqual({r["id"] for r in browse.select(data, subject="finance") if r["format"] == "project"},
                         {"weekly-markets", "marketfill-audit"})
        experiments = browse.select(data, subject="models", work_type="experiment", has="run-guide")
        self.assertEqual({r["id"] for r in experiments}, {"month-swap-study", "zenith", "pairwise-accuracy", "sponsorship-labels"})
        self.assertTrue(all(r["run_guide"].startswith("https://github.com/") for r in experiments))
        self.assertNotIn("map", graph["work"]["codemap"]["formats"])
        self.assertIn("map", graph["work"]["vp-vnp"]["formats"])
        self.assertEqual(self.files["docs/inventory.md"].decode(), browse.inventory(graph, data))

    def test_profiles_bind_actions_to_existing_stops_and_use_controlled_terms(self):
        idx = json.loads(self.files["portfolio.json"])
        for row in idx["work"].values():
            first = row["first"]
            target = next(s for s in row["steps"] if s["id"] == first["step"])
            self.assertEqual(idx["destinations"][target["destination"]]["href"], first["href"])
            self.assertEqual(target["route"], first["route"])
        for change in ({"first": {"step": "gone", "action": "Go"}}, {"subjects": ["unclassified"]},
                       {"work_type": "video"}, {"overview": ""}):
            raw = portfolio.front.load(ROOT)
            raw["entries"][0].update(change)
            with patch.object(portfolio.front, "load", return_value=raw), self.assertRaises(ValueError):
                portfolio.build(self.canonical)

    def test_v3_load_retains_the_canonical_record(self):
        self.assertEqual(self.registry["_canonical_v3"], self.canonical)
        self.assertEqual(self.registry["schema"], "will_cook_site_family_v2")
        self.assertEqual(len(self.registry["films"]), 38)
        self.assertEqual(len(self.registry["sites"]) + len(self.registry["projects"]), 15)

    def test_graph_and_structured_data_do_not_publish_preview_films(self):
        before = CHECK.BUILD.render_catalogue(self.registry, self.glossary)
        structured = CHECK.BUILD.structured_data(self.registry)
        old = CHECK.BUILD.PREVIEW
        try:
            CHECK.BUILD.PREVIEW = True
            self.assertEqual(CHECK.BUILD.render_catalogue(self.registry, self.glossary), before)
            self.assertEqual(CHECK.BUILD.structured_data(self.registry), structured)
        finally:
            CHECK.BUILD.PREVIEW = old
        videos = [n for n in json.loads(before)["nodes"] if n["type"] == "video"]
        canonical_videos = [r for r in self.canonical["resources"] if r["type"] == "video"]
        published = sum(bool(CHECK.CATALOGUE.public_location(r, "youtube")) for r in canonical_videos)
        self.assertEqual(sum(n["publicly_available"] for n in videos), published)
        self.assertEqual(len(videos), len(canonical_videos))

    def test_the_portable_package_matches_its_sources_and_links(self):
        self.assertEqual(CHECK.validate(self.files, prototype=True), [])

    def test_outputs_include_the_full_static_catalogue_and_metadata(self):
        outputs = CHECK.BUILD.outputs(self.registry, self.glossary, include_redirects=False)
        self.assertTrue({"index.html", "all.html", "catalogue.json", "structured-data.jsonld"}.issubset(outputs))
        static = CHECK.Page(outputs["all.html"])
        # One row per project page, and every project id the earlier page used is still an anchor.
        self.assertTrue({"project-" + p["slug"] for p in self.canonical["projects"]} <= set(static.ids))
        self.assertTrue({"project-" + e["slug"] for e in json.loads(self.files["front.json"])["entries"]} <= set(static.ids))
        self.assertEqual(sum(x.startswith("film-") for x in static.ids), 38)
        self.assertEqual(sum(x.startswith("term-") for x in static.ids), 61)
        self.assertFalse(any(path.startswith("plectis/") for path in outputs))

    def test_six_doors_cover_known_projects_and_all_nine_topic_aliases(self):
        self.assertEqual(len(self.view["config"]["doors"]), 6)
        self.assertEqual(len(self.view["config"]["topic_aliases"]), 9)
        self.assertEqual(CHECK.validate_projection(self.view, self.canonical), [])
        bad = deepcopy(self.view)
        bad["config"]["doors"][0]["projects"].append("missing-project")
        self.assertTrue(any("unknown project" in error for error in CHECK.validate_projection(bad, self.canonical)))

    def test_every_video_website_and_repository_is_reached_from_a_question(self):
        # A question page links each project; a project page lists every video,
        # website route and repository the project has (explore.js everything()).
        doors = self.view["config"]["doors"]
        reached = {pid for d in doors for pid in d["projects"]}
        self.assertEqual(reached, set(self.view["projects"]))
        films = {fid for pid in reached for fid in self.view["projects"][pid]["films"]}
        intro = set(self.registry["intro"]["films"])
        self.assertEqual(films | intro, set(self.view["films"]))
        repos = {r["id"] for pid in reached for r in self.view["projects"][pid]["repo_records"]}
        contributed = {c["repo"] for c in self.registry["contributions"]}
        listed = {r["id"] for r in self.registry["repos"]}
        self.assertEqual(listed - repos - contributed, set())
        for pid in reached:
            p = self.view["projects"][pid]
            if pid in {"agent-trace", "one-checkout", "safety-core", "codemap", "funnel", "narration-ir"}:
                continue
            self.assertTrue(p.get("url"), pid + " has no website address")
        # Website-only projects can open directly. A project with videos starts with a short that leads to a full video.
        for d in doors:
            for pid in d["projects"]:
                project = self.view["projects"][pid]
                if not project["films"]:
                    self.assertTrue(project.get("url"), pid + " has neither videos nor a website")
                    continue
                shorts = [self.view["films"][f] for f in project["films"]
                          if self.view["films"][f]["format"] == "short"]
                self.assertTrue(shorts, pid + " has no short video")
                self.assertTrue(any(s.get("leads_to") for s in shorts), pid + ": no short video leads to a full video")

    def test_a_planned_video_cannot_gain_a_fake_playable_url_in_the_view(self):
        bad = deepcopy(self.view)
        canonical = deepcopy(self.canonical)
        planned = next(r for r in canonical["resources"] if r["id"] == "film:short-quartic")
        youtube = next(p for p in planned["publications"] if p["platform"] == "youtube")
        youtube.update(state="in_preparation", url=None)
        bad["films"]["short-quartic"]["youtube"] = "https://www.youtube.com/watch?v=AAAAAAAAAAA"
        self.assertTrue(any("invented or changed public video URL" in error
                            for error in CHECK.validate_projection(bad, canonical)))

    def test_a_dropped_continuation_is_detected(self):
        bad = deepcopy(self.view)
        bad["films"]["short-quartic"]["leads_to"] = []
        self.assertTrue(any("omitted or changed continuation" in error
                            for error in CHECK.validate_projection(bad, self.canonical)))

    def test_static_access_cannot_drop_a_public_resource(self):
        files = dict(self.files)
        resource = next(r for r in self.canonical["resources"] if r["id"] == "paper:quartic-original")
        url = CHECK.CATALOGUE.public_location(resource)["url"]
        files["all.html"] = files["all.html"].replace(('href="' + url + '"').encode(), b'href="#removed"')
        self.assertTrue(any("public resource not linked: paper:quartic-original" in error
                            for error in CHECK.validate(files, prototype=True, check_generated=False)))

    def test_remote_assets_and_embedded_players_are_rejected(self):
        page = self.files["index.html"].decode().replace("</main>", '<iframe src="https://example.org/player"></iframe></main>')
        self.assertIn('src="/assets/front.js?', page)
        page = page.replace('src="/assets/front.js?', 'src="https://example.org/front.js?')
        errors = CHECK.validate_page("index.html", page, prototype=True)
        self.assertTrue(any("embedded player" in error for error in errors))
        self.assertTrue(any("another host" in error for error in errors))

    def test_no_page_frames_a_player(self):
        page = self.files["index.html"].decode()
        self.assertEqual(CHECK.validate_page("index.html", page, prototype=True), [])
        for name in ("all.html", "work/zenith/index.html"):
            framed = self.files[name].decode().replace("frame-src 'none'", "frame-src https://www.youtube.com")
            self.assertTrue(any("frame-src 'none'" in error
                                for error in CHECK.validate_page(name, framed, prototype=True)))
        # The home page frames YouTube's player for the introduction, and nothing else.
        # The home page's HTML holds no frame; its Play control names YouTube's player, which the script adds on a press.
        self.assertEqual(page.count("<iframe"), 0)
        self.assertIn('data-embed="https://www.youtube.com/embed/', page)
        other = page.replace("frame-src https://www.youtube.com", "frame-src https://example.org")
        self.assertTrue(any("content security policy" in error for error in CHECK.validate_page("index.html", other, prototype=True)))
        framed = page.replace("</main>", '<iframe src="https://www.youtube.com/embed/AAAAAAAAAAA?rel=0"></iframe></main>')
        self.assertTrue(any("embedded player" in error for error in CHECK.validate_page("index.html", framed, prototype=True)))

    def test_home_and_project_pages_reach_every_current_video_website_and_repository(self):
        self.assertEqual(CHECK.validate_landing(self.files, self.view), [])
        short = self.view["films"]["short-quartic"]["youtube"].encode()
        broken = {name: (data.replace(short, b"#gone") if name.endswith(".html") else data) for name, data in self.files.items()}
        self.assertTrue(any("current video not linked: short-quartic" in error for error in CHECK.validate_landing(broken, self.view)))
        extra = dict(self.files)
        extra["assets/front/loops/unused-s.mp4"] = b""
        self.assertTrue(any("no page uses" in error for error in CHECK.validate_landing(extra, self.view)))
        # The map is a list of links without its script: one tile for each project, each to a project page that exists,
        # and no picture depends on YouTube (posters, plates and loops are this repository's own files).
        page = self.files["index.html"].decode()
        parsed = CHECK.Page(page)
        tiles = [a.get("href") for a in parsed.all("a") if a.get("class") == "tile__more"]
        # A card opens the thing itself: no card on the home page leads to another page of this site.
        cards = {"tile", "tile tile--extra", "lead", "book__open", "plate__open", "film__open"}
        opened = [a.get("href") for a in parsed.all("a") if a.get("class") in cards]
        self.assertGreaterEqual(len(opened), 40)
        self.assertEqual([h for h in opened if not h.startswith(("https://", "/library/")) or "/all.html" in h or "github.io/work/" in h], [])
        entries = json.loads(self.files["front.json"])["entries"]
        # Reading pages are rows on the Library shelf; every other entry is a project tile.
        self.assertEqual(len(tiles), sum(entry.get("section") != "reading" for entry in entries))
        self.assertGreaterEqual(len(entries), 21)
        # One page, five shelves: every row of browse.json can be opened from the home page.
        browse = json.loads(self.files["browse.json"])
        hrefs = {a.get("href") for a in parsed.all("a")}
        missing = [row["key"] for row in browse["items"] if row["href"] not in hrefs and row.get("action_href") not in hrefs]
        self.assertEqual(missing, [])
        for shelf in ("map", "library", "maps", "videos", "code"):
            self.assertIn(shelf, parsed.ids)
        # Every row that the subject filter can hide names subjects from the shared vocabulary.
        named = set(re.findall(r'data-s="([^"]*)"', page))
        self.assertTrue(named and all(set(value.split()) <= set(browse["subjects"]) for value in named))
        self.assertTrue(all(href.lstrip("/") + "index.html" in self.files for href in tiles))
        self.assertNotIn("ytimg", page)

    def test_featured_research_links_to_the_paper_supplement_and_code(self):
        index = json.loads(self.files["portfolio.json"])
        study = index["work"]["pairwise-accuracy"]
        steps = {s["id"]: index["destinations"][s["destination"]]["href"] for s in study["steps"]}
        self.assertEqual(study["primary"], steps["paper"])
        self.assertIn("paper:pairwise-accuracy", index["browse"]["studies"])
        # A paper can rotate out of New without breaking its permanent register links.
        register = self.files["all.html"].decode().split('id="project-pairwise-accuracy"', 1)[1].split("</ul>", 1)[0]
        self.assertEqual([a["href"] for a in CHECK.Page(register).all("a")],
                         [steps["paper"], steps["supplement"], steps["code"]])
        page = self.files["index.html"].decode()
        section = page.split('id="new"', 1)[1].split("</section>", 1)[0]
        entries = json.loads(self.files["front.json"])["intro"]["newest"]["items"]
        for item, card in zip(entries, section.split("</li>")):
            if "work" not in item:
                continue
            work = index["work"][item["work"]]
            by_id = {s["id"]: index["destinations"][s["destination"]] for s in work["steps"]}
            links = [by_id[key]["href"] for key in item.get("links", [])]
            self.assertEqual([a["href"] for a in CHECK.Page(card).all("a")], [work["primary"], *links])
            self.assertIn(item["picture"] + "-640.webp", card)
            if work["primary"].endswith(".pdf"):
                self.assertIn("PDF", card)
                self.assertNotIn(">Website<", card)

    def test_every_project_page_has_the_same_way_back_and_around(self):
        front = json.loads(self.files["front.json"])
        slugs = [entry["slug"] for entry in front["entries"]]
        home = CHECK.Page(self.files["index.html"].decode())
        # The home page leads with the three projects the introduction uses, then lists every project by group.
        leads = [a.get("href") for a in home.all("a") if a.get("class") == "lead"]
        work = json.loads(self.files["portfolio.json"])["work"]
        self.assertEqual(leads, [work[e["slug"]]["primary"] for e in front["entries"] if e.get("start")])
        self.assertEqual(len(leads), 3)
        # Each featured card opens the primary resource directly.
        new = [a.get("href") for a in home.all("a") if a.get("class") == "lead lead--new"]
        library = json.loads(self.files["portfolio.json"])["library"]
        named = [work[i["work"]]["primary"] if "work" in i else library[i["library"]]["href"] for i in front["intro"]["newest"]["items"]]
        self.assertEqual(new, named)
        self.assertIn("new", home.ids)
        for band in front["bands"]:
            self.assertIn("band-" + band["id"], home.ids)
        for index, entry in enumerate(front["entries"]):
            page = CHECK.Page(self.files["work/" + entry["slug"] + "/index.html"].decode())
            hrefs = [a.get("href") for a in page.all("a")]
            # Back to the whole map, to this project's group, and to the projects either side, in the map's order.
            self.assertIn("/#map", hrefs)
            self.assertIn("/#band-" + entry["band"], hrefs)
            steps = {a.get("rel"): a.get("href") for a in page.all("a") if a.get("rel") in {"prev", "next"}}
            self.assertEqual(steps.get("prev"), "/work/" + slugs[index - 1] + "/" if index else None)
            self.assertEqual(steps.get("next"), "/work/" + slugs[index + 1] + "/" if index + 1 < len(slugs) else None)
            # Every other project is one link away, and the filled control opens one of this project's own stops.
            self.assertTrue({"/work/" + slug + "/" for slug in slugs} <= set(hrefs))
            main = [a.get("href") for a in page.all("a") if a.get("class") == "go__main"]
            self.assertEqual(len(main), 1 if entry.get("primary") else 0)
            self.assertTrue(all(hrefs.count(href) >= 2 for href in main))

    def test_every_video_has_a_page_and_a_stop_to_arrive_at(self):
        front = json.loads(self.files["front.json"])
        self.assertEqual(len(front["videos"]), 24)
        missing = dict(self.files)
        del missing["work/agent-trace/index.html"]
        self.assertTrue(any("page that does not exist" in error for error in CHECK.validate_landing(missing, self.view)))
        moved = dict(self.files)
        moved["work/funnel/index.html"] = moved["work/funnel/index.html"].replace(b'id="long"', b'id="elsewhere"')
        self.assertTrue(any("missing stop" in error for error in CHECK.validate_landing(moved, self.view)))
        # Old addresses still land: every project the earlier page listed keeps its anchor on the home page.
        home = CHECK.Page(self.files["index.html"].decode())
        for pid in self.view["projects"]:
            self.assertIn("p-" + pid, home.ids)

    def test_a_stray_brace_in_the_stylesheet_is_caught(self):
        sheet = self.files["assets/front.css"].decode()
        self.assertEqual(CHECK.stylesheet_errors("assets/front.css", sheet), [])
        # A stray closing brace once made browsers drop the rule after it: the page-to-page transition.
        broken = sheet.replace("@view-transition { navigation: auto; }", "}\n@view-transition { navigation: auto; }", 1)
        self.assertTrue(any("never opened" in error for error in CHECK.stylesheet_errors("assets/front.css", broken)))
        self.assertTrue(any("@view-transition" in error
                            for error in CHECK.stylesheet_errors("assets/front.css", sheet.replace("@view-transition { navigation: auto; }", "", 1))))

    def test_host_wide_crawling_and_project_ownership_are_preserved(self):
        files = dict(self.files)
        files["robots.txt"] += b"Disallow: /plectis-atlas/\n"
        files["plectis-atlas/index.html"] = b"<h1>Wrong repository</h1>"
        errors = CHECK.validate(files, prototype=True, check_generated=False)
        self.assertTrue(any("project crawling" in error for error in errors))
        self.assertTrue(any("own repositories" in error for error in errors))

    def test_index_reads_staged_bytes_and_staged_deletions(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / "sites.json").write_text("staged catalogue")
            (root / "removed.txt").write_text("staged then removed")
            CHECK.git(root, "add", "sites.json", "removed.txt")
            (root / "sites.json").write_text("unstaged repair")
            CHECK.git(root, "rm", "--cached", "--", "removed.txt")
            staged = CHECK.snapshot(root, index=True)
            working = CHECK.snapshot(root)
            self.assertEqual(staged["sites.json"], b"staged catalogue")
            self.assertEqual(working["sites.json"], b"unstaged repair")
            self.assertNotIn("removed.txt", staged)
            self.assertIn("removed.txt", working)
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(ValueError, "Git checkout"):
                CHECK.snapshot(Path(temporary), index=True)

    @unittest.skipUnless(shutil.which("node"), "Node is optional; needed for pure navigation checks")
    def test_navigation_preserves_reader_result_shared_and_deep_routes(self):
        script = r'''
const assert = require('node:assert/strict');
const fs = require('node:fs');
const M = require(process.argv[1]);
const d = JSON.parse(fs.readFileSync(0,'utf8'));
for (const id of ['short-sk-website','short-quartic-reader','short-proof-reader']) {
  assert.deepEqual(M.onward(d,d.films[id]).map(f=>f.id),['long-lean-readers']);
}
assert.equal(Object.values(d.films).reduce((n,f)=>n+M.onward(d,f).length,0),18);
const multiple=JSON.parse(JSON.stringify(d));
multiple.films['short-quartic'].leads_to.push('long-funnel');
assert.equal(M.onward(multiple,multiple.films['short-quartic']).length,2);
assert.equal(M.lead(d,M.resolve(d,'#p=quartic&film=short-quartic')).id,'short-quartic');
assert.equal(M.lead(d,M.resolve(d,'#p=quartic&via=proofs')).id,'short-quartic-reader');
for (const [pid,expected] of [['quartic','short-quartic-reader'],['lean-exposition','short-sk-website'],['proof-reader','short-proof-reader']]) {
  const state=M.resolve(d,M.routeForFilm(d,pid,'long-lean-readers'));
  assert.equal(state.id,pid); assert.equal(state.via,'proofs'); assert.equal(M.lead(d,state).id,expected);
}
for (const [pid,fid,taster] of [['quartic','quartic-query','short-quartic'],['lean-exposition','sk-no-gap','short-sk-no-gap']]) {
  const state=M.resolve(d,M.routeForFilm(d,pid,fid));
  assert.equal(state.via,'proofs'); assert.equal(M.lead(d,state).id,taster);
}
assert.equal(M.resolve(d,'#t=quantum').id,'quartic');
assert.equal(M.resolve(d,'#d=testing').view,'door'); assert.equal(M.resolve(d,'#d=research').id,'maths');
for (const alias of Object.keys(d.config.topic_aliases)) assert.notEqual(M.resolve(d,'#t='+alias).view,'home');
for (const [name,id] of [['Proof Reader','proof-reader'],['Lean Exposition','lean-exposition'],['Plectis Mathematics','maths'],['Code Map','codemap']]) {
  assert(M.search(d,name).some(p=>p.id===id));
}
assert.equal(M.published(d.films['short-quartic']),true);
assert.equal(M.earlier(d,d.films['introduction']),true);
assert.equal(M.earlier(d,d.films['introduction-v2']),true);
process.stdout.write('shared/result/deep routes, all continuations, aliases and live states passed\n');
'''
        result = subprocess.run(["node", "-e", script, str(ROOT / "assets/explore-model.js")],
                                input=json.dumps(self.view), text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
