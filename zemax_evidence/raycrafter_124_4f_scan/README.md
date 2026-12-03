# The 4f scan system in Zemax (raycrafter #124)

Kept as the evidence for [raycrafter #124](https://github.com/raycrafter-optical-design/raycrafter/issues/124):
grid distortion of a system whose output is collimated. Moved here on 2026-12-03 from the
retired `zemax_interop/round_03` exchange folder. It is not a design of this repository:
nothing here is run or compared by its tools. The same system is now the design
[`designs/from_raycrafter/4f_scan_system/`](../../designs/from_raycrafter/4f_scan_system/), run by
`make_zemax_reference.py` and compared on its page.

The files are as they were, but for one change: in the eight `*.txt` files the folder of each path
on the Zemax PC (`C:\Users\...`) was taken out, leaving the file names, as
`make_zemax_reference.py` does with its own output (`zemax_settings.without_folder`). Nothing else,
numbers included, was changed; the files are still UTF-16, as Zemax wrote them.

The 4f scan example, its stop at the scanner (the first surface), exported by RayCrafter `dev`
e8c80b4 and opened in OpticStudio 2024 R1.03 through its API. Grid distortion: 11 x 11 grid,
corners at 5 degrees from the axis, with Afocal Image Space unticked and ticked.

All in `Zemax_reference_output/`:

| File | What it is |
|---|---|
| `r03_04_4f_scan_as_exported_by_raycrafter.zmx` | RayCrafter's export, as sent to Zemax |
| `r03_04_4f_scan.zmx`, `.ZDA` | the same, as Zemax saved it |
| `r03_04_4f_scan_afocal_image_space.zmx`, `.ZDA` | Zemax's save with Afocal Image Space ticked |
| `*_grid_distortion.txt`, `*_footprint.txt`, `*_spot.txt`, `*_prescription.txt` | Zemax's text output, focal and afocal |
| `r03_04_4f_scan_numbers.json` | the numbers the run read off |

What RayCrafter gave then (round_03 `expected.md`): grid distortion 558 %, meaningless as the
output is collimated; measured on the output angles, -0.24 % (f-tan) at 5 degrees. y at the
image plane (mm) of the lower, chief and upper rays:

| Field | Lower | Chief | Upper |
|---|---|---|---|
| 0 deg | 9.81137 | 0.00000 | -9.81137 |
| 2.5 deg | 9.77612 | -0.02135 | -9.82826 |
| 5 deg | 9.64856 | -0.11720 | -9.89993 |
