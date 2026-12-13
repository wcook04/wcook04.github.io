# Build the next home page from the portfolio

## Start small and follow a record

Open the generated [inventory](inventory.md) to read what each project does, see the first useful action and check the evidence and credit. For a frontend, [browse.json](../browse.json) gives one short row per browsing choice. Use [portfolio.json](../portfolio.json) when a person asks for detail. Both are generated together. Neither is required to display the current static site.

The three questions below are independent.

| Question | Field | Example |
| --- | --- | --- |
| What is the work? | `work_type` | An audit, experiment, method, research result, publication, map, reader, tool or collection |
| What is it about? | `subjects` | Mathematics and physics can both apply to one work. Use the supplied labels. |
| What can I open? | `format` and `has` | A project can have a short film, paper, interactive reader, map and code. The live map also has a direct row. |

The schema tag is `will-cook-browse/1`. Each item has a globally unique `key`, an `id` within its source table, a title, a summary, subjects, format, URL in `href`, and related formats in `has`. Keep the key intact. An audit and its reader can share an ID. Use `formats[row.format].table` and `row.id` to open the full record. Resolve `image` from the home origin only when present.

A project’s `action` and `action_href` lead straight to a specific example. The detailed record adds `first.route` for its place on the project page. Use `has: run-guide` for documented replay instructions. It says where to find the instructions and makes no assertion about a fresh reproduction. The repository filter is broader and includes sites that only publish files. CodeMap is a local tool, so its project offers the demonstration videos. It has no public map action.

For a reading choice, `format` distinguishes a reader from a paper link. The `material` field identifies the underlying work, such as a technical standard, an essay pair or a benchmark study. A visitor can open the essay reasoning map without following the home page’s topic order. Earlier films stay behind the `earlier` filter. Resolve their duration and original format in `videos`.

These queries run locally and print one JSON record per match.

```sh
python3 scripts/portfolio.py --subject maths --format map
python3 scripts/portfolio.py --format reader --has search
python3 scripts/portfolio.py --subject models --work-type experiment --has run-guide
python3 scripts/portfolio.py --subject finance --format project
```

The same query in a frontend needs no extra service. For example, to find the maps and then open one detail record at build time, use the two generated files.

```js
const maps = browse.items.filter(item =>
  item.format === "map" && item.subjects.includes("maths")
)
const selected = maps[0]
const detail = portfolio[browse.formats[selected.format].table][selected.id]
```

For new work, choose a `work_type`, one or more `subjects`, a short `overview` that names what the work is, and a `first` action tied to a real step. Put the outcome and its boundary in `claim` and `limit`. Record a replay guide only where someone can follow instructions for that experiment. A library entry carries its own `material`, `subjects` and `start`. Named external maps need an ID, role, action and address. The [browse builder](../scripts/browse.py) owns the vocabulary and creates the inventory. Keep group names from the introduction video separate from these subject filters.

**Euler blow-up** has one reading entry. A visitor can read the authors’ paper, follow the adapted edition or open the argument map. There is still a [project page](../work/euler-blow-up/index.html) for links people already have. The next home page can offer a single Library link and let the entry carry the choices.

**MarketFill Audit** starts with a different question. Could a recorder have seen the price a backtest used? The evidence is a replay in a repository. Show the observation with its limits. The sample covers 49.7 seconds on one recorder. It measures when prices were available. It says nothing about profit.

## Choose how much to show

1. Begin with the introduction, the few items in `home.featured`, and direct ways to watch, read, explore a map or open code. The library has its own address in `home.library`. Keep it reachable from any page.
2. For a visitor who chooses a format, follow just that list in `browse`. Use the topic names in `topics` to narrow the projects. A standalone reader can have no associated project or film.
3. For a visitor who chooses a project, start with its `line` and `primary` action. Use `claim`, `limit` and credit together. Reveal ordered `steps` and then a step’s `more` links as needed. A link from a video should still land on its exact step.
4. Leave complete lists, transcripts, contributions and earlier work in [Every link](../all.html). Preserve ordinary links, keyboard access and history. A fullscreen map needs room for the map. Link to the actual map with its query and fragment intact.

The home page now prints one shelf per format from this index: Projects, Library, Maps and tools, Videos and Code, under one subject filter. [The home page guide](front.md) has the rules. The grouped project tiles still follow the introduction video. Counts come from the data and will change.

## Read the index

The schema tag is `will-cook-portfolio/1`. All lists under `browse` contain keys, in display order. Resolve the keys through the named table. Keep identifiers opaque.

| Browse list | Resolve in | How to use the result |
| --- | --- | --- |
| `projects` | `work` | One item per project. Reading-only pages stay addressable in `work` under `section: reading`. |
| `short`, `long`, `earlier` | `videos` | Watch the upload at `href`, or use `routes` to resume in context. Earlier versions have their own IDs. |
| `readers`, `papers` | `library` | Open `href`, offer `versions` with their own labels and show `credits`. A paper link may go straight to a PDF. |
| `maps`, `tools`, `collections`, `studies`, `publications` | `destinations` | Open the resource directly. Use `context` for short labels such as “Argument map”. |
| `repositories` | `destinations` | Filter by `repository_kind`. Keep `own`, `contribution_fork`, `earlier` and `retired` distinct. Preserve `upstream` for forks. |

Use `work[slug].href` as given. Some work has an anchor in the register. Do not construct a project URL from a slug. A step’s `route` opens its place on the site. Its `destination` looks up the actual target. Poster, picture and loop paths start at the repository root. Resolve them relative to the home origin even on nested pages. An absent picture or video needs no placeholder.

For example, a build can print all the ways into a reader using only the index.

```python
import json
from pathlib import Path

data = json.loads(Path("portfolio.json").read_text())
for slug, item in data["work"].items():
    for step in item["steps"]:
        if step["kind"] == "reader":
            entry = data["library"][step["library_id"]]
            target = data["destinations"][step["destination"]]
            print(step["route"], target["href"], entry["return_href"])
```

A reader’s `return_href` points to its stable library anchor. A locally hosted reader has `here: true`. Only an entry with a `search` URL has indexed statements or declarations. The other entries support title, author and summary search. A `map` is optional. An older address can lead to the same work as a newer reader. Keep the version labels and original addresses, especially for the two Riemann accounts. These describe a proposed proof.

## Find what a video says

Run these from the home repository. Search is case-insensitive. It prints the first matching line per record and per available transcript as JSON lines. The second search adds the released transcript directory and checks the file hashes.

```sh
python3 scripts/portfolio.py
python3 scripts/portfolio.py --search 'one file is on the right'
python3 scripts/portfolio.py --search 'proof' --transcripts "$TRANSCRIPTS"
```

Each video carries its YouTube ID, duration in seconds, edition, summary, any chapters, continuations, related work and reading. The transcript object says which words are available.

| Scope | What the text can support |
| --- | --- |
| `machine_cut` | Machine text of the recorded cut. The introduction cut runs 95 seconds and the upload runs 97. Keep `cut_seconds` separate from `seconds`. |
| `edited_reading_transcript` | An edited reading copy matched by upload ID. Keep its scope note. |
| `selected_source_machine_transcript` | Machine text of a selected recording. Check the scope note before quoting. |
| `unavailable` | No verified text in these sources. Hide the transcript action. |

A line number locates text in the file. For exact timing or wording, check the recording. Follow the project’s primary evidence for research claims. A similarly named upload may be a different edit.

## Change or refresh the data

| Change | Edit here |
| --- | --- |
| Publication, release state, URL, duration, repository owner, relationship | [sites.json](../sites.json), schema v3 |
| Project order, short explanation, credit, limitations, steps, reader IDs and specific film examples | [front.json](../front.json) |
| Reader, external paper, edition, library credit, search file | The library builder’s `scripts/build_library_index_assets/papers.json` and the relevant instance. Regenerate the [library catalogue](https://wcook04.github.io/library/catalog.json). |
| Recorded cut | [Recorded transcripts](../content/transcripts/) using the resource slug and the cut’s original header |
| Released reading copy | The [public transcript index](https://wcook04.github.io/practical-formal-verification/transcripts/index.json) and its text file |
| Joins, format lists, searches and source checks | [scripts/portfolio.py](../scripts/portfolio.py) |
| Rendered pages, register, generated guides | [front.py](../scripts/front.py), [register.py](../scripts/register.py) and [build_hub.py](../scripts/build_hub.py) |

Give a website step a `surface`. For a reader, add the catalogue’s `library_id`. Use `reader_aliases` only for verified older addresses. Use `video_reading` to record the specific examples in a film when the library’s versions and the reader’s linked video do not supply them. Adding an edition to a project must never change what an older film covered.

Use `additional` for released work that has evidence and no standalone page. Supply a name, a question or line, a bounded claim, its limit, any credit and the ordered resource IDs. Use an existing band or add a named band. Keep drafts and unpublished locations out of this public repository.

A normal build uses the committed [public source extract](../content/public-sources.json). To compare it with newer editions, set `LIBRARY` to the built library root and `TRANSCRIPTS` to the public directory containing `index.json` and the text files. Use complete outputs including map pages and search files. Inspect the source changes before using `--write`.

```sh
python3 scripts/portfolio.py --library "$LIBRARY" --transcripts "$TRANSCRIPTS"
python3 scripts/portfolio.py --library "$LIBRARY" --transcripts "$TRANSCRIPTS" --write
git diff -- content/public-sources.json
python3 scripts/build_hub.py
python3 -m unittest discover -s tests -p 'test_*.py'
python3 scripts/check_hub_site.py
```

The comparison checks library anchors, local readers, search identities, exact YouTube IDs and transcript digests. Review external links separately. New editions and new targets still need a release in their own repositories. Recheck the landing page, the library search, the reader’s return link, and a saved deep link at phone and desktop widths.

The other generated files still serve existing consumers. [catalogue.json](../catalogue.json) contains the resource graph and glossary. [family.json](../family.json) is the older v2 view copied by sibling sites. [Structured data](../structured-data.jsonld) describes the site for search engines.
