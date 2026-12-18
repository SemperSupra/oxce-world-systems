# R16: public synthetic 3D stellar routing contract

A bounded original research workcell under the existing public World Systems R6/R9/R10 lineage. This is not a second civilization simulator, a real exoplanet map, game code or canon.

Eight fictional positions (RA, declination, radial distance) test conversion to a physical three-dimensional maximum-leg graph. Go computes Cartesian vector separations; an independent Python standard-library oracle uses spherical cosines. Both return the complete edge count, reachable sites and deterministic minimum-hop route. The comparator refuses schema changes, missing outputs and disagreement.

Expected result: 8 points, 28 pairs, 6 undirected edges, 7 reachable points, SOL->A->B->G. Same-radius antipodal points cannot be treated as neighbors. Zero-leg, malformed-coordinate, duplicate-identity and negative-distance controls must fail appropriately.

Run from this directory:

```bash
go test ./... && go vet ./...
python3 -m unittest -v test_oracle
go run ./cmd/route fixtures/geometry.json > /tmp/geom.go.json
python3 oracle.py fixtures/geometry.json > /tmp/geom.py.json
python3 compare.py fixtures/geometry.json /tmp/geom.go.json /tmp/geom.py.json
```

Source and input are public-original, dependency-free; public CI is read-only, bounded and does not receive private sources, credentials or historical settings. Next integration is a source-pinned, uncertainty-aware public NASA/Gaia catalog and adapter into existing R6 spatial sites and ordered events. This job does not qualify 3D stellar observations, FTL, colonization, indigenous ecosystems, native OXCE or canonical expansion.
