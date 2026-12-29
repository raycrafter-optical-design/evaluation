# Why this old run is kept

`evaluation_tools/from_raycrafter/diesel2p_wave_check.py` and `tests/test_unit/test_diesel2p.py` read it. It is the
Diesel2p with an evenly lit 8 mm beam, as RayCrafter had it until 2026-12-29 (`diesel2p.raycrafter`, exported and run in
Zemax on 2026-12-27). It is the evidence for the MTF question of
[raycrafter #601](https://github.com/raycrafter-optical-design/raycrafter/issues/601): the MTF of a beam with a sharp edge
100 mm in front of the first galvo, which the Gaussian beam of the new export does not have.
