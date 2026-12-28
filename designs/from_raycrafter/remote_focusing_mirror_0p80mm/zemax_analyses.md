# Zemax analyses: remote focusing, the mirror gap 0.8 mm

The bench of `remote_focusing` with its mirror 0.103 mm farther from the first lens than its focus: the gap from the window to the mirror is 0.8 mm.
What is tested, what is asked for, how it was checked without Zemax and what counts as a pass are in
[`../remote_focusing/zemax_analyses.md`](../remote_focusing/zemax_analyses.md). The three designs are run together. Run in Zemax on 2026-12-28 (the result is there too).

## Expected (RayCrafter 34ba1891, the same at the pin 25c48c59; written before any run)

The gap is from the second lens's window to the image.

| Best focus | Gap (mm) | RMS wavefront (waves) | Strehl | f-number |
|---|---|---|---|---|
| smallest spot | 0.48554 | 0.03363 | 0.9563 | 1.3452 |
| least RMS wavefront | 0.48673 | 0.02046 | 0.9838 | 1.3452 |
