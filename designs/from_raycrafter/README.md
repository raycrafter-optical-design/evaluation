# Designs made in RayCrafter

Each folder here is evidence that RayCrafter exports a design as a Zemax file that gives, in Zemax,
the numbers RayCrafter gives. There are none yet.

```
<name>/
  <name>.raycrafter        the design, as saved by RayCrafter
  design.json              name, summary, wavelengths (feeds the landing page)
  raycrafter_export/       the .zmx RayCrafter wrote, and RayCrafter's numbers for it, with the
                           RayCrafter commit that made them; README.md lists the files
  Zemax_reference_output/  what Zemax gives for that exported .zmx; ground truth, never edited
  HTML_summary/            generated page
```

How a design gets a verdict:

1. RayCrafter, at the commit pinned in `pyproject.toml`, exports the `.zmx` and gives its numbers.
2. A person opens that exact `.zmx` in Zemax and saves what Zemax gives (files go through
   `zemax_interop/`, one folder above this repository; see `CLAUDE.md`, "Running Zemax").
3. The two sets of numbers are compared, against tolerances, in the page.

Until step 2 has been done for the exported file, the design has no verdict. If a newer RayCrafter
writes a different `.zmx`, the new file is kept beside the old one and step 2 is repeated.

The export script and the page builder for these designs are not written yet; add them with the
first design. `build_summary.py` warns about a design here that it cannot build.
