# Zemax analyses: remote focusing, the mirror gap 0.6 mm

The bench of `remote_focusing` with its mirror 0.097 mm nearer the first lens than its focus: the gap from the window to the mirror is 0.6 mm.
What is tested, what is asked for, how it was checked without Zemax and what counts as a pass are in
[`../remote_focusing/zemax_analyses.md`](../remote_focusing/zemax_analyses.md). The three designs are run together. Run in Zemax on 2026-12-28 (the result is there too).

## Expected (RayCrafter 34ba1891, the same at the pin 25c48c59; written before any run)

The gap is from the second lens's window to the image.

| Best focus | Gap (mm) | RMS wavefront (waves) | Strehl | f-number |
|---|---|---|---|---|
| smallest spot | 0.88634 | 0.02858 | 0.9688 | 1.2922 |
| least RMS wavefront | 0.88725 | 0.01796 | 0.9874 | 1.2922 |
