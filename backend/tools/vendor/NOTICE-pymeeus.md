# Vendored third-party code

## PyMeeus 0.5.12

- Upstream: https://github.com/architest/pymeeus
- Author: Dagoberto Salazar
- License: **LGPL-3.0** (`LICENSE.txt` = GPLv3 base text, `COPYING.LESSER` = the Lesser exception)
- Vendored verbatim into `vendor/pymeeus/`, except `JupiterMoons.py` and `Minor.py`
  which this skill never imports (pruned to keep the skill small).
- No source modifications. The skill only *imports* PyMeeus; it does not link it
  statically, so the LGPL's dynamic-use provisions apply.

PyMeeus implements the algorithms of Jean Meeus, *Astronomical Algorithms* (2nd ed.),
including the abridged VSOP87 planetary series, the ELP-2000/82 lunar theory, and the
Meeus ch.37 Pluto series.

### Why vendored rather than `pip install`

`scripts/` must run offline with zero setup. PyMeeus is pure Python with no
dependencies, so vendoring costs 2.3 MB and removes the install step entirely.

### Accuracy (measured against Swiss Ephemeris, not claimed)

Worst apparent-ecliptic-longitude error, sampled twice a year across each range:

| Body | 1900–2030 | 2040–2098 |
|---|---|---|
| Sun | 0.42″ | 4.73″ |
| Moon | 10.62″ | 69.23″ |
| Mercury | 0.78″ | 7.24″ |
| Venus | 0.46″ | 5.75″ |
| Mars | 0.79″ | 3.23″ |
| Jupiter | 0.66″ | 1.25″ |
| Saturn | 0.89″ | 1.14″ |
| Uranus | 1.43″ | 1.46″ |
| Neptune | 1.88″ | 4.48″ |
| Pluto | 1.53″ | 3.42″ |

Every figure is far below the ~1° orbs astrology actually uses; the largest (Moon, 69″)
is 0.019°. **Both columns are enforced by tests** (`test_astro.py`:
`test_planet_longitudes_match` and `test_far_future_accuracy_matches_the_documented_bounds`)
— an accuracy claim no test exercises is not a claim, it is a hope.

**The right-hand column is not ephemeris error — it is ΔT error.** ΔT (TT−UT) is an
observed quantity that nobody can predict; PyMeeus extrapolates it with the
Espenak–Meeus parabola, Swiss Ephemeris with a different assumption. By 2090 the two
models differ by ~92 s, which alone moves the Moon ~45″. Inside the observed era both
agree to under a second and the ephemeris itself dominates.

**Pluto needs three hand-applied corrections** (`_astro_core._pluto_position`), because
PyMeeus returns it astrometric and referred to J2000 while every other body arrives
apparent and of-date: precession J2000→date, nutation in longitude, and annual
aberration. With only precession its error is **38.7″**; with all three, **2.5″**.
PyMeeus' Pluto series is undefined for TT year ≥ 2099 and raises there; the skill
converts that into a clear `AstroError` rather than emitting a wrong number.

### Swiss Ephemeris is NOT vendored

`pyswisseph` is AGPL-3.0-or-commercial. It is used **only as a dev-time test oracle**
and is never imported by skill runtime code. `test_scripts.py` skips the oracle
comparisons when it is absent:

```bash
pip install pyswisseph   # optional, for running the oracle tests only
```
