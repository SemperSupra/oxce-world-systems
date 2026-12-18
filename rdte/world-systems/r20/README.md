# R20 — parameterized planetary environments and potential life envelopes

Original, public-safe *assumption-only* World Systems #39 research. This is an authoring-time mathematical screening layer; no standalone simulator, private canon or stock-OXCE runtime dependency.

The planet profile explicitly separates stellar flux and gravity from **unobserved** environmental assumptions: atmospheric pressure and oxygen, greenhouse forcing, albedo, water access, geothermal energy, nutrients, high-energy radiation exposure, climate variability/weather, resources, power infrastructure, toxic gases, and planetary protection. These are adjustable independent factors, NOT NASA claims. All computed outputs are named `envelope`, not evidence of actual life or atmosphere.

## Approximation and fidelity ceiling

Equilibrium: `278.5*(S*(1-A))^(1/4) K`. Scenario mean adds user-provided greenhouse K and a symmetric weather/seasonality temperature range; it is **not** a true climate forecast. Approximate water saturation/boiling by Clausius–Clapeyron around 1 atm/373.15 K and flag an overlap with the simple liquid temperature range. It omits salinity, composition, phase dynamics, clouds, rotation, ocean currents, runaway greenhouse, planetary escape and stellar spectral response. Geothermal and nutrient indices represent assumed available energy, not confirmed biospheres.

Outputs separately report potential surface liquid-water windows, persistent surface liquid water, subsurface chemical-energy conditions, phototrophic analogues, speculative complex food-web conditions, baseline human open-air compatibility and resource-limited contained outpost/industrial envelopes. `life_presence` is **always UNKNOWN**. The protected-world flag blocks extractive industry even when physical conditions otherwise permit it.

## DOE

Independent Go and Python implementations calculate the complete response for 900 scenarios: 864 full-factorial physical/environment configurations (3^3 × 2^5), 32 industrial/atmosphere/governance configurations (2^5), and four positive/negative archetypes. A strict whole-row comparator checks numeric and boolean outputs; repeated seeded-free deterministic receipts must match byte-for-byte. Instrument effect counts are exploratory scenario counts, not probabilities for real-world exoplanets.

```bash
cd rdte/world-systems/r20
go test ./... && go vet ./...
python3 -m unittest -v test_oracle
go build -o /tmp/r20-env ./cmd/envelope
python3 sweep.py /tmp/r20-env /tmp/r20-receipt.json
```

Next integration: source-pin planet-level NASA PSCompPars mass, radius, best-mass provenance and uncertainties, irradiation/equilibrium temperature and stellar properties; do not silently impute missing masses/atmospheres. Calculate gravity only if mass & radius and provenance are usable, retaining confidence. Run this envelope with **conditional scenarios**, not one inferred planet truth. Apply selected cases to established 3D R19 expansion and R15 industrial allocation, then use vetted higher-fidelity climate models (ExoPlaSim or ROCKE-3D) for held-out cases.

NASA: https://exoplanetarchive.ipac.caltech.edu/docs/API_PS_columns.html . NASA climate: https://www.giss.nasa.gov/projects/astrobio/ . No independent exoplanet life detections implied.
