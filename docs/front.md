# The home page and the project pages

How the front of the site is designed and the rules it follows. The builder is
[`scripts/front.py`](../scripts/front.py). Its words and order are in
[`front.json`](../front.json); addresses and video lengths come from `sites.json`.
Its look and behaviour are `assets/front.css`, `assets/front.js` and
`assets/front-init.js`. Change the data or the builder, then run
`python3 scripts/build_hub.py`. Never edit `index.html` or `work/*/index.html` by hand.

## The home page is one page with five shelves (13 December 2026)

Everything a visitor can open is on the home page, sorted by what it is. The shelves
are printed by [`scripts/shelves.py`](../scripts/shelves.py) from the portfolio index
([portfolio guide](portfolio.md)), so the page and the index cannot disagree. A test
fails if any row of `browse.json` cannot be opened from the home page.

| Shelf | Address | Holds | How it is set |
| --- | --- | --- | --- |
| Projects | `/#map` | Three places to start, then every project by group. Reading pages are not here. | Video stills, five to a row on a wide screen |
| Library | `/#library` | Every paper, reader, essay, benchmark study and study report | The real page or the paper's first page, with a serif title; the two lead papers large |
| Maps and tools | `/#maps` | Full-screen maps, online tools, the Proof Reader collection, then the argument maps inside readers | Pictures of the real map; the first two larger |
| Videos | `/#videos` | Short videos with their full video, transcript and project; full videos; earlier versions | Posters with the running time on them |
| Code | `/#code` | Repositories: mine, contributions to other people's projects, earlier work | The repository's name beside its project's picture |

The **New** row sits immediately below the shelf links. In `front.json`, each
`intro.newest` item names a `work` or `library` row and its picture. The card opens
the primary resource directly. A featured paper uses the PDF label from its
project and can list other step IDs in `links` for the supplement and code.
The sponsorship labels study is first (Will, 25 December 2026: "Put it first"). Its card
opens the study's website and shows one recorded case from it: the customer's request
and the summary of the model's reasoning, framed by `tools_and_studies.json`. The pairwise
accuracy study is no longer in this row. It stays on the Library shelf and in `all.html`.
A reader named in `intro.library_open` stays beside the Library’s lead papers.

Rules the shelves follow:

- **The header is the same on every page and on every sister site.** The first thing in
  it, top left, is the plait and "Will Cook", and it opens this home page. Its links are
  the five shelves and About. Every link (`all.html`) and the library's statement search
  (`/library/`) are in the footer of every page.
- **The library's catalogue is the Library shelf.** `/library/` stays for searching
  statements and Lean names inside the papers, and each reader's return address
  `/library/#<id>` keeps working. A reader is listed once, on the Library shelf. Its old
  project tile address (`#p-<alias>`) lands on its library row.
- **The first screen has few things on it.** The stage is the sentence, one line under it, two quiet links
  (the Funnel video and the CV) and the introduction. Under it is one row: five links to the five shelves,
  each with its count from the index and no sentence, and one button, Filter by subject. Will, 13 December
  2026: the first screen had "too much going on", so nothing else goes there.
- **One subject filter for every shelf.** The subject buttons stay folded until Filter by subject is pressed
  (or the address names a subject); closing them shows everything again. The row of subjects hides every
  row, on every shelf, that is not about the chosen subject, and opens the folds so every
  match shows. A shelf with nothing on the subject shrinks to its name and one sentence.
  The choice is kept in the address as `?subject=<id>`. Subjects are the index's
  vocabulary; each row prints them in `data-s`. The row is hidden without JavaScript, when
  every row is simply shown.
- **Show a screenful, then say how many more.** A list longer than its first rows
  continues behind one control: "Show the other 10 short videos". It is a native
  `<details>`, so it opens without JavaScript. Never cut a list with an ellipsis.
- **Every row is a picture of the real thing, with its name under it** (Will, 13 December
  2026: "Definitely not just titles and then description. It should just be visual."). A
  project shows a still from its video, a reader or map shows the real page, a paper
  shows the top of its first page on bone, a video shows its poster, and a repository
  shows the picture of the project it belongs to. Under the picture: the name, at most
  one quiet line, and the links that open its other forms. No shelf is a list of
  titles with descriptions.
- **Every row of cards is full** (Will, 13 December 2026: "wtf we doing with this unused
  space"). `shelves.py fit()` gives each card the number of cards on its row at each
  screen size, so five cards are two then three, never four and a stray one;
  `front.css` turns that into widths and `front.js` recounts when a subject hides
  cards. Neighbouring groups of one or two cards share one row, up to five cards, and line up: every head in the row is
  as tall as the tallest and every name is one size. A list of one card puts
  its picture on the left half and its words beside it.
- **The library does not crowd the other shelves.** Its two lead papers stand open; the
  other papers, essays and study reports are one fold, and the argument maps inside
  readers are one fold under Maps and tools. An address that names a folded row opens
  the fold, and choosing a subject opens every fold.
- **A card's picture is the best part of its page, not the top of it.** Recipes in
  [`scripts/shelf_recipes/`](../scripts/shelf_recipes/README.md) set a small window, the
  clicks that open the state worth showing, and the crop. A recipe picture wins over
  the index's picture.
- **A row with no picture in the index gets a captured one.**
  [`scripts/capture_shelf.py`](../scripts/capture_shelf.py) opens the live page (or
  renders the PDF's first page) and writes `assets/front/shelf/<name>-640|1280.webp`;
  `shelves.py` picks it up by name. Run it after adding a reader, map, paper or study,
  and again with a name to refresh one. Look at each new capture before committing: a
  first-visit tour or a loading state is not a preview.
- **Words:** a shelf's note says how many things it holds and what happens when one is
  opened. No label names a state of mind; counts are computed, never typed.

To add a shelf row, add the work to the index (see the portfolio guide). To change what a
row shows, edit `scripts/shelves.py`. Styles are the "shelves" part of `assets/front.css`;
the filter is the last part of `assets/front.js`.

## The idea

The full introduction groups the work by topic. The project pages keep those
five groups, with newer entries added. The count comes from `front.json` and
covers pages in `entries`. Each page starts with a strip, from a quick look on
the left to the proof or code on the right. A visitor chooses how deep
to go. The strip is the one control the site uses, so it is learned once.

The videos' ground colour is the page's ground colour, so a frame from a video
sits on the page with no edge.

## Two ways to arrive

- **On the home page.** One sentence, the short introduction (it plays in the
  page in YouTube’s player after a press), a quiet link to the full introduction,
  the CV, the short and full Funnel films, and direct links to the interfaces.
- **From a video's description.** Each video links to its project's page with a
  fragment naming the video: `/work/agent-trace/#short`. The stop the visitor
  watched carries a "You watched this" flag and the next stop is marked "Next".
  This is CSS `:target`, so it works without JavaScript. The map of every
  project is under the strip. `front.json` `videos` holds the 24 addresses and
  the checker fails the build if any of them stops resolving.

## Pages

- `/`: header; stage (sentence, one line, Funnel video and CV links, introduction); five shelf links and the Filter by subject button; the five
  shelves above (`#map` with `#start`, `#all` and each group at `#band-<id>`; `#library`; `#maps`, which also
  answers the old `#interfaces`; `#videos`; `#code`); about (`#about`); footer.
- `/work/<slug>/`: header; where the page is (All projects, the group, and the previous and next project);
  stage (name, claim, stated limit, credit, one filled control that opens the thing itself, the video's own loop);
  the strip of levels; the previous and next project with pictures; the site in one sentence with links home;
  every project as words with this one marked (`#map`); footer.
- `all.html`: every link in one table, a row per project under the five groups and columns in the strip's order;
  then earlier videos, contributions, contact and the glossary. `404.html`: says the address has no page and shows
  the map. Both are written by [`scripts/register.py`](../scripts/register.py) with `assets/register.css`, on this
  page's header, footer and tokens, and keep every id the earlier pages had.

A stop is one of: short video, full video, website, paper, proof, code, study,
issue. A project lists only the kinds it has, ordered from the quickest look to
the most detail, and the axis above the strip ends over the last stop. A stop
may carry up to three small extra links. A video stop says it opens on YouTube.
A paper's first page is printed on the page's bone colour, never pure white. A
repository or an issue is shown by its own name, because every GitHub page looks
the same at this size.

## Finding the way

Most visitors arrive on one project page, from a video's description or an email, so every page answers three
questions the same way.

- **Whose site is this, and how do I get back?** The header is the same on every page and stays at the top of the
  window. Projects always opens the map on the home page, so the word means one thing everywhere. On a project page
  it is underlined, and the line under the header reads All projects, then the group, each a link.
- **What is next to this?** Previous and Next step through the projects in the map's order: as words at the top of a
  project page (wider than a phone) and as two pictures under the strip.
- **What else is there?** Three sizes say what leads. The home page shows three places to start with large pictures
  (the three projects the introduction uses as its examples, marked `start` in `front.json`), then every project in
  its group with a small picture and one sentence about the group. Under a project page the same projects are words
  only. No single project is given a larger place than the other two starts.

A project page has one filled control. It opens the thing itself (the website, the study or the repository), named
in `front.json` as `primary`: a stop's id and the control's words. The address is read from that stop, so the two
cannot differ. Reader websites and CodeMap have none: the first is three websites of equal standing, and CodeMap's
code is private.

## Data

`front.json`:

- `intro`: the home page's sentence, lede, the two introduction videos and the idle clip. `{count}` and `{Count}` in
  its words become the number of projects, written as a word.
- `section` on an entry distinguishes reading pages from projects in the portfolio.
- `additional` and `additional_bands` supply register-only work and topics.
- `surface` classifies an interface. A reader also names a stable `library_id`.
- `reader_aliases` and `video_reading` record verified older addresses and film examples.
- `interfaces`: ordered references to website stops. Entries with a line reuse the stop’s screenshot; the others are text links.
- `terms`: one plain sentence for each word a newcomer may not know (Lean,
  Dafny). A project page that uses the word prints the sentence under its credit.
- `bands`: the five groups, numbered as the full introduction numbers them. Each has `about`, one sentence on
  what the group is, printed beside it on the home page. A group may carry a `note`, printed under that sentence.
- `entries`: one per project. `slug`, `name`, `band`, `line` (the tile's line),
  `claim`, `limit`, optional `credit`, optional `start` and `primary` (see Finding the way), `loop` (the stem of its pictures and
  clips), `aliases` (ids the earlier home page used) and `stops`.
- A project built on someone else's work also has `theirs` and `mine`, printed under its name as "Their work" and
  "My work" before anything is claimed, and `by`, one short line on its tile. Each sentence names a person and what
  they did ("I counted, in their published results, ..."), never a label such as "the reader and the counts".
  Write them from the project's README in the same sitting.
- A stop has `id` (its fragment), `kind`, and either `res` (a resource id in
  `sites.json`; the address and length are read from there) or `href`. Optional
  `label`, `detail`, `plate` (a picture in `assets/front/plates/`), `fallback`
  (an older picture) and `more`.
- `videos`: each of the 24 videos and the address its description links to.

## Pictures and clips

All under `assets/front/`, all this repository's own files:

- `posters/<stem>-480|960|1600.webp`: a still from the video, chosen and cropped
  to read at tile size with no words cut by the frame.
- `loops/<stem>-s.mp4` (480 wide) and `-l.mp4` (1280 wide): a silent clip of a
  few seconds from the video. Every clip opens on the still and ends on it, so
  starting or stopping one never makes the picture jump. A tile plays its clip
  while the pointer or the keyboard rests on it; a project page's large picture
  plays its clip while the pointer is on it. No clip on a project page starts by
  itself, because several count up to the number the sentence beside them states.
- `loops/hero-l.mp4`: the two-ideas scene of the short introduction (19.6 s to 27.95 s), cut
  to leave out the caption strip. It plays once, only where the whole scene is shown (wider than 1180px), and rests on its last frame, which is also the poster.
  `posters/hero-n-*.webp` is that last frame cropped to its four cards, shown still at 1180px and narrower so the labels can be read.
- `cards/<slug>.png`: the 1200 by 630 picture a link to each page unfurls with (PNG, because some readers refuse WebP).
- `plates/<name>-640|1280.webp`: the first page of a paper, or the real website,
  proof file or repository page a stop opens.
- A project with no video has no clip. Its `loop` names a still, `posters/still-<slug>-480|960|1600.webp`: a capture
  of its real website, or of its own script's output, cut like a video still so one object reads at tile size. Its
  strip starts at the website or the code, and its filled control opens that.
- `tile` (optional) names a second still, `posters/tile-<slug>-480|960.webp`, used only on the map's tiles: a tighter
  cut of the same capture, or pieces of it set closer together, so that one object still reads at 138 px wide. The project page keeps the wider still.

The checker fails the build if a page names a file that is missing, or if a file
in these folders is used by no page.

## Rules

- Every number, result and credit is as the video's captions, the paper or the
  site states it, with its stated limit beside it. The limit is always visible
  text, marked with a brick rule.
- Words, never symbols: a stop says "Short video, 1:41" or "Paper, PDF, 26 pages".
- Nothing loads from another host, with one exception: when Play is pressed, the home page's script
  puts the short introduction in YouTube's own player where the scene was.
  Every other video opens on YouTube.
- The static pages hold no `<video>` element. The script creates one where it is
  needed and removes it afterwards, so at most one clip is loaded.
- Complete without JavaScript: every tile and stop is a link.
- Colour is state, never category: cream is the thing to press and "you are
  here"; steel is a link; brick is a stated limit.
- Motion has a purpose and stops: the home page's scene plays once, building
  from nothing (the visitors who get it are not first shown its finished still);
  a clip plays only under the pointer or focus, after a short dwell; the picture
  travels between the map and a project page (cross-document view transition),
  opaque, while the old page leaves before the new one arrives; the strip's line
  draws once. Under reduced motion or Save-Data nothing moves and the stills
  remain. The one thing that moves by itself has a Pause button, which leaves
  when the motion stops. Pressing Play changes the layout in one step.
- Arriving from a video on a phone, the watched stop and the next one are on the
  first screen: the large picture is left out for that arrival,
  since the visitor has just watched it. The credit and the plain sentence for each term stay.
- A stage frame is blended into the page with `mix-blend-mode: lighten` on the whole frame. The videos' encoded
  ground is a shade darker than `#1c1526`, so the page's ground shows wherever the frame is darker and the frame has
  no edge. Blend the frame, never the picture and the clip separately, or a clip doubles over its poster.
- A stop's picture is 16:9 and shows the whole capture, so no thumbnail's words are cut by the frame.
- A still must not show private file names. The first seconds of the short
  introduction do, so no still or idle clip is cut from them.

## Old addresses

The earlier home page used `#p-<id>` anchors and `#p=<id>`, `#d=<group>`,
`#t=<topic>` and `#intro` fragments. Every old project id is still an anchor on
the home page (on the matching tile), and the script forwards the other forms,
including `#h-<id>`, `#t-<term>`, `#terms` and `#more`, which now live on
`all.html`.

## A card opens the thing itself

Will, 14 December 2026, after a Weekly Markets card opened a list on `all.html`: a card on the home page never
leads to another page of this site. A project card opens `primary` from `portfolio.json`: the website, or the
video, paper or repository where the project has no website, and then the card says which ("Code on GitHub").
The project's page on this site is the smaller link under the card, "Videos, papers and code".
`scripts/check_hub_site.py` and the tests reject a card whose address is on this site.
