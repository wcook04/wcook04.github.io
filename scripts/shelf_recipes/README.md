# Preview recipes

One JSON file per group of shelf rows. Each key is a row's picture name (`lib-<library id>`,
a destination key with other characters as hyphens such as `map-pcp`, or `work-<slug>`), and
each value says how to frame the best part of that page. `scripts/capture_shelf.py` reads every
file here; its docstring has the format. Run `python3 scripts/capture_shelf.py <name>` to take
one again, then look at the 640 px file at card size before committing.
