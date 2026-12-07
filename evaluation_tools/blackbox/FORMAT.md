# Black box surrogate file, version 1

A JSON file describing a lens of unknown prescription by what it does to rays. Written and read
by `surrogate_file.py`; made by `fit_blackbox.py` from rays sampled in Zemax.

## Conventions

- Lengths in mm, wavelengths in µm. `z` runs along the axis, towards the light's travel, from the
  **input plane**: the flat surface in front of the lens on which rays are given.
- A ray on a plane is `(x, y, l, m)`: its point, and the x and y direction cosines in air. The
  third cosine is `n = sqrt(1 - l² - m²)`, positive.
- The lens is rotationally symmetric. Both planes are in air.
- Optical path is the path from the ray's own point on the input plane to its point on the output
  plane (not from a wavefront).

## The model

With `R = domain.radius_mm`, `S = domain.sine`, `r = (x, y) / R`, `d = (l, m) / S`:

    u = r.r      v = d.d      w = r.d
    P_ijk = L_i(2u - 1) L_j(2v - 1) L_k(w)          L: Legendre polynomials

The terms are every `(i, j, k)` with `i + j + k <= order`, `i` varying slowest and `k` fastest.
Each polynomial below is a sum of coefficient times term, in that order.

| Field | Meaning |
|---|---|
| `transfer.position` | A then B: output point (mm) `= A r + B d` |
| `transfer.direction` | C then D: output cosines `(l, m) = C r + D d` |
| `transfer.path` | E: optical path, mm |
| `clipping.coefficients` | F: the ray is blocked where `F > 0` and `clipping.floor` allows |
| `clipping.floor` | `(a, b, c)`: no ray is blocked unless `2u - 1 >= a`, `2v - 1 >= b` and `w >= c` (below this no blocked ray was sampled) |

A ray with `|(x, y)| > R` or `|(l, m)| > S` is outside the sampled domain: the file says nothing
about it, and a reader must not extrapolate.

## Between wavelengths

A file with at least 12 wavelengths may be interpolated between its first and last, never
beyond. Each `transfer` coefficient is the least-squares sum, over all the file's wavelengths, of
`um**p` for `p` in -8, -6, -4, -2, 0, 2, 4, 6. The clipping is that of the nearest wavelength. At
a wavelength of the file's own, its entry is used unchanged.

### Separate bands (version 2)

Eight powers follow the dispersion of a crown glass from 0.40 to 1.30 um to about 1e-9 in index,
but not a dense flint's (3e-6 in index for SF11: a wave or more in a long path). Where the
leave-one-out check of `fit_blackbox` finds one band of wavelengths not accurate enough and the
samples came from separate runs (Cousa: a visible and an infrared one), the file is fitted in
bands, each interpolated on its own, and is **version 2**: a reader of version 1 refuses it. The
bands meet with no gap: a band starts at the last wavelength of the band below it (Cousa: the
infrared band's `[0.78, 1.3]` and the visible band's `[0.405, 0.78]` share the visible run's
0.78 um), so a reader must take the lower band for the shared wavelength itself, which is the
file's own entry in any case. The file then has

    "interpolation": {"bands": [{"um": [low, high], "powers": [-12, -10, ..., 8]}, ...]}

and a wavelength is interpolated within the band that holds it, from the wavelengths in that
band only (a band needs `INTERPOLATION_FEWEST` of them), with that band's powers. A wavelength
outside all of the bands (or in a gap, if a file's bands leave one) is refused; the file's own
wavelengths are always available. The clipping is still that of the nearest wavelength. A file
without the block is version 1 and is read as before.

## Derived quantities

The optical path `E` is the phase path `P` of a ray, so the group delay dispersion the lens adds to
a ray (the one that enters at `r, d`) follows from how `E` changes with wavelength:
`GDD = wavelength^3 / (2 pi c^2) * d2P/dwavelength^2`, the same formula as for `n L` in glass (c in
um/fs, wavelength and `P` in um, GDD in fs^2). The second derivative is that of the least-squares
sum of powers above, taken exactly, so it needs a file with at least 12 wavelengths and holds only
between the first and last. RayCrafter does this (raycrafter #289); on axis at 920 nm it gives
Cousa 4908 fs^2, LSM04-BB 960, LSM54-850 3049 and SL50-2P2 1646. Nothing about transmission is in the
file: the box's glass and coatings are not known, and Zemax's own loss in it is being probed
(`probe_blackbox.py --transmission`).

## Fields

| Field | Meaning |
|---|---|
| `format`, `version` | `blackbox-ray-transfer`, `1` |
| `name` | The lens |
| `provenance` | `vendor-bbl-derived` for a surrogate of a vendor's black box |
| `source` | Archive sampled, OpticStudio version, sampled domain (degrees, mm); where measured, `transfer_order` (the polynomial order chosen by `fit_blackbox.choose_order`, the target and the worst path error of each order tried), `interpolation_leave_one_out` and `zemax_reference_rays` (worst errors) |
| `domain` | `radius_mm`, `sine` |
| `geometry` | `lens_front_z_mm`, `output_plane_z_mm`, `image_z_mm` (the sampled file's image; where glass follows the air gap behind the output plane, as in Cousa's file, the end of that gap) |
| `wavelengths[].um` | One entry per sampled wavelength |
| `wavelengths[].transfer`, `.clipping` | `order` and coefficients, as above |
| `wavelengths[].paraxial` | EFL, focal points, principal planes and exit pupil, as `z`, from the fit's on-axis matrix. The input plane is the entrance pupil of the sampled file |
| `wavelengths[].fit_error` | On test rays held out of the fit, for the whole domain (`sampled`) and the part the lens file itself uses (`lens_file`) |
