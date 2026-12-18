# R17 — observed NASA Exoplanet Archive positions

Extends existing World Systems R16 geometry input without creating another simulation. Eight selected confirmed planet records are acquired from the NASA Exoplanet Archive PSCompPars TAP endpoint. Do not equate observed host positions with habitable planets.

The adapter validates exact columns and requested planet identities, finite RA/Dec/distance, asymmetric distance uncertainty presence, duplicate host consistency and complete response; groups worlds by star system. It converts parsecs to light-years and passes the exact same geometry to previously qualified independent Go Cartesian and Python spherical R16 oracles. Fail closed on missing targets, malformed data or inconsistent outputs.

Workcell commands: python3 -m unittest -v test_catalog ; python3 catalog.py --fetch --targets targets.json --out /tmp/r17-nasa ; use ../r16 Go and Python independent oracles on /tmp/r17-nasa/geometry.json then compare.py.

All inputs public; query is a single bounded unauthenticated TAP GET per job. Short-lived public artifacts include raw CSV, SHA256, exact query and epoch, parsed hosts, geometry input and oracle outputs. No Gaia ID crossmatch, velocity propagation, exoplanet HZ classification, mission history, FTL feasibility or canon claim. No protected files, secrets or private repos.

Documentation: https://exoplanetarchive.ipac.caltech.edu/docs/TAP/usingTAP.html
