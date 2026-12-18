// R23 technology-layer expansion engine (design slice 1).
// Implements rdte/world-systems/r23/README.md section 6: profile-driven
// travel time, payload maturation semantics, derived constraints D0-D5,
// settlement lifetime Ts, deterministic failure draws (section 6.3).
// Public-original synthetic only; fictional sites only.
package main

import (
	"encoding/json"
	"fmt"
	"math"
	"os"
	"sort"
)

// ---- constants (profiles.json constants; validator-compatible) ----
const (
	cMS  = 299792458.0
	gMS2 = 9.80665
	lyM  = 9460730472580800.0
	yrS  = 365.25 * 86400.0
)

// ---- scenario input (schema v2, README section 6.1) ----
type Site struct {
	ID       string  `json:"id"`
	RA       float64 `json:"ra_deg"`
	Dec      float64 `json:"dec_deg"`
	Distance float64 `json:"distance_ly"`
}
type Geometry struct {
	Schema  string `json:"schema"`
	Origin  string `json:"origin"`
	Objects []Site `json:"objects"`
}
type Input struct {
	Geometry   Geometry `json:"geometry"`
	Branching  bool     `json:"branching"`
	MaxLeg     float64  `json:"max_leg_ly"`
	Speed      float64  `json:"speed_c"`
	Lag        float64  `json:"maturation_years"`
	Interval   float64  `json:"launch_interval_years"`
	Start      float64  `json:"start_year"`
	End        float64  `json:"end_year"`
	Propulsion string   `json:"propulsion_profile"`
	Payload    string   `json:"payload_profile"`
	Toggles    []string `json:"breakthroughs"`
	Ts         *float64 `json:"settlement_lifetime_years"`
	Lambda     *float64 `json:"failure_rate_per_year"`
	Seed       int64    `json:"scenario_seed"`
	TechMode   string   `json:"tech_mode"`
}

// ---- profiles.json subset ----
type Propulsion struct {
	ID           string   `json:"id"`
	AccelG       *float64 `json:"accel_g"`
	AccelMS2     *float64 `json:"accel_ms2"`
	CruiseCap    *float64 `json:"cruise_cap_c"`
	DecelMode    string   `json:"decel_mode"`
	Relativistic bool     `json:"relativistic"`
	Micro        []string `json:"micro_payload_exceptions"`
}
type Payload struct {
	ID            string   `json:"id"`
	AccelCap      *float64 `json:"accel_cap_g_sustained"`
	CruiseCap     *float64 `json:"cruise_cap_c"`
	TransitCap    *float64 `json:"max_transit_years"`
	Lambda        float64  `json:"failure_rate_per_year"`
	Viability     []string `json:"viability_requires"`
	CompatOnly    bool     `json:"compat_only"`
	LedgerVariant string   `json:"ledger_variant"`
}
type Interaction struct {
	Payload    string   `json:"payload"`
	Propulsion string   `json:"propulsion"`
	Verdict    string   `json:"verdict"`
	RelaxedBy  []string `json:"relaxed_by"`
}
type Profiles struct {
	Propulsions []Propulsion `json:"propulsion_profiles"`
	Payloads    []Payload    `json:"payload_profiles"`
	Toggles     []struct {
		ID string `json:"id"`
	} `json:"breakthroughs"`
	Interactions []Interaction `json:"interactions"`
}

// ---- results ----
type Colony18 struct {
	ID      string  `json:"id"`
	Parent  string  `json:"parent"`
	Arrived float64 `json:"arrived"`
	Mature  float64 `json:"mature"`
}
type Event18 struct {
	From   string  `json:"from"`
	To     string  `json:"to"`
	Depart float64 `json:"depart"`
	Arrive float64 `json:"arrive"`
	Mature float64 `json:"mature"`
}
type Result18 struct {
	Schema    string     `json:"schema"`
	Branching bool       `json:"branching"`
	Settled   int        `json:"settled"`
	Matured   int        `json:"matured"`
	Colonies  []Colony18 `json:"colonies"`
	Events    []Event18  `json:"events"`
}
type Colony struct {
	ID         string  `json:"id"`
	Parent     string  `json:"parent"`
	Arrived    float64 `json:"arrived"`
	Mature     float64 `json:"mature"`
	Generation int     `json:"generation"`
}
type Event struct {
	Type     string   `json:"type"`
	From     string   `json:"from,omitempty"`
	To       string   `json:"to,omitempty"`
	Colony   string   `json:"colony,omitempty"`
	Depart   *float64 `json:"depart,omitempty"`
	Arrive   *float64 `json:"arrive,omitempty"`
	Mature   *float64 `json:"mature,omitempty"`
	At       *float64 `json:"at,omitempty"`
	CrewTime *float64 `json:"crew_time_years,omitempty"`
}
type Result struct {
	Schema    string   `json:"schema"`
	Branching bool     `json:"branching"`
	Settled   int      `json:"settled"`
	Matured   int      `json:"matured"`
	Colonies  []Colony `json:"colonies"`
	Events    []Event  `json:"events"`
	Warnings  []string `json:"warnings"`
}

func valid(x float64) bool    { return !math.IsNaN(x) && !math.IsInf(x, 0) }
func round(x float64) float64 { return math.Round(x*1e6) / 1e6 }
func fptr(x float64) *float64 { return &x }

func xyz(s Site) [3]float64 {
	ra := s.RA * math.Pi / 180
	dec := s.Dec * math.Pi / 180
	return [3]float64{s.Distance * math.Cos(dec) * math.Cos(ra), s.Distance * math.Cos(dec) * math.Sin(ra), s.Distance * math.Sin(dec)}
}
func dist(a, b Site) float64 {
	v, w := xyz(a), xyz(b)
	return math.Sqrt((v[0]-w[0])*(v[0]-w[0]) + (v[1]-w[1])*(v[1]-w[1]) + (v[2]-w[2])*(v[2]-w[2]))
}

// ---- deterministic failure draw (README section 6.3) ----
func fnv1a64(b []byte) uint64 {
	h := uint64(14695981039346656037)
	for _, c := range b {
		h ^= uint64(c)
		h *= 1099511628211
	}
	return h
}
func splitmix64(z uint64) uint64 {
	z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9
	z = (z ^ (z >> 27)) * 0x94D049BB133111EB
	return z ^ (z >> 31)
}
func failureU(seed int64, from, to string, depart float64) float64 {
	key := from + "|" + to + "|" + fmt.Sprintf("%.6f", depart)
	z := splitmix64(uint64(seed) ^ fnv1a64([]byte(key)))
	return float64(z>>11) * (1.0 / 9007199254740992.0)
}

// ---- travel time (README section 2 + 6.2) ----
// Returns (coordinate years, crew proper years, hasCrew).
func travelTime(d float64, prof Propulsion, effCruise float64, speedC float64) (float64, float64, bool) {
	switch prof.ID {
	case "legacy-ftl":
		return d / speedC, 0, false
	case "chem-ion", "beam-sail":
		return d / effCruise, 0, false
	case "fusion-torch":
		a := *prof.AccelMS2
		v := effCruise * cMS
		ta := v / a / yrS
		xa := v * v / (2 * a) / lyM
		if 2*xa >= d {
			aly := a * yrS * yrS / lyM // ly/yr^2
			t := 2 * math.Sqrt(d/aly)
			return t, 0, false
		}
		return 2*ta + (d-2*xa)/effCruise, 0, false
	default: // relativistic rocket profiles
		aG := *prof.AccelG
		a := aG * gMS2
		cav := cMS / a / yrS
		c2a := cMS * cMS / a / lyM
		phi := math.Atanh(effCruise)
		ta := cav * math.Sinh(phi)
		xa := c2a * (math.Cosh(phi) - 1)
		tau := cav * phi
		if 2*xa >= d {
			ph := math.Acosh(1 + (d/2)/c2a)
			return 2 * cav * math.Sinh(ph), 2 * cav * ph, true
		}
		tc := (d - 2*xa) / effCruise
		gamma := 1 / math.Sqrt(1-effCruise*effCruise)
		return 2*ta + tc, 2*tau + tc/gamma, true
	}
}

// effective scenario parameters after payload + breakthrough derivation
type effParams struct {
	lag        float64
	accelCap   *float64
	cruiseCap  *float64
	transitCap *float64
	lambdaBase float64 // scenario-level lambda before per-leg context
	lambdaMult float64 // breakthrough multipliers (scenario level)
	effCruise  float64 // derived cruise (fraction of c); legacy: unused
	legacyMode bool
}

func cloneCap(p *float64) *float64 {
	if p == nil {
		return nil
	}
	v := *p
	return &v
}
func setCap(p **float64, v float64) { *p = fptr(v) }

func derive(in Input, prof Propulsion, pay Payload, toggles map[string]bool) (effParams, error) {
	var e effParams
	e.accelCap = cloneCap(pay.AccelCap)
	e.cruiseCap = cloneCap(pay.CruiseCap)
	e.transitCap = cloneCap(pay.TransitCap)
	// maturation derivation (README 6.7 pipeline: base, multipliers, floor)
	lag := in.Lag
	switch pay.ID {
	case "sleeper":
		lag = 10 + 0.5*in.Lag
	case "seed":
		lag = in.Lag + 20
	case "robotic":
		lag = 0.5 * in.Lag
	case "cyborg":
		lag = 0.75 * in.Lag
	}
	if toggles["ectogenesis"] && pay.ID == "generation" {
		lag *= 0.75
	}
	if toggles["synbio-bootstrap"] && pay.ID == "seed" {
		lag *= 0.6
	}
	if toggles["synbio-bootstrap"] && pay.ID == "robotic" {
		lag *= 0.75
	}
	if pay.ID == "robotic" && lag < 2 {
		lag = 2
	}
	e.lag = lag
	// breakthrough cap modifications (README section 4 changes text)
	if toggles["inertial-damping"] && (pay.ID == "generation" || pay.ID == "sleeper" || pay.ID == "cyborg") {
		setCap(&e.accelCap, 100)
	}
	if toggles["radiation-hardening"] && pay.ID == "generation" {
		setCap(&e.cruiseCap, 0.5)
	}
	if toggles["radiation-hardening"] && pay.ID == "sleeper" {
		setCap(&e.cruiseCap, 0.8)
	}
	if toggles["longevity"] && pay.ID == "generation" {
		setCap(&e.transitCap, 5000)
	}
	if toggles["genome-vault-synthesis"] && pay.ID == "seed" {
		e.transitCap = nil
	}
	if toggles["self-repairing-materials"] && e.transitCap != nil && (pay.ID == "sleeper" || pay.ID == "cyborg") {
		setCap(&e.transitCap, *e.transitCap*2)
	}
	if toggles["mind-uploading"] && pay.ID == "cyborg" {
		setCap(&e.accelCap, 100)
		setCap(&e.transitCap, 1000000)
	}
	// lambda: scenario override or payload default, then breakthrough multipliers
	lam := pay.Lambda
	if in.Lambda != nil {
		lam = *in.Lambda
	}
	mult := 1.0
	if toggles["closed-loop-ecosystem"] && pay.ID == "generation" {
		mult *= 0.5
	}
	if toggles["longevity"] && pay.ID == "generation" {
		mult *= 0.75
	}
	if toggles["hibernation-torpor"] && pay.ID == "sleeper" {
		mult *= 0.5
	}
	if toggles["self-repairing-materials"] && pay.ID != "meme" && pay.ID != "legacy-unspecified" {
		mult *= 0.5
	}
	e.lambdaBase = lam
	e.lambdaMult = mult
	// D1 derived cruise
	if prof.ID == "legacy-ftl" {
		e.effCruise = in.Speed
	} else {
		eff := *prof.CruiseCap
		if e.cruiseCap != nil && *e.cruiseCap < eff {
			eff = *e.cruiseCap
		}
		e.effCruise = eff
	}
	e.legacyMode = prof.ID == "legacy-ftl" && pay.ID == "legacy-unspecified" &&
		lam == 0 && in.Ts == nil && len(in.Toggles) == 0
	return e, nil
}

// delivery under decel mode none-flyby (README 6.2, section 5 D4)
func beamSailDelivery(pay Payload, toggles map[string]bool) bool {
	switch pay.ID {
	case "seed":
		return toggles["directed-panspermia"]
	case "robotic":
		return true // ASSUMED magnetic-sail micro-variant (profiles.json beam-sail note)
	default:
		return false
	}
}

type colony struct {
	sys, parent     string
	arrived, mature float64
	next            float64
	gen             int
	expired         bool
}
type ship struct {
	from, to       string
	depart, arrive float64
	outcome        int // 0 settle, 1 lost, 2 flyby
}

const (
	outSettle = 0
	outLost   = 1
	outFlyby  = 2
)

func simulate(in Input, profs Profiles) (interface{}, error) {
	// defaults (schema v2)
	if in.Propulsion == "" {
		in.Propulsion = "legacy-ftl"
	}
	if in.Payload == "" {
		in.Payload = "legacy-unspecified"
	}
	if in.TechMode == "" {
		in.TechMode = "off"
	}
	// base factor validation (R18 Go counterpart)
	if in.Geometry.Schema != "synthetic.stellar-route.v1" || len(in.Geometry.Objects) < 2 || len(in.Geometry.Objects) > 128 ||
		!valid(in.MaxLeg) || in.MaxLeg < 0 || in.MaxLeg > 1e6 ||
		!valid(in.Lag) || in.Lag < 0 || !valid(in.Interval) || in.Interval <= 0 ||
		!valid(in.Start) || !valid(in.End) || in.End < in.Start {
		return nil, fmt.Errorf("invalid model factors")
	}
	profByID := map[string]Propulsion{}
	for _, p := range profs.Propulsions {
		profByID[p.ID] = p
	}
	payByID := map[string]Payload{}
	for _, p := range profs.Payloads {
		payByID[p.ID] = p
	}
	prof, ok := profByID[in.Propulsion]
	if !ok {
		return nil, fmt.Errorf("unknown propulsion_profile: %s", in.Propulsion)
	}
	pay, ok := payByID[in.Payload]
	if !ok {
		return nil, fmt.Errorf("unknown payload_profile: %s", in.Payload)
	}
	if prof.ID == "legacy-ftl" && (!valid(in.Speed) || in.Speed <= 0 || in.Speed > 1e6) {
		return nil, fmt.Errorf("invalid speed_c for legacy-ftl")
	}
	if in.TechMode != "off" {
		return nil, fmt.Errorf("tech_mode %s: NOT_RUN in slice 1 (design sections 7/10.6: tech arm is a later slice)", in.TechMode)
	}
	if pay.LedgerVariant == "meme" {
		return nil, fmt.Errorf("payload meme: NOT_RUN in slice 1 (design section 7: meme enters in slice 2, reviewed separately)")
	}
	toggles := map[string]bool{}
	knownToggles := map[string]bool{}
	for _, t := range profs.Toggles {
		knownToggles[t.ID] = true
	}
	for _, t := range in.Toggles {
		if !knownToggles[t] {
			return nil, fmt.Errorf("unknown breakthrough: %s", t)
		}
		toggles[t] = true
	}
	for _, req := range pay.Viability {
		if !toggles[req] {
			return nil, fmt.Errorf("NOT_VIABLE: payload %s requires breakthrough %s", pay.ID, req)
		}
	}
	if pay.ID == "legacy-unspecified" && in.Ts != nil {
		return nil, fmt.Errorf("settlement_lifetime_years must be null with legacy-unspecified")
	}
	// interaction matrix fail-closed (README 6.1)
	if !pay.CompatOnly {
		for _, ix := range profs.Interactions {
			if ix.Payload == pay.ID && ix.Propulsion == prof.ID && ix.Verdict == "INCOMPATIBLE" {
				flipped := pay.ID == "cyborg" && prof.ID == "beam-sail" && toggles["mind-uploading"]
				if !flipped {
					return nil, fmt.Errorf("INCOMPATIBLE: payload %s x propulsion %s", pay.ID, prof.ID)
				}
			}
		}
	}
	eff, err := derive(in, prof, pay, toggles)
	if err != nil {
		return nil, err
	}
	// sites
	sites := map[string]Site{}
	for _, s := range in.Geometry.Objects {
		if s.ID == "" || len(s.ID) > 64 || !valid(s.RA) || !valid(s.Dec) || !valid(s.Distance) ||
			s.RA < 0 || s.RA >= 360 || s.Dec < -90 || s.Dec > 90 || s.Distance < 0 || s.Distance > 1e6 {
			return nil, fmt.Errorf("invalid site")
		}
		if _, dup := sites[s.ID]; dup {
			return nil, fmt.Errorf("duplicate site")
		}
		sites[s.ID] = s
	}
	origin := in.Geometry.Origin
	if sites[origin].ID == "" || sites[origin].Distance != 0 {
		return nil, fmt.Errorf("missing origin")
	}
	// simulation state
	now := in.Start // causal clock: launches never depart before the last processed happening
	originCol := &colony{sys: origin, parent: "", arrived: in.Start, mature: in.Start, next: in.Start, gen: 1}
	colonies := []*colony{originCol}
	alive := map[string]*colony{origin: originCol} // system -> current unexpired colony
	everSettled := map[string]bool{}
	lastGen := map[string]int{origin: 1}
	reserved := map[string]bool{} // in-flight target
	var pending []ship            // ships whose outcome releases a reservation (lost/flyby)
	var events []Event
	var events18 []Event18
	emit := func(ev Event) {
		events = append(events, ev)
		if eff.legacyMode {
			events18 = append(events18, Event18{From: ev.From, To: ev.To, Depart: *ev.Depart, Arrive: *ev.Arrive, Mature: *ev.Mature})
		}
	}
	type happening struct {
		time    float64
		kind    int // 0 ship release, 1 expiry
		shipIdx int
		col     *colony
	}
	nextHappening := func() *happening {
		var best *happening
		for i, s := range pending {
			h := happening{time: s.arrive, kind: 0, shipIdx: i}
			if best == nil || h.time < best.time || (h.time == best.time && best.kind != 0) ||
				(h.time == best.time && best.kind == 0 && (s.from < pending[best.shipIdx].from ||
					(s.from == pending[best.shipIdx].from && s.to < pending[best.shipIdx].to))) {
				b := h
				best = &b
			}
		}
		if in.Ts != nil {
			for _, c := range colonies {
				if c.expired {
					continue
				}
				t := c.arrived + *in.Ts
				if t > in.End {
					continue
				}
				h := happening{time: t, kind: 1, col: c}
				if best == nil || h.time < best.time ||
					(h.time == best.time && best.kind == 1 && c.sys < best.col.sys) {
					b := h
					best = &b
				}
			}
		}
		return best
	}
	type candidate struct {
		from, to       string
		depart, arrive float64
	}
	bestLaunch := func() *candidate {
		var best *candidate
		for _, c := range colonies {
			if c.expired {
				continue
			}
			if !in.Branching && c.sys != origin {
				continue
			}
			depart := math.Max(math.Max(c.mature, c.next), now)
			if in.Ts != nil && !(depart-c.arrived < *in.Ts) {
				continue
			}
			for id, s := range sites {
				if alive[id] != nil || reserved[id] {
					continue
				}
				d := dist(sites[c.sys], s)
				if d > in.MaxLeg+1e-9 || d < 1e-9 {
					continue
				}
				ttRaw, _, _ := travelTime(d, prof, eff.effCruise, in.Speed)
				tt := round(ttRaw)
				if eff.transitCap != nil && tt > *eff.transitCap {
					continue
				}
				arrival := round(depart + tt)
				if arrival > in.End {
					continue
				}
				x := candidate{c.sys, id, depart, arrival}
				if best == nil || x.depart < best.depart-1e-9 ||
					math.Abs(x.depart-best.depart) < 1e-9 && (x.arrive < best.arrive-1e-9 ||
						math.Abs(x.arrive-best.arrive) < 1e-9 && (x.from < best.from || x.from == best.from && x.to < best.to)) {
					b := x
					best = &b
				}
			}
		}
		return best
	}
	for iter := 0; iter < 1000000; iter++ {
		best := bestLaunch()
		h := nextHappening()
		if h != nil && (best == nil || h.time <= best.depart) {
			if h.time > now {
				now = h.time
			}
			if h.kind == 0 {
				s := pending[h.shipIdx]
				pending = append(pending[:h.shipIdx], pending[h.shipIdx+1:]...)
				delete(reserved, s.to)
			} else {
				c := h.col
				c.expired = true
				if alive[c.sys] == c {
					delete(alive, c.sys)
				}
				et := h.time
				emit(Event{Type: "EXPIRE", Colony: c.sys, At: &et})
			}
			continue
		}
		if best == nil {
			break
		}
		// execute launch
		var src *colony
		for _, c := range colonies {
			if c.sys == best.from && alive[c.sys] == c {
				src = c
				break
			}
		}
		src.next = round(best.depart + in.Interval)
		d := dist(sites[best.from], sites[best.to])
		ttRaw, crew, hasCrew := travelTime(d, prof, eff.effCruise, in.Speed)
		tt := round(ttRaw)
		outcome := outSettle
		if prof.DecelMode == "none-flyby" && !beamSailDelivery(pay, toggles) {
			outcome = outFlyby
		}
		if eff.lambdaBase > 0 {
			lam := eff.lambdaBase * eff.lambdaMult
			if pay.ID == "generation" && prof.ID != "one-g-flip" && prof.ID != "legacy-ftl" &&
				!toggles["artificial-gravity"] && tt > 10 {
				lam *= 2 // zero-g cruise context multiplier (README 6.3)
			}
			p := math.Exp(-lam * tt)
			if !(failureU(in.Seed, best.from, best.to, best.depart) < p) {
				outcome = outLost
			}
		}
		switch outcome {
		case outSettle:
			mat := round(best.arrive + eff.lag)
			ev := Event{Type: "SETTLE", From: best.from, To: best.to,
				Depart: fptr(best.depart), Arrive: fptr(best.arrive), Mature: fptr(mat)}
			if hasCrew {
				ev.CrewTime = fptr(round(crew))
			}
			emit(ev)
			gen := lastGen[best.to] + 1
			if !everSettled[best.to] && best.to != origin {
				gen = 1
			}
			lastGen[best.to] = gen
			nc := &colony{sys: best.to, parent: best.from, arrived: best.arrive, mature: mat, next: mat, gen: gen}
			colonies = append(colonies, nc)
			alive[best.to] = nc
			everSettled[best.to] = true
		case outLost:
			emit(Event{Type: "SHIP_LOST", From: best.from, To: best.to, Depart: fptr(best.depart), Arrive: fptr(best.arrive)})
			reserved[best.to] = true
			pending = append(pending, ship{from: best.from, to: best.to, depart: best.depart, arrive: best.arrive, outcome: outcome})
		case outFlyby:
			emit(Event{Type: "FLYBY", From: best.from, To: best.to, Depart: fptr(best.depart), Arrive: fptr(best.arrive)})
			reserved[best.to] = true
			pending = append(pending, ship{from: best.from, to: best.to, depart: best.depart, arrive: best.arrive, outcome: outcome})
		}
	}
	if eff.legacyMode {
		out := Result18{Schema: "public.world-systems.expansion.r18.v1", Branching: in.Branching,
			Colonies: []Colony18{}, Events: events18}
		if out.Events == nil {
			out.Events = []Event18{}
		}
		sort.Slice(colonies, func(i, j int) bool { return colonies[i].sys < colonies[j].sys })
		for _, c := range colonies {
			out.Colonies = append(out.Colonies, Colony18{ID: c.sys, Parent: c.parent, Arrived: c.arrived, Mature: c.mature})
		}
		out.Settled = len(colonies) - 1
		for _, c := range colonies {
			if c.sys != origin && c.mature <= in.End {
				out.Matured++
			}
		}
		return out, nil
	}
	out := Result{Schema: "public.world-systems.expansion.r23.v1", Branching: in.Branching,
		Colonies: []Colony{}, Events: events, Warnings: []string{}}
	if out.Events == nil {
		out.Events = []Event{}
	}
	sort.Slice(colonies, func(i, j int) bool {
		if colonies[i].sys != colonies[j].sys {
			return colonies[i].sys < colonies[j].sys
		}
		return colonies[i].gen < colonies[j].gen
	})
	maturedSys := map[string]bool{}
	for _, c := range colonies {
		out.Colonies = append(out.Colonies, Colony{ID: c.sys, Parent: c.parent, Arrived: c.arrived, Mature: c.mature, Generation: c.gen})
		if c.sys != origin && c.mature <= in.End {
			maturedSys[c.sys] = true
		}
	}
	out.Settled = 0
	for sys := range everSettled {
		if sys != origin {
			out.Settled++
		}
	}
	out.Matured = len(maturedSys)
	return out, nil
}

func main() {
	if len(os.Args) != 3 {
		fmt.Fprintln(os.Stderr, "usage: expansion scenario.json profiles.json")
		os.Exit(2)
	}
	raw, err := os.ReadFile(os.Args[1])
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
	var in Input
	if err = json.Unmarshal(raw, &in); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
	praw, err := os.ReadFile(os.Args[2])
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
	var profs Profiles
	if err = json.Unmarshal(praw, &profs); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
	result, err := simulate(in, profs)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
	if err = json.NewEncoder(os.Stdout).Encode(result); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
}
