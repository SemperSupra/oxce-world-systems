// R24 Sol-fixture in-system expansion engine.
// Implements the R24 design (README sections 2-5) with the R23 section 10
// tech-tree machinery and the R23 section 6.3 deterministic failure draw.
// Fixture data comes from sol.json (the file validate_sol.py checks);
// implementation-pinned ASSUMED constants come from model.json.
// Mirrors oracle.py. Public-original; measured fixture, synthetic runs.
package main

import (
	"encoding/json"
	"fmt"
	"math"
	"os"
	"sort"
	"strings"
)

func rnd(t float64) float64 { return math.Floor(t*1000000+0.5) / 1000000 }

func fnv1a64(data []byte) uint64 {
	h := uint64(14695981039346656037)
	for _, c := range data {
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
func drawU(seed int64, key string) float64 {
	z := splitmix64(uint64(seed) ^ fnv1a64([]byte(key)))
	return float64(z>>11) * (1.0 / 9007199254740992.0)
}
func failureU(seed int64, from, to string, depart float64) float64 {
	return drawU(seed, from+"|"+to+"|"+fmt.Sprintf("%.6f", depart))
}

// ---- sol.json ----
type SolBody struct {
	ID       string `json:"id"`
	LightLag *struct {
		Min float64 `json:"min"`
		Max float64 `json:"max"`
	} `json:"light_lag_one_way_min"`
}
type SolWindow struct {
	Pair        string   `json:"pair"`
	HohmannDays float64  `json:"hohmann_days"`
	SynodicDays *float64 `json:"synodic_days"`
}
type SolDV struct {
	To  string  `json:"to"`
	Leg string  `json:"leg"`
	DV  float64 `json:"dv"`
}
type SolNode struct {
	ID      string   `json:"id"`
	Tier    string   `json:"tier"`
	Prereqs []string `json:"prereqs"`
}
type Sol struct {
	Bodies    []SolBody   `json:"bodies"`
	Windows   []SolWindow `json:"windows"`
	DVBudgets []SolDV     `json:"dv_budgets_km_s_from_leo"`
	TechTree  struct {
		Nodes []SolNode `json:"nodes"`
	} `json:"tech_tree"`
	Origins struct {
		Candidates []string `json:"breakaway_candidates"`
	} `json:"origins"`
}

// ---- model.json ----
type ModelPayload struct {
	Lambda float64 `json:"failure_rate_per_year"`
	Mult   float64 `json:"accrual_multiplier"`
	Rule   string  `json:"lag_rule"`
}
type ModelProp struct {
	Tier        string   `json:"tier"`
	DVCap       float64  `json:"dv_capability_km_s"`
	DVCapRefuel *float64 `json:"dv_capability_with_orbital_refuelling_km_s"`
	GatingNode  *string  `json:"gating_node"`
	Window      string   `json:"window_behaviour"`
	Mult        float64  `json:"transfer_multiplier"`
	RelaxedMult *float64 `json:"relaxed_transfer_multiplier"`
	Payloads    []string `json:"payloads"`
}
type ModelLegOverride struct {
	DV           float64  `json:"dv_km_s"`
	TransferDays *float64 `json:"transfer_days"`
	AeroDep      bool     `json:"aerocapture_dependent"`
}
type Model struct {
	Time struct {
		Start    float64 `json:"start_year"`
		DPY      float64 `json:"days_per_year"`
		Lag      float64 `json:"maturation_years"`
		Interval float64 `json:"launch_interval_years"`
		Seed     int64   `json:"scenario_seed"`
	} `json:"time"`
	Payloads     map[string]json.RawMessage `json:"payloads"`
	Propulsion   map[string]ModelProp       `json:"propulsion"`
	LegOverrides map[string]json.RawMessage `json:"leg_overrides"`
	TechCosts    map[string]interface{}     `json:"tech_costs_research_points"`
	Accrual      struct {
		Base  float64 `json:"base_rate_points_per_year"`
		Home  float64 `json:"homeworld_site_factor"`
		Other float64 `json:"other_site_factor"`
	} `json:"accrual"`
	PreUnlocked []string               `json:"pre_unlocked_at_origin"`
	Admission   map[string]interface{} `json:"admission_gates"`
	MatGates    struct {
		Default []string `json:"default_beyond_moon"`
		Titan   []string `json:"titan"`
		Triton  []string `json:"triton"`
	} `json:"maturation_gates"`
	Breakaway   map[string]interface{} `json:"breakaway_sets"`
	Excluded    map[string]string      `json:"excluded_targets"`
	AeroPenalty float64                `json:"aerocapture_absent_penalty_km_s"`
}

// ---- fixture ----
type Leg struct {
	DV           float64
	TransferDays float64
	SynodicDays  *float64
	Aerocapture  bool
}
type Fixture struct {
	Sol            Sol
	Model          Model
	Bodies         map[string]*SolBody
	BodyOrder      []string
	Legs           map[string]*Leg
	Nodes          map[string]*SolNode
	Costs          map[string]float64
	Excluded       map[string]bool
	Admission      map[string][]string
	BreakawaySets  map[string][]string
	Payloads       map[string]ModelPayload
	MatGateBody    map[string][]string
	MatGateDefault []string
	Candidates     map[string]bool
	Origin         string
	DPY            float64
}

var windowPair = map[string]string{
	"moon": "earth-moon", "venus-cloud": "earth-venus", "mercury": "earth-mercury",
	"mars": "earth-mars", "ceres": "earth-ceres", "belt-general": "earth-ceres",
	"europa": "earth-jupiter", "ganymede": "earth-jupiter", "callisto": "earth-jupiter",
	"enceladus": "earth-saturn", "titan": "earth-saturn", "triton": "earth-neptune",
	"free-space": "earth-moon",
}

func loadFixture(sol Sol, model Model) (*Fixture, error) {
	fx := &Fixture{Sol: sol, Model: model, Bodies: map[string]*SolBody{},
		Legs: map[string]*Leg{}, Nodes: map[string]*SolNode{}, Costs: map[string]float64{},
		Excluded: map[string]bool{}, Admission: map[string][]string{},
		BreakawaySets: map[string][]string{}, MatGateBody: map[string][]string{},
		Payloads:   map[string]ModelPayload{},
		Candidates: map[string]bool{}, Origin: "earth", DPY: model.Time.DPY}
	for i := range sol.Bodies {
		fx.Bodies[sol.Bodies[i].ID] = &sol.Bodies[i]
		fx.BodyOrder = append(fx.BodyOrder, sol.Bodies[i].ID)
	}
	for i := range sol.TechTree.Nodes {
		fx.Nodes[sol.TechTree.Nodes[i].ID] = &sol.TechTree.Nodes[i]
	}
	for k, raw := range model.Payloads {
		var p ModelPayload
		if err := json.Unmarshal(raw, &p); err == nil {
			fx.Payloads[k] = p
		}
	}
	for k, v := range model.TechCosts {
		if f, ok := v.(float64); ok {
			fx.Costs[k] = f
		}
	}
	for k := range model.Excluded {
		fx.Excluded[k] = true
	}
	for k, v := range model.Admission {
		if arr, ok := v.([]interface{}); ok {
			var gates []string
			for _, x := range arr {
				gates = append(gates, x.(string))
			}
			fx.Admission[k] = gates
		}
	}
	for k, v := range model.Breakaway {
		if arr, ok := v.([]interface{}); ok {
			var set []string
			for _, x := range arr {
				set = append(set, x.(string))
			}
			fx.BreakawaySets[k] = set
		}
	}
	for _, c := range sol.Origins.Candidates {
		fx.Candidates[c] = true
	}
	fx.MatGateDefault = model.MatGates.Default
	if _, ok := fx.Bodies["titan"]; ok {
		fx.MatGateBody["titan"] = model.MatGates.Titan
	}
	if _, ok := fx.Bodies["triton"]; ok {
		fx.MatGateBody["triton"] = model.MatGates.Triton
	}
	windows := map[string]*SolWindow{}
	for i := range sol.Windows {
		windows[sol.Windows[i].Pair] = &sol.Windows[i]
	}
	ee := map[string][]SolDV{}
	for _, d := range sol.DVBudgets {
		if strings.Contains(d.Leg, "LEO to surface") || strings.Contains(d.Leg, "LEO to orbit") ||
			strings.Contains(d.Leg, "LEO to low") || strings.Contains(d.Leg, "with aerocapture") {
			ee[d.To] = append(ee[d.To], d)
		}
	}
	for _, dest := range fx.BodyOrder {
		if dest == fx.Origin {
			continue
		}
		w := windows[windowPair[dest]]
		leg := &Leg{TransferDays: w.HohmannDays, SynodicDays: w.SynodicDays}
		var ov ModelLegOverride
		ovRaw, hasOv := model.LegOverrides[dest]
		if hasOv {
			if err := json.Unmarshal(ovRaw, &ov); err != nil {
				hasOv = false
			}
		}
		if hasOv {
			leg.DV = ov.DV
			if ov.TransferDays != nil {
				leg.TransferDays = *ov.TransferDays
			}
			leg.Aerocapture = ov.AeroDep
		} else {
			cands := ee[dest]
			if len(cands) == 0 {
				return nil, fmt.Errorf("no dv budget for %s", dest)
			}
			pick := cands[0]
			for _, c := range cands {
				if strings.Contains(c.Leg, "with aerocapture") {
					pick = c
					leg.Aerocapture = true
				}
			}
			leg.DV = pick.DV
		}
		fx.Legs[dest] = leg
	}
	return fx, nil
}

func (fx *Fixture) lagMin(body string) float64 {
	b := fx.Bodies[body]
	if b == nil || b.LightLag == nil {
		return 0
	}
	return (b.LightLag.Min + b.LightLag.Max) / 2
}
func (fx *Fixture) transferYears(dest, prof, windowMode string) float64 {
	base := fx.Legs[dest].TransferDays / fx.DPY
	p := fx.Model.Propulsion[prof]
	if windowMode == "relaxed" && p.RelaxedMult != nil {
		return base * *p.RelaxedMult
	}
	return base * p.Mult
}
func (fx *Fixture) legDV(dest string, tech map[string]bool) float64 {
	e := fx.Legs[dest]
	dv := e.DV
	if e.Aerocapture && !tech["aerocapture-routine"] {
		dv += fx.Model.AeroPenalty
	}
	return dv
}
func (fx *Fixture) capability(prof string, tech map[string]bool) float64 {
	p := fx.Model.Propulsion[prof]
	if prof == "chem" && tech["orbital-refuelling"] && p.DVCapRefuel != nil {
		return *p.DVCapRefuel
	}
	return p.DVCap
}
func (fx *Fixture) profileUsable(prof string, tech map[string]bool, tiers map[string]bool, payload string) bool {
	p := fx.Model.Propulsion[prof]
	if !tiers[p.Tier] {
		return false
	}
	if p.GatingNode != nil && !tech[*p.GatingNode] {
		return false
	}
	for _, pl := range p.Payloads {
		if pl == payload {
			return true
		}
	}
	return false
}
func (fx *Fixture) chooseProfile(mode, dest string, tech map[string]bool, tiers map[string]bool, payload string) (string, bool) {
	dv := fx.legDV(dest, tech)
	order := []string{mode}
	if mode == "best" {
		order = []string{"fusion-in-system", "ntp", "nep", "chem", "sep-ion"}
	}
	for _, prof := range order {
		if !fx.profileUsable(prof, tech, tiers, payload) {
			continue
		}
		if fx.capability(prof, tech)+1e-9 < dv {
			continue
		}
		return prof, true
	}
	return "", false
}
func (fx *Fixture) windowAlign(ready float64, dest, prof, windowMode string, start float64) float64 {
	p := fx.Model.Propulsion[prof]
	if windowMode == "relaxed" || p.Window != "strict" {
		return ready
	}
	syn := fx.Legs[dest].SynodicDays
	if syn == nil {
		return ready
	}
	synY := *syn / fx.DPY
	k := math.Ceil((ready-start)/synY - 1e-9)
	if k < 0 {
		k = 0
	}
	return start + k*synY
}
func (fx *Fixture) matGate(body string) []string {
	if body == fx.Origin || body == "moon" {
		return nil
	}
	if g, ok := fx.MatGateBody[body]; ok {
		return g
	}
	return fx.MatGateDefault
}

func payloadLag(rule string, base float64) float64 {
	switch rule {
	case "identity":
		return base
	case "10 + 0.5*lag":
		return 10 + 0.5*base
	case "lag + 20":
		return base + 20
	case "0.5*lag, floor 2":
		return math.Max(0.5*base, 2.0)
	case "0.75*lag":
		return 0.75 * base
	}
	return base
}

// ---- R27 polities (polities.json + scenario additions) ----
// exportControlThreshold mirrors polities.json
// political_traits[diffusion_policy].guarded.export_control_relations_threshold.
const exportControlThreshold = -0.25

// R27 slice 2 constants, pinned from r25/civ.json (drift_model,
// relations_model) and r27/polities.json (constants,
// overlap_model.membership_dynamics), as slice 1 pinned the threshold.
const (
	driftRate       = 0.002 // civ.json drift_rate_per_year
	isoRefYears     = 10.0  // civ.json isolation_reference_years
	contactPull     = 0.01  // civ.json contact_pull_value
	relationsRate   = 0.05  // civ.json relations_rate_per_year
	turnoverRate    = 0.01  // polities.json turnover_rate_per_year
	membershipFloor = 0.05  // polities.json membership_floor
	kinshipOverlap  = 0.5   // polities.json shared_membership_kinship_overlap
	affinityCoef    = 0.3   // polities.json polity_affinity_coefficient
)

// R27 slice 3 constants, pinned from r25/civ.json (thresholds) and
// r27/polities.json (political_traits[secession_posture].values).
const (
	schismBase      = 0.6   // civ.json thresholds.schism
	secedeBase      = 0.75  // civ.json thresholds.secede
	secedeRelations = -0.25 // civ.json thresholds.secede_relations
	stockCapYears   = 5.0   // civ.json resources.stock_cap_years
	declineDelta    = 0.2   // civ.json decline_model.delta_per_year
	pMin            = 0.2   // civ.json population_model.p_min
)

type econSpec struct {
	lsProd          float64
	propProd        float64
	indProd         float64
	capMult         float64
	exportMargin    float64
	lsBonus         float64
	depSel          string // "nearest", "same-first", "same-only"
	commonsCompZero bool
}

var econPostures = map[string]econSpec{
	"neutral":  {1.0, 1.0, 1.0, 1.0, 0.2, 0.0, "nearest", false},
	"market":   {1.0, 1.1, 1.25, 0.6, 0.2, 0.0, "nearest", false},
	"planned":  {1.15, 1.0, 1.0, 1.5, 0.2, 0.05, "same-first", false},
	"autarkic": {1.0, 0.9, 0.9, 1.25, 0.2, 0.0, "same-only", false},
	"commons":  {1.1, 1.0, 0.9, 1.0, 0.3, 0.0, "nearest", true},
}

// postureMods is one secession_posture value's modifiers
// (polities.json political_traits[secession_posture].values): the
// schism/secede threshold modifiers and the post-secession
// R_pol(parent, new) floor of design section 7.
type postureMods struct{ schism, secede, floor float64 }

var postureTable = map[string]postureMods{
	"tolerant":    {-0.05, -0.1, -0.25},
	"neutral":     {0.0, 0.0, -0.25},
	"suppressive": {0.05, 0.1, -0.25},
	"confederal":  {-0.1, -0.2, 0.0},
}

// clampThresh: design section 4 - posture-modified thresholds are
// clamped to (0, 1]. The design values never reach the clamp.
func clampThresh(x float64) float64 { return clampF(x, 1e-6, 1.0) }

var membershipCaps = map[string]int{"exclusive": 1, "dual": 2, "open": 1 << 30}

func clampF(x, lo, hi float64) float64 {
	if x < lo {
		return lo
	}
	if x > hi {
		return hi
	}
	return x
}

func sortedFloatKeys(m map[string]float64) []string {
	keys := make([]string, 0, len(m))
	for k := range m {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	return keys
}

// finaliseWeights renormalises a weight vector to sum 1 on the 6dp grid:
// round each weight, then give the residual to the maximum-weight entry
// (ties by polity id). Mirrors oracle.py exactly.
func finaliseWeights(raw map[string]float64) map[string]float64 {
	out := map[string]float64{}
	if len(raw) == 0 {
		return out
	}
	keys := sortedFloatKeys(raw)
	ssum := 0.0
	for _, p := range keys {
		ssum += raw[p]
	}
	tot := 0.0
	for _, p := range keys {
		out[p] = rnd(raw[p] / ssum)
		tot += out[p]
	}
	residual := rnd(1.0 - tot)
	if residual != 0 {
		top := keys[0]
		for _, p := range keys[1:] {
			if out[p] > out[top] {
				top = p
			}
		}
		out[top] = rnd(out[top] + residual)
	}
	return out
}

// turnoverWeights is the pure R27 section 3.4 turnover law (mirrors
// oracle.py): relax toward the contact-neighbourhood mix (self and each
// neighbour weighted 1) by at most turnoverRate*dt, drop sub-floor
// memberships (never the maximum-weight entry), renormalise. An empty
// neighbour list - or zero dt - is the identity: isolation preserves
// the founding mix exactly.
func turnoverWeights(own map[string]float64, neighbours []map[string]float64, dt float64) (map[string]float64, []string, []string) {
	if len(neighbours) == 0 || dt <= 0 {
		cp := map[string]float64{}
		for k, v := range own {
			cp[k] = v
		}
		return cp, nil, nil
	}
	tot := map[string]float64{}
	vecs := append([]map[string]float64{own}, neighbours...)
	for _, vec := range vecs {
		for _, p := range sortedFloatKeys(vec) {
			tot[p] += vec[p]
		}
	}
	count := float64(1 + len(neighbours))
	step := turnoverRate * dt
	moved := map[string]float64{}
	union := map[string]bool{}
	for p := range own {
		union[p] = true
	}
	for p := range tot {
		union[p] = true
	}
	ukeys := make([]string, 0, len(union))
	for p := range union {
		ukeys = append(ukeys, p)
	}
	sort.Strings(ukeys)
	for _, p := range ukeys {
		w0 := own[p]
		d := tot[p]/count - w0
		if d > step {
			d = step
		} else if d < -step {
			d = -step
		}
		moved[p] = w0 + d
	}
	kept := map[string]float64{}
	for p, w := range moved {
		if w >= membershipFloor {
			kept[p] = w
		}
	}
	if len(moved) > 0 {
		mkeys := sortedFloatKeys(moved)
		top := mkeys[0]
		for _, p := range mkeys[1:] {
			if moved[p] > moved[top] {
				top = p
			}
		}
		if _, ok := kept[top]; !ok {
			kept[top] = moved[top]
		}
	}
	var gained, lost []string
	for p := range kept {
		if _, ok := own[p]; !ok {
			gained = append(gained, p)
		}
	}
	for p := range own {
		if _, ok := kept[p]; !ok {
			lost = append(lost, p)
		}
	}
	sort.Strings(gained)
	sort.Strings(lost)
	return finaliseWeights(kept), gained, lost
}

// primaryOf: section 1 - the maximum-weight entry, ties by polity id.
func primaryOf(m map[string]float64) string {
	keys := sortedFloatKeys(m)
	best := keys[0]
	for _, p := range keys[1:] {
		if m[p] > m[best] {
			best = p
		}
	}
	return best
}

func weightsEqual(a, b map[string]float64) bool {
	if len(a) != len(b) {
		return false
	}
	for k, v := range a {
		if bv, ok := b[k]; !ok || bv != v {
			return false
		}
	}
	return true
}

type PolityDef struct {
	ID          string  `json:"id"`
	Seat        string  `json:"seat"`
	DriftOffset float64 `json:"drift_offset"`
	Tech        struct {
		Unlocked   []string `json:"unlocked"`
		TierAccess []string `json:"tier_access"`
		Mult       *float64 `json:"accrual_rate_multiplier"`
		Priority   []string `json:"research_priority"`
	} `json:"tech"`
	LaunchPolicy *struct {
		Interval *float64 `json:"launch_interval_years"`
	} `json:"launch_policy"`
	Traits struct {
		DiffusionPolicy  string `json:"diffusion_policy"`
		MembershipRegime string `json:"membership_regime"`
		// R27 slice 3 additions (sections 4, 7, 8)
		LaunchAuthority  string `json:"launch_authority"`
		SecessionPosture string `json:"secession_posture"`
		Establishment    string `json:"establishment"`
		EconomicPosture  string `json:"economic_posture"`
	} `json:"traits"`
	Belief *struct {
		OfficialPackage *string `json:"official_package"`
	} `json:"belief"`
}

// R27 slice 2 founding declarations (scenario input additions).
type FoundingShare struct {
	Polity string  `json:"polity"`
	Weight float64 `json:"weight"`
}
type FoundingDecl struct {
	To        string          `json:"to"`
	FoundedBy []FoundingShare `json:"founded_by"`
}
type PolPair struct {
	A string  `json:"a"`
	B string  `json:"b"`
	R float64 `json:"r"`
}
type PolitiesFile struct {
	FoundingFixture struct {
		ID       string      `json:"id"`
		Polities []PolityDef `json:"polities"`
		Initial  struct {
			Pairs []PolPair `json:"pairs"`
		} `json:"initial_polity_relations"`
	} `json:"founding_fixture"`
}

// ---- scenario ----
type SchedEntry struct {
	Year  float64 `json:"year"`
	Node  string  `json:"node"`
	Scope string  `json:"scope"`
}
type Input struct {
	EndYear      *float64     `json:"end_year"`
	StartYear    *float64     `json:"start_year"`
	Payload      string       `json:"payload_profile"`
	Lag          *float64     `json:"maturation_years"`
	Lambda       *float64     `json:"failure_rate_per_year"`
	Ts           *float64     `json:"settlement_lifetime_years"`
	Seed         *int64       `json:"scenario_seed"`
	Interval     *float64     `json:"launch_interval_years"`
	Propulsion   string       `json:"propulsion"`
	WindowMode   string       `json:"window_mode"`
	TechMode     string       `json:"tech_mode"`
	Tiers        []string     `json:"tech_tiers_enabled"`
	ResearchRate *float64     `json:"research_rate"`
	Diffusion    *bool        `json:"diffusion"`
	Breakaway    *bool        `json:"breakaway"`
	Jitter       *bool        `json:"discovery_jitter"`
	Priority     []string     `json:"research_priority"`
	Scheduled    []SchedEntry `json:"scheduled_unlocks"`
	// R27 slice 1 additions
	PolityMode      string          `json:"polity_mode"`
	Polities        json.RawMessage `json:"polities"`
	PolityRelations []PolPair       `json:"polity_relations"`
	FoundedBy       json.RawMessage `json:"founded_by"`
	PolitiesData    json.RawMessage `json:"-"`
	// R27 slice 2 additions
	Foundings []FoundingDecl `json:"foundings"`
	// R27 slice 3 addition: scenario drift-rate multiplier (the R25
	// Arm B / R27 Arm D cell parameter). Default 1.0; the effective
	// rate is driftRate * multiplier, applied to drift accrual and
	// the founding transit increment. Inert when omitted (x1.0 is
	// exact in IEEE-754).
	DriftRateMult *float64 `json:"drift_rate_multiplier"`
	// R27 slice 4 additions (additive behind economic_mode)
	EconomicMode   string             `json:"economic_mode"`
	LocalFractions map[string]float64 `json:"body_local_fractions"`
}

type colony struct {
	body, parent, originID string
	arrived                float64
	mature                 *float64
	matureEmitted          bool
	tech, latent           map[string]bool
	accrued, tLast         float64
	target                 string
	hasTarget              bool
	expired, isOrigin      bool
	originSince            *float64
	next                   float64
	// R27 slice 1 (zero/empty outside polity mode)
	polity     string
	isSeat     bool
	tierAccess map[string]bool // nil = no polity tier bound
	accMult    float64
	priority   []string
	interval   float64
	// R27 slice 2 polity state (polity mode only)
	memberships   map[string]float64
	drift         float64
	civLast       float64
	iso           float64
	lastLaunchTo  string
	lastLaunchDep float64
	hasLastLaunch bool
	latentSender  map[string]*colony
	idx           int
	// R27 slice 3 polity state (polity mode only): threshold
	// crossings (R25 section 3.3, once per colony record), the
	// drift-reference re-basing SCHISM performs, and emergent-seat
	// attribution for a record that founded a polity by secession.
	schismed, seceded, driftRefSelf bool
	seatPolity, emergentParent      string
	// R27 slice 4 resource/dependency state (economic_mode only)
	pop                 float64
	lsStock             float64
	lsCoverage          float64
	depSupplier         *colony
	declineCause        string
	supplierLossPending bool
}
type shipT struct {
	arrive, depart   float64
	from, to, origin string
	tech             map[string]bool
	settle           bool
	polity           string
	priority         []string
	// R27 slice 2 departure snapshots (polity mode only)
	memberships map[string]float64
	d0Base      float64
	declared    bool
	declShares  []FoundingShare
	iRoute      float64
	travelYears float64
	launcher    *colony
}
type transferT struct {
	arrive   float64
	from, to string
	node     string
	// R27 slice 1: holder attribution; toSeat is the target seat's polity
	// id, empty for colony targets and outside polity mode.
	fromPolity, toPolity, toSeat string
	// R27 slice 2: the sending record (contact pull at activation).
	sender *colony
}

// polityDef is the validated in-engine form of a PolityDef.
type polityDef struct {
	id              string
	unlocked        []string
	tierAccess      map[string]bool
	accMult         float64
	priority        []string
	diffusionPolicy string
	launchInterval  *float64
	driftOffset     float64
	memberCap       int
	// R27 slice 3 additions (sections 4, 7, 8): the trait values the
	// threshold evaluation and the section 7 derivation read.
	memberRegime     string
	launchAuthority  string
	secessionPosture string
	schismMod        float64
	secedeMod        float64
	postFloor        float64
	establishment    string
	officialPackage  string
	economicPosture  string
}

// declT is a validated founding declaration: normalised weights plus
// the shares in declaration order (for founding GAINED events).
type declT struct {
	weights map[string]float64
	shares  []FoundingShare
}

// relPair is one colony-pair relations entry (R25 section 3.2 state).
type relPair struct {
	a, b  *colony
	value float64
	last  float64
}

type sim struct {
	fx                           *Fixture
	in                           Input
	start, end, lag, lam         float64
	interval                     float64
	seed                         int64
	payload                      string
	pay                          ModelPayload
	tiers                        map[string]bool
	techMode                     string
	researchRate                 float64
	diffusion, breakaway, jitter bool
	events                       []map[string]interface{}
	warnings                     []string
	colonies                     map[string]*colony
	colonyList                   []*colony
	ships                        []shipT
	transfers                    []transferT
	reserved                     map[string]bool
	everSettled                  map[string]bool
	routes                       map[[2]string]bool
	schedPending                 []SchedEntry
	now                          float64
	// R27 slice 1 polity layer state (inert when polityOn is false)
	polityOn      bool
	multi         bool
	polByID       map[string]*polityDef
	seats         []*colony // declaration order
	seatsByPolity []*colony // polity-id order, for seat-to-seat sends
	seatByPolity  map[string]*colony
	rpol          map[[2]string]float64
	refused       map[string]bool
	// R27 slice 2 state
	decls       map[string]*declT
	declUsed    map[string]bool
	relations   map[[2]int]*relPair
	lastPolityT float64
	// R27 slice 3 state: the effective drift rate (driftRate x the
	// scenario multiplier), emergent polities' seat records in
	// founding order, and the per-body POLITY_FOUNDED count that
	// drives the section 7 generation suffix.
	driftRateEff  float64
	emergentSeats []*colony
	foundedCount  map[string]int
	// R27 slice 4 state
	economicOn bool
}

func fptr(x float64) *float64 { return &x }

func (s *sim) newColony(body, parent, originID string, arrived float64, tech map[string]bool) *colony {
	c := &colony{body: body, parent: parent, originID: originID, arrived: arrived,
		tech: tech, latent: map[string]bool{}, tLast: arrived, next: arrived,
		accMult: 1.0, priority: s.in.Priority, interval: s.interval,
		memberships: map[string]float64{}, civLast: arrived,
		latentSender: map[string]*colony{}, idx: len(s.colonyList), pop: 1.0}
	s.colonies[body] = c
	s.colonyList = append(s.colonyList, c)
	return c
}

// newSeat creates a polity seat record: in colonyList (so accrual,
// candidate and launch iteration see it) but not in the body map.
func (s *sim) newSeat(originID string, arrived float64, tech map[string]bool, pol *polityDef) *colony {
	c := &colony{body: s.fx.Origin, parent: "", originID: originID, arrived: arrived,
		tech: tech, latent: map[string]bool{}, tLast: arrived, next: arrived,
		polity: pol.id, isSeat: true, tierAccess: pol.tierAccess,
		accMult: pol.accMult, interval: s.interval,
		memberships: map[string]float64{}, civLast: arrived,
		latentSender: map[string]*colony{}, idx: len(s.colonyList), pop: 1.0}
	if len(pol.priority) > 0 {
		c.priority = pol.priority
	} else {
		c.priority = s.in.Priority
	}
	if pol.launchInterval != nil {
		c.interval = *pol.launchInterval
	}
	s.colonyList = append(s.colonyList, c)
	return c
}

// holderRecords returns colonies (body map) plus seats in (body, polity)
// order. Legacy mode: exactly sortedBodies order.
func (s *sim) holderRecords() []*colony {
	recs := make([]*colony, 0, len(s.colonies)+len(s.seats))
	for _, c := range s.colonies {
		recs = append(recs, c)
	}
	recs = append(recs, s.seats...)
	sort.Slice(recs, func(i, j int) bool {
		if recs[i].body != recs[j].body {
			return recs[i].body < recs[j].body
		}
		return recs[i].polity < recs[j].polity
	})
	return recs
}

// memMult: section 3.2 accrual composition - the membership-weighted
// blend over the colony's CURRENT weights. Outside polity mode the
// slice-1 stored factor stands.
func (s *sim) memMult(c *colony) float64 {
	if !s.polityOn {
		return c.accMult
	}
	acc := 0.0
	for _, p := range sortedFloatKeys(c.memberships) {
		acc += c.memberships[p] * s.polByID[p].accMult
	}
	return acc
}

// tierOK: section 6 tier access - outside polity mode the slice-1
// stored set stands; in polity mode the union over CURRENT memberships.
func (s *sim) tierOK(c *colony, tier string) bool {
	if !s.polityOn {
		return c.tierAccess == nil || c.tierAccess[tier]
	}
	for p := range c.memberships {
		if s.polByID[p].tierAccess[tier] {
			return true
		}
	}
	return false
}

// sharedParentage: R25 section 3.2 kinship read, body-based as R25
// keys it by system.
func sharedParentage(a, b *colony) bool {
	return a.parent == b.body || b.parent == a.body ||
		(a.parent != "" && a.parent == b.parent)
}

// registerContact initialises a relations pair at first contact
// (R25 section 3.2: +0.8 shared parentage, +0.4 otherwise).
func (s *sim) registerContact(a, b *colony, t float64) {
	if a == b {
		return
	}
	key := [2]int{a.idx, b.idx}
	if key[0] > key[1] {
		key[0], key[1] = key[1], key[0]
	}
	if _, ok := s.relations[key]; ok {
		return
	}
	init := 0.4
	if sharedParentage(a, b) {
		init = 0.8
	}
	s.relations[key] = &relPair{a: a, b: b, value: init, last: t}
}

func (s *sim) effCost(c *colony, node string) float64 {
	cost := s.fx.Costs[node]
	if s.jitter {
		u := drawU(s.seed, c.body+"|"+node)
		cost *= 0.5 + u
	}
	return cost
}
func (s *sim) retarget(c *colony) {
	if s.techMode != "emergent" && s.techMode != "both" {
		c.hasTarget = false
		return
	}
	var avail []string
	for _, id := range s.fx.BodyOrder { // node iteration order irrelevant: min by (cost,id)
		_ = id
	}
	for nid, n := range s.fx.Nodes {
		if c.tech[nid] || c.latent[nid] || !s.tiers[n.Tier] {
			continue
		}
		// R27 section 6: the holder polity's tier_access bounds emergent
		// unlocks (and transfer activation, in the latent re-check).
		if !s.tierOK(c, n.Tier) {
			continue
		}
		ok := true
		for _, p := range n.Prereqs {
			if !c.tech[p] {
				ok = false
			}
		}
		if ok {
			avail = append(avail, nid)
		}
	}
	if len(avail) == 0 {
		c.hasTarget = false
		return
	}
	for _, want := range c.priority {
		for _, a := range avail {
			if a == want {
				c.target, c.hasTarget = want, true
				return
			}
		}
	}
	best := avail[0]
	for _, a := range avail[1:] {
		ca, cb := s.effCost(c, a), s.effCost(c, best)
		if ca < cb || (ca == cb && a < best) {
			best = a
		}
	}
	c.target, c.hasTarget = best, true
}
func (s *sim) accrualRate(c *colony) float64 {
	if c.mature == nil || c.expired {
		return 0
	}
	site := s.fx.Model.Accrual.Other
	if c.body == s.fx.Origin {
		site = s.fx.Model.Accrual.Home
	}
	// R27 section 3.2: accrual is membership-weighted (memMult);
	// single-membership colonies blend to the founding polity's
	// multiplier (1.0 outside polity mode / neutral template).
	return s.researchRate * s.pay.Mult * site * s.memMult(c)
}
func (s *sim) emit(ev map[string]interface{}) { s.events = append(s.events, ev) }

func (s *sim) sendDiffusion(c *colony, node string, t float64) {
	if !s.diffusion || s.techMode == "off" {
		return
	}
	sp := c.polity
	emitSend := func(tgt *colony, toSeat string) {
		lagY := math.Abs(s.fx.lagMin(c.body)-s.fx.lagMin(tgt.body)) / (60 * 24 * s.fx.DPY)
		s.transfers = append(s.transfers, transferT{arrive: t + lagY, from: c.body,
			to: tgt.body, node: node, fromPolity: sp, toPolity: tgt.polity, toSeat: toSeat,
			sender: c})
		if s.polityOn {
			// Transmission counterparts are in contact (R25 3.2).
			s.registerContact(c, tgt, t)
		}
		ev := map[string]interface{}{"type": "TECH_SEND", "from": c.body, "to": tgt.body,
			"node": node, "at": rnd(t), "arrive": rnd(t + lagY)}
		if s.multi {
			ev["from_polity"] = sp
			ev["to_polity"] = tgt.polity
		}
		s.emit(ev)
	}
	// Seat-to-seat diffusion on the shared origin body (R27 section 6:
	// Earth-internal lag is minutes - effectively the same step; policy,
	// not distance, is the friction). Polity-id order.
	if c.isSeat {
		for _, s2 := range s.seatsByPolity {
			if s2 == c || s2.expired || s2.tech[node] {
				continue
			}
			if s.polByID[sp].diffusionPolicy == "closed" {
				continue // closed: the send is never emitted (section 4)
			}
			emitSend(s2, s2.polity)
		}
	}
	var edges [][2]string
	for e := range s.routes {
		edges = append(edges, e)
	}
	sort.Slice(edges, func(i, j int) bool {
		if edges[i][0] != edges[j][0] {
			return edges[i][0] < edges[j][0]
		}
		return edges[i][1] < edges[j][1]
	})
	for _, e := range edges {
		var other string
		if e[0] == c.body {
			other = e[1]
		} else if e[1] == c.body {
			other = e[0]
		} else {
			continue
		}
		if other == s.fx.Origin && s.polityOn {
			// Home-flow (R27 section 6): a colony's gain reaches its own
			// polity's seat over the route graph. Intra-polity by
			// construction in slice 1, so the inter-polity gate cannot
			// apply; reverse export control is NOT_RUN here.
			tgt := s.seatByPolity[sp]
			if tgt == nil || tgt.expired || tgt.tech[node] {
				continue
			}
			emitSend(tgt, sp)
			continue
		}
		oc := s.colonies[other]
		if oc == nil || oc.expired || oc.tech[node] {
			continue
		}
		if sp != "" && oc.polity != "" && sp != oc.polity &&
			s.polByID[sp].diffusionPolicy == "closed" {
			continue // closed: inter-polity sends never occur (section 4)
		}
		emitSend(oc, "")
	}
}
func (s *sim) gain(c *colony, node, cause string, t float64, sender *colony) {
	if s.polityOn && cause == "transfer" && sender != nil {
		// R25 section 3.1 contact pull: an activating transmission
		// from a lower-drift colony pulls the receiver toward home.
		if sender.drift < c.drift {
			c.drift = math.Max(0, c.drift-contactPull)
			c.drift = rnd(c.drift)
		}
	}
	c.tech[node] = true
	delete(c.latent, node)
	ev := map[string]interface{}{"type": "TECH_UNLOCK", "colony": c.body, "node": node,
		"cause": cause, "at": rnd(t)}
	if s.multi {
		ev["polity"] = c.polity
	}
	s.emit(ev)
	s.sendDiffusion(c, node, t)
	s.retarget(c)
	s.checkMaturation(c, t)
	s.checkBreakaway(c, t)
}
func (s *sim) checkMaturation(c *colony, t float64) {
	if c.mature != nil || c.expired {
		return
	}
	for _, g := range s.fx.matGate(c.body) {
		if !c.tech[g] {
			return
		}
	}
	m := math.Max(c.arrived+s.lag, t)
	c.mature = fptr(m)
	if m <= t {
		s.emit(map[string]interface{}{"type": "MATURE", "colony": c.body, "at": rnd(m)})
		c.matureEmitted = true
		c.tLast = m
		s.retarget(c)
	}
}
func (s *sim) checkBreakaway(c *colony, t float64) {
	if !s.breakaway || c.isOrigin || c.mature == nil || c.expired {
		return
	}
	if !s.fx.Candidates[c.body] {
		return
	}
	need, ok := s.fx.BreakawaySets[c.body]
	if !ok {
		return
	}
	for _, n := range need {
		if !c.tech[n] {
			return
		}
	}
	c.isOrigin = true
	c.originSince = fptr(t)
	if t > c.next {
		c.next = t
	}
	s.emit(map[string]interface{}{"type": "ORIGIN", "colony": c.body, "at": rnd(t)})
}
func (s *sim) advanceAccrual(t float64) {
	for _, c := range s.colonyList {
		if c.mature == nil {
			continue
		}
		r := s.accrualRate(c)
		frm := math.Max(c.tLast, *c.mature)
		if r > 0 && t > frm {
			c.accrued += r * (t - frm)
		}
		if t > c.tLast {
			c.tLast = t
		}
	}
}

type launchCand struct {
	key            [2]float64
	from, to, prof string
	dep, arr, tt   float64
	col            *colony
	polity         string
}

func (s *sim) nextLaunch() *launchCand {
	var best *launchCand
	for _, c := range s.colonyList {
		if c.expired || !c.isOrigin || c.mature == nil {
			continue
		}
		if s.in.Ts != nil && !(math.Max(c.next, s.now)-c.arrived < *s.in.Ts) {
			continue
		}
		ready := math.Max(c.next, s.now)
		for _, dest := range s.fx.BodyOrder {
			if dest == s.fx.Origin {
				continue
			}
			if _, ok := s.colonies[dest]; ok {
				continue
			}
			if s.reserved[dest] || s.fx.Excluded[dest] {
				continue
			}
			gateOK := true
			for _, g := range s.fx.Admission[dest] {
				if !c.tech[g] {
					gateOK = false
				}
			}
			if !gateOK {
				continue
			}
			prof, ok := s.fx.chooseProfile(s.in.Propulsion, dest, c.tech, s.tiers, s.payload)
			if !ok {
				continue
			}
			dep := s.fx.windowAlign(ready, dest, prof, s.in.WindowMode, s.start)
			tt := s.fx.transferYears(dest, prof, s.in.WindowMode)
			arr := dep + tt
			if arr > s.end || dep > s.end {
				continue
			}
			cand := &launchCand{from: c.body, to: dest, prof: prof, dep: dep, arr: arr, tt: tt, col: c, polity: c.polity}
			// Final tie-break is the launching record's polity: two seats
			// share body and can tie on (dep, arr, dest). Empty outside
			// polity mode, so legacy ordering is unchanged.
			if best == nil || dep < best.dep || (dep == best.dep && (arr < best.arr ||
				(arr == best.arr && (c.body < best.from || (c.body == best.from &&
					(dest < best.to || (dest == best.to && c.polity < best.polity))))))) {
				best = cand
			}
		}
	}
	return best
}

// relationsTarget: R25 section 3.2 target with R27 section 3.3's two
// changes - kinship is the MAX of the shared-parentage value and the
// shared-membership value (+0.2 each, same drift-difference decay),
// and the target gains the polity-affinity term +0.3 * Rbar_pol(a,b)
// over the previous step's R_pol. The belief term is 0 here (belief
// is NOT_RUN in this engine); competition is the launch clause only
// (no dependency edges exist in this engine).
func (s *sim) relationsTarget(a, b *colony) float64 {
	comp := 0.0
	if a.hasLastLaunch && b.hasLastLaunch && a.lastLaunchTo == b.lastLaunchTo &&
		math.Abs(a.lastLaunchDep-b.lastLaunchDep) <= s.interval {
		comp = 0.3
	}
	if s.economicOn {
		if a.depSupplier != nil && a.depSupplier == b.depSupplier {
			comp = 0.3
		}
		pa, pb := s.polByID[a.polity], s.polByID[b.polity]
		if pa != nil && pb != nil &&
			econPostures[pa.economicPosture].commonsCompZero &&
			econPostures[pb.economicPosture].commonsCompZero {
			comp = 0.0
		}
	}
	dd := math.Abs(a.drift - b.drift)
	kin := 0.0
	if dd <= 0.5 && sharedParentage(a, b) {
		kin = 0.2
	}
	if dd <= 0.5 && (len(a.memberships) >= 2 || len(b.memberships) >= 2) {
		om := 0.0
		union := map[string]bool{}
		for p := range a.memberships {
			union[p] = true
		}
		for p := range b.memberships {
			union[p] = true
		}
		ukeys := make([]string, 0, len(union))
		for p := range union {
			ukeys = append(ukeys, p)
		}
		sort.Strings(ukeys)
		for _, p := range ukeys {
			om += math.Min(a.memberships[p], b.memberships[p])
		}
		if om >= kinshipOverlap && kin < 0.2 {
			kin = 0.2
		}
	}
	aff := 0.0
	for _, p := range sortedFloatKeys(a.memberships) {
		for _, q := range sortedFloatKeys(b.memberships) {
			if p == q {
				continue
			}
			key := [2]string{p, q}
			if key[0] > key[1] {
				key[0], key[1] = key[1], key[0]
			}
			aff += a.memberships[p] * b.memberships[q] * s.rpol[key]
		}
	}
	return clampF(0.8-1.6*dd-comp+kin+affinityCoef*aff, -1, 1)
}

// polityStep is the R27 polity sub-step (design section 10: inside
// R25 section 6's step 3, in the order drift accrual, colony
// relations relaxation, polity-relations relaxation, membership
// turnover, threshold evaluation (slice 3, section 10: POLITY_FOUNDED
// immediately after its SECEDE); evaluated at each scheduler step,
// after expiries and before accrual, with per-entity clocks).
func (s *sim) polityStep(t float64) {
	dtStep := t - s.lastPolityT
	s.lastPolityT = t
	recs := s.holderRecords()
	// (i) drift accrual (R25 3.1): dD/dt = drift_rate * I, per-record
	// clock; seats have I = 0 (same body as the reference seat).
	dts := map[int]float64{}
	for _, c := range recs {
		if c.expired {
			continue
		}
		dt := t - c.civLast
		dts[c.idx] = dt
		if dt > 0 {
			if c.iso > 0 {
				c.drift = clampF(rnd(c.drift+s.driftRateEff*c.iso*dt), 0, 1)
			}
			c.civLast = t
		}
	}
	// (ib) R27 slice 4: resource stocks, DEPEND routing, and
	// decline/cascade/recover fixed point (economic_mode only).
	if s.economicOn {
		s.economicStep(t, recs, dts)
	}
	// (ii) colony relations relaxation (R25 3.2 linear approach,
	// per-pair clock), reading R_pol from the previous step.
	relKeys := make([][2]int, 0, len(s.relations))
	for k := range s.relations {
		relKeys = append(relKeys, k)
	}
	sort.Slice(relKeys, func(i, j int) bool {
		if relKeys[i][0] != relKeys[j][0] {
			return relKeys[i][0] < relKeys[j][0]
		}
		return relKeys[i][1] < relKeys[j][1]
	})
	for _, k := range relKeys {
		pr := s.relations[k]
		a, b := pr.a, pr.b
		if a.expired || b.expired {
			continue
		}
		dt := t - pr.last
		rstar := s.relationsTarget(a, b)
		pr.value = clampF(rnd(pr.value+
			clampF(rstar-pr.value, -relationsRate*dt, relationsRate*dt)), -1, 1)
		pr.last = t
	}
	// (iii) polity-relations relaxation (section 3.3): toward the
	// membership-weighted mean of the freshly relaxed colony-pair
	// relations of colonies holding p and q.
	if dtStep > 0 {
		rpKeys := make([][2]string, 0, len(s.rpol))
		for k := range s.rpol {
			rpKeys = append(rpKeys, k)
		}
		sort.Slice(rpKeys, func(i, j int) bool {
			if rpKeys[i][0] != rpKeys[j][0] {
				return rpKeys[i][0] < rpKeys[j][0]
			}
			return rpKeys[i][1] < rpKeys[j][1]
		})
		for _, k := range rpKeys {
			num, den := 0.0, 0.0
			for _, rk := range relKeys {
				pr := s.relations[rk]
				a, b := pr.a, pr.b
				if a.expired || b.expired {
					continue
				}
				w := a.memberships[k[0]]*b.memberships[k[1]] +
					a.memberships[k[1]]*b.memberships[k[0]]
				if w > 0 {
					num += w * pr.value
					den += w
				}
			}
			if den > 0 {
				target := num / den
				cur := s.rpol[k]
				s.rpol[k] = clampF(rnd(cur+
					clampF(target-cur, -relationsRate*dtStep, relationsRate*dtStep)), -1, 1)
			}
		}
	}
	// (iv) membership turnover (section 3.4). Seats are exempt: a
	// seat's membership is constitutive (it IS the polity's seat),
	// though seats count as neighbours in other colonies' mixes.
	adj := map[string]map[string]bool{}
	for e := range s.routes {
		if adj[e[0]] == nil {
			adj[e[0]] = map[string]bool{}
		}
		if adj[e[1]] == nil {
			adj[e[1]] = map[string]bool{}
		}
		adj[e[0]][e[1]] = true
		adj[e[1]][e[0]] = true
	}
	for _, c := range recs {
		if c.expired || c.isSeat {
			continue
		}
		dt := dts[c.idx]
		if dt <= 0 {
			continue
		}
		var nbrVecs []map[string]float64
		for _, r := range recs {
			if r == c || r.expired {
				continue
			}
			if adj[c.body][r.body] {
				nbrVecs = append(nbrVecs, r.memberships)
			}
		}
		if len(nbrVecs) == 0 {
			continue // isolated: the founding mix is preserved exactly
		}
		newW, gained, lost := turnoverWeights(c.memberships, nbrVecs, dt)
		if len(gained) > 0 || len(lost) > 0 || !weightsEqual(newW, c.memberships) {
			for _, p := range lost {
				s.emit(map[string]interface{}{"type": "MEMBERSHIP_LOST",
					"colony": c.body, "polity": p, "at": rnd(t), "cause": "turnover"})
			}
			c.memberships = newW
			for _, p := range gained {
				s.emit(map[string]interface{}{"type": "MEMBERSHIP_GAINED",
					"colony": c.body, "polity": p, "weight": rnd(newW[p]),
					"at": rnd(t), "cause": "turnover"})
			}
			c.polity = primaryOf(newW)
		}
	}
	// (v) threshold evaluation (R25 section 3.3; R27 sections 7, 10):
	// SCHISM then SECEDE per colony, in holder order, after turnover.
	// R25's thresholds read the colony's drift on the root scale
	// against an origin at 0; here the parent polity's seat carries
	// the polity's drift_offset, so the tests read the drift
	// DIFFERENCE from the parent seat - the quantity R25's own
	// drift-difference drivers read. Thresholds carry the parent
	// posture's section 4 modifiers. Belief causes are NOT_RUN in
	// this engine (no belief layer), so the cause set is
	// {drift, relations} and drift takes precedence, as in R25.
	for _, c := range recs {
		if c.expired || c.isSeat || c.seceded {
			continue
		}
		parent := c.polity
		pdef := s.polByID[parent]
		if pdef == nil {
			continue
		}
		seat := s.seatByPolity[parent]
		if seat == c {
			continue
		}
		dd := math.Abs(c.drift - pdef.driftOffset)
		if !c.schismed && dd >= clampThresh(schismBase+pdef.schismMod) {
			c.schismed = true
			c.driftRefSelf = true
			s.emit(map[string]interface{}{"type": "SCHISM",
				"colony": c.body, "at": rnd(t), "cause": "drift",
				"drift": rnd(c.drift)})
		}
		driftOK := dd >= clampThresh(secedeBase+pdef.secedeMod)
		relOK := false
		if seat != nil {
			if pr, ok := s.relations[relPairKey(c, seat)]; ok &&
				pr.value <= secedeRelations {
				relOK = true
			}
		}
		cause := ""
		if driftOK {
			cause = "drift"
		} else if relOK {
			cause = "relations"
		}
		if cause != "" {
			s.foundPolity(c, parent, pdef, cause, t)
		}
	}
}

// relPairKey is the relations-map key for two records (record-index
// order), as registerContact builds it.
func relPairKey(a, b *colony) [2]int {
	key := [2]int{a.idx, b.idx}
	if key[0] > key[1] {
		key[0], key[1] = key[1], key[0]
	}
	return key
}

func (s *sim) lsRates(c *colony) (prod, cons, cap float64) {
	pol := s.polByID[c.polity]
	posture := econPostures["neutral"]
	if pol != nil {
		if sp, ok := econPostures[pol.economicPosture]; ok {
			posture = sp
		}
	}
	cons = c.pop
	baseLF := 0.5
	if c.isSeat || c.body == s.fx.Origin || c.tech["closed-loop-eclss"] {
		baseLF = 1.0
	}
	if v, ok := s.in.LocalFractions[c.body]; ok {
		baseLF = v
	}
	lf := clampF(baseLF+posture.lsBonus, 0.0, 1.0)
	if lf >= 1.0-1e-9 {
		prod = cons * (1.0 + posture.exportMargin) * posture.lsProd
	} else {
		prod = cons * lf * posture.lsProd
	}
	cap = stockCapYears * posture.capMult * cons
	return prod, cons, cap
}

func (s *sim) bestSupplier(c *colony, recs []*colony) *colony {
	pol := s.polByID[c.polity]
	depSel := "nearest"
	if pol != nil {
		depSel = econPostures[pol.economicPosture].depSel
	}
	var best *colony
	bestSame := false
	bestDist := 0.0
	for _, r := range recs {
		if r == c || r.expired {
			continue
		}
		rProd, rCons, _ := s.lsRates(r)
		if !(rProd > rCons+1e-9) {
			continue
		}
		same := r.polity == c.polity
		if depSel == "same-only" && !same {
			continue
		}
		dist := math.Abs(s.fx.lagMin(c.body) - s.fx.lagMin(r.body))
		if best == nil {
			best, bestSame, bestDist = r, same, dist
			continue
		}
		better := false
		if depSel == "same-first" && same != bestSame {
			better = same
		} else if dist != bestDist {
			better = dist < bestDist
		} else if r.body != best.body {
			better = r.body < best.body
		} else {
			better = r.polity < best.polity
		}
		if better {
			best, bestSame, bestDist = r, same, dist
		}
	}
	return best
}

func (s *sim) economicStep(t float64, recs []*colony, dts map[int]float64) {
	for _, c := range recs {
		if c.expired {
			continue
		}
		dt := dts[c.idx]
		c.lsCoverage = 0
		if dt > 0 {
			if c.declineCause != "" {
				c.pop = rnd(c.pop * math.Exp(-declineDelta*dt))
			}
			prod, cons, cap := s.lsRates(c)
			c.lsStock = clampF(rnd(c.lsStock+(prod-cons)*dt), 0.0, cap)
		}
	}
	budgets := map[int]float64{}
	for _, d := range recs {
		if d.expired || d.depSupplier == nil || d.depSupplier.expired {
			continue
		}
		dt := dts[d.idx]
		if dt <= 0 {
			continue
		}
		dProd, dCons, dCap := s.lsRates(d)
		deficit := dCons - dProd
		if deficit <= 1e-9 {
			continue
		}
		sup := d.depSupplier
		sProd, sCons, sCap := s.lsRates(sup)
		b, ok := budgets[sup.idx]
		if !ok {
			b = math.Max(0.0, sProd-sCons)*dt + sup.lsStock
		}
		cov := math.Min(deficit, b/dt)
		if cov <= 1e-9 {
			continue
		}
		amt := cov * dt
		d.lsStock = clampF(rnd(d.lsStock+amt), 0.0, dCap)
		sup.lsStock = clampF(rnd(sup.lsStock-amt), 0.0, sCap)
		budgets[sup.idx] = b - amt
		d.lsCoverage = cov
	}
	for _, c := range recs {
		if c.expired {
			continue
		}
		cProd, cCons, _ := s.lsRates(c)
		deficit := cProd < cCons-1e-9
		if c.depSupplier != nil && c.depSupplier.expired {
			s.emit(map[string]interface{}{"type": "DEPEND_LOST", "colony": c.body,
				"supplier": c.depSupplier.body, "resource": "life-support",
				"at": rnd(t), "cause": "supplier-expired"})
			c.depSupplier = nil
			c.supplierLossPending = true
		}
		if c.depSupplier != nil && !deficit {
			c.depSupplier = nil
		} else if c.depSupplier != nil && deficit {
			b := s.bestSupplier(c, recs)
			if b == nil {
				s.emit(map[string]interface{}{"type": "DEPEND_LOST", "colony": c.body,
					"supplier": c.depSupplier.body, "resource": "life-support",
					"at": rnd(t), "cause": "no-source"})
				c.depSupplier = nil
			} else if b != c.depSupplier {
				c.depSupplier = b
				s.emit(map[string]interface{}{"type": "DEPEND", "colony": c.body,
					"supplier": b.body, "resource": "life-support",
					"colony_polity": c.polity, "supplier_polity": b.polity,
					"at": rnd(t)})
			}
		} else if c.depSupplier == nil && deficit {
			b := s.bestSupplier(c, recs)
			if b != nil {
				c.depSupplier = b
				s.emit(map[string]interface{}{"type": "DEPEND", "colony": c.body,
					"supplier": b.body, "resource": "life-support",
					"colony_polity": c.polity, "supplier_polity": b.polity,
					"at": rnd(t)})
			}
		}
	}
	for {
		progress := false
		for _, c := range recs {
			if c.expired {
				continue
			}
			cProd, cCons, _ := s.lsRates(c)
			netLS := cProd + c.lsCoverage - cCons
			if c.declineCause == "" {
				if c.lsStock == 0 && netLS < -1e-9 {
					cause := "starvation"
					if c.supplierLossPending && c.depSupplier == nil {
						cause = "supplier-loss"
					}
					c.declineCause = cause
					s.emit(map[string]interface{}{"type": "DECLINE",
						"colony": c.body, "at": rnd(t), "cause": cause})
					progress = true
				}
			}
			if c.declineCause != "" {
				if c.pop < pMin {
					recorded := c.declineCause
					c.expired = true
					if s.colonies[c.body] == c {
						delete(s.colonies, c.body)
					}
					s.emit(map[string]interface{}{"type": "EXPIRE",
						"colony": c.body, "at": rnd(t), "cause": recorded})
					for _, d := range recs {
						if d.expired || d.depSupplier != c {
							continue
						}
						s.emit(map[string]interface{}{"type": "DEPEND_LOST",
							"colony": d.body, "supplier": c.body,
							"resource": "life-support", "at": rnd(t),
							"cause": "supplier-expired"})
						d.depSupplier = nil
						d.supplierLossPending = true
						dProd, dCons, _ := s.lsRates(d)
						if dProd < dCons-1e-9 {
							if b := s.bestSupplier(d, recs); b != nil {
								d.depSupplier = b
								s.emit(map[string]interface{}{"type": "DEPEND",
									"colony": d.body, "supplier": b.body,
									"resource": "life-support", "colony_polity": d.polity,
									"supplier_polity": b.polity, "at": rnd(t)})
							}
						}
					}
					progress = true
				} else if !(c.lsStock == 0 && netLS < -1e-9) {
					c.declineCause = ""
					c.supplierLossPending = false
					s.emit(map[string]interface{}{"type": "RECOVER",
						"colony": c.body, "at": rnd(t)})
					progress = true
				}
			}
		}
		if !progress {
			break
		}
	}
}

// foundPolity is design section 7: a SECEDE founds a polity in the
// same step. The seceding colony becomes the new polity's seat and a
// breakaway origin; its tech state is the polity's founding set
// (carriage in R26's sense - the colony is the carrier); traits are
// derived by the section 7 table; initial R_pol follows section 7;
// the section 3.4 secession membership transfer moves the parent
// weight in full to the new polity.
func (s *sim) foundPolity(c *colony, parent string, pdef *polityDef, cause string, t float64) {
	c.seceded = true
	c.driftRefSelf = true
	s.emit(map[string]interface{}{"type": "SECEDE", "colony": c.body,
		"new_origin": c.body, "at": rnd(t), "cause": cause})
	if !c.isOrigin {
		c.isOrigin = true
		c.originSince = fptr(t)
	}
	c.originID = c.body
	// Identity (section 7): pol:<colony-id>; a re-settled generation
	// seceding again appends its generation, as R25 section 4's fork
	// naming does.
	s.foundedCount[c.body]++
	newID := "pol:" + c.body
	if s.foundedCount[c.body] > 1 {
		newID = fmt.Sprintf("%s#%d", newID, s.foundedCount[c.body])
	}
	// Trait derivation (section 7 table).
	np := &polityDef{id: newID, accMult: pdef.accMult,
		priority:        append([]string{}, pdef.priority...),
		diffusionPolicy: pdef.diffusionPolicy,
		launchInterval:  pdef.launchInterval,
		driftOffset:     c.drift, memberCap: 2, memberRegime: "dual",
		launchAuthority:  "distributed",
		secessionPosture: "tolerant",
		economicPosture:  pdef.economicPosture}
	mods := postureTable["tolerant"]
	np.schismMod, np.secedeMod, np.postFloor = mods.schism, mods.secede, mods.floor
	if np.diffusionPolicy == "closed" {
		np.diffusionPolicy = "guarded" // a polity born of departure
		// does not start by forbidding signals (section 7)
	}
	np.tierAccess = map[string]bool{}
	for tier, ok := range pdef.tierAccess {
		np.tierAccess[tier] = ok
	}
	// Establishment: established on the package of the colony's
	// dominant held belief variant if it holds one, else plural.
	// This engine carries no belief holdings (R25 section 4 is
	// NOT_RUN here), so the plural branch is the live one.
	np.establishment = "plural"
	for n := range c.tech {
		np.unlocked = append(np.unlocked, n)
	}
	sort.Strings(np.unlocked)
	s.polByID[newID] = np
	s.seatByPolity[newID] = c
	c.seatPolity = newID
	c.emergentParent = parent
	s.emergentSeats = append(s.emergentSeats, c)
	s.emit(map[string]interface{}{"type": "POLITY_FOUNDED",
		"polity": newID, "parent_polity": parent, "colony": c.body,
		"at": rnd(t), "cause": "secession"})
	// Initial polity relations (section 7): the parent pair reads
	// the colony's relations to its origin at secession, floored by
	// the parent posture's post-secession floor; every other pair
	// reads the membership-weighted mean of the colony's relations
	// to that polity's member colonies, or 0.0 (ASSUMED).
	ids := make([]string, 0, len(s.polByID))
	for id := range s.polByID {
		if id != newID {
			ids = append(ids, id)
		}
	}
	sort.Strings(ids)
	for _, q := range ids {
		var v float64
		if q == parent {
			v = 0.0
			if seat := s.seatByPolity[parent]; seat != nil && seat != c {
				if pr, ok := s.relations[relPairKey(c, seat)]; ok {
					v = pr.value
				}
			}
			if v < pdef.postFloor {
				v = pdef.postFloor
			}
		} else {
			num, den := 0.0, 0.0
			for _, r := range s.holderRecords() {
				if r == c || r.expired {
					continue
				}
				w := r.memberships[q]
				if w <= 0 {
					continue
				}
				pr, ok := s.relations[relPairKey(c, r)]
				if !ok {
					continue
				}
				num += w * pr.value
				den += w
			}
			if den > 0 {
				v = num / den
			}
		}
		key := [2]string{newID, q}
		if key[0] > key[1] {
			key[0], key[1] = key[1], key[0]
		}
		s.rpol[key] = v
	}
	// Secession membership transfer (section 3.4): the parent
	// weight moves in full to the new polity; other memberships
	// are retained - overlap survives secession.
	if w, ok := c.memberships[parent]; ok && w > 0 {
		delete(c.memberships, parent)
		c.memberships[newID] = w
		s.emit(map[string]interface{}{"type": "MEMBERSHIP_LOST",
			"colony": c.body, "polity": parent, "at": rnd(t),
			"cause": "secession"})
		s.emit(map[string]interface{}{"type": "MEMBERSHIP_GAINED",
			"colony": c.body, "polity": newID, "weight": rnd(w),
			"at": rnd(t), "cause": "secession"})
		c.polity = primaryOf(c.memberships)
	}
}

func compute(in Input, fx *Fixture) (map[string]interface{}, error) {
	s := &sim{fx: fx, in: in, colonies: map[string]*colony{}, reserved: map[string]bool{},
		everSettled: map[string]bool{}, routes: map[[2]string]bool{}, tiers: map[string]bool{}}
	// defaults
	s.start = fx.Model.Time.Start
	if in.StartYear != nil {
		s.start = *in.StartYear
	}
	if in.EndYear == nil {
		return nil, fmt.Errorf("end_year required")
	}
	s.end = *in.EndYear
	s.payload = in.Payload
	if s.payload == "" {
		s.payload = "generation"
	}
	pay, ok := fx.Payloads[s.payload]
	if !ok {
		return nil, fmt.Errorf("unknown payload_profile: %s", s.payload)
	}
	s.pay = pay
	baseLag := fx.Model.Time.Lag
	if in.Lag != nil {
		baseLag = *in.Lag
	}
	s.lag = payloadLag(pay.Rule, baseLag)
	s.lam = pay.Lambda
	if in.Lambda != nil {
		s.lam = *in.Lambda
	}
	s.seed = fx.Model.Time.Seed
	if in.Seed != nil {
		s.seed = *in.Seed
	}
	s.interval = fx.Model.Time.Interval
	if in.Interval != nil {
		s.interval = *in.Interval
	}
	if in.Propulsion == "" {
		in.Propulsion = "best"
		s.in.Propulsion = "best"
	}
	if _, ok := fx.Model.Propulsion[in.Propulsion]; !ok && in.Propulsion != "best" {
		return nil, fmt.Errorf("unknown propulsion: %s", in.Propulsion)
	}
	if in.WindowMode == "" {
		in.WindowMode = "strict"
		s.in.WindowMode = "strict"
	}
	if in.WindowMode != "strict" && in.WindowMode != "relaxed" {
		return nil, fmt.Errorf("unknown window_mode: %s", in.WindowMode)
	}
	s.techMode = in.TechMode
	if s.techMode == "" {
		s.techMode = "emergent"
	}
	switch s.techMode {
	case "off", "emergent", "scheduled", "both":
	default:
		return nil, fmt.Errorf("unknown tech_mode: %s", s.techMode)
	}
	tiers := in.Tiers
	if tiers == nil {
		tiers = []string{"T1", "T2", "T3"}
	}
	for _, t := range tiers {
		if t != "T1" && t != "T2" && t != "T3" {
			return nil, fmt.Errorf("unknown tier: %s", t)
		}
		s.tiers[t] = true
	}
	s.researchRate = fx.Model.Accrual.Base
	if in.ResearchRate != nil {
		s.researchRate = *in.ResearchRate
	}
	s.diffusion = true
	if in.Diffusion != nil {
		s.diffusion = *in.Diffusion
	}
	s.breakaway = true
	if in.Breakaway != nil {
		s.breakaway = *in.Breakaway
	}
	if in.Jitter != nil {
		s.jitter = *in.Jitter
	}
	for _, se := range in.Scheduled {
		n, ok := fx.Nodes[se.Node]
		if !ok {
			return nil, fmt.Errorf("unknown scheduled node: %s", se.Node)
		}
		if !s.tiers[n.Tier] {
			return nil, fmt.Errorf("scheduled node in disabled tier: %s", se.Node)
		}
		if se.Scope != "origin" && se.Scope != "all-mature" && !strings.HasPrefix(se.Scope, "colony:") {
			return nil, fmt.Errorf("unknown scheduled scope: %s", se.Scope)
		}
		if strings.HasPrefix(se.Scope, "colony:") {
			if _, ok := fx.Bodies[se.Scope[7:]]; !ok {
				return nil, fmt.Errorf("scheduled scope names nonexistent colony: %s", se.Scope)
			}
		}
	}
	if math.IsNaN(s.end) || math.IsInf(s.end, 0) || s.end < s.start {
		return nil, fmt.Errorf("invalid horizon")
	}
	// --- R27 slices 1-2: founding polities (design: r27 README
	// sections 2, 3, 6; polities.json). OFF unless polity_mode == "on".
	// Slice 1: founding polities seated on the fixture origin, per-
	// polity tech state, carriage inheritance, inter-polity diffusion
	// gate (closed suppresses sends; guarded refuses at receipt,
	// REFUSE case 5). Slice 2: weighted multi-polity memberships (3.1)
	// via foundings[] declarations, union-by-carriage composition
	// (3.2), membership-weighted accrual and drift blends (3.2),
	// colony relations with the shared-membership kinship /
	// polity-affinity terms (3.3), R_pol relaxation (3.3), and
	// contact-neighbourhood turnover (3.4). Slice 3: threshold
	// evaluation (SCHISM / SECEDE, R25 3.3 with the section 4
	// posture modifiers) and emergent polities (section 7:
	// POLITY_FOUNDED, the trait-derivation table, initial R_pol,
	// the secession membership transfer). Resources and belief
	// remain NOT_RUN in this engine.
	s.polByID = map[string]*polityDef{}
	s.seatByPolity = map[string]*colony{}
	s.rpol = map[[2]string]float64{}
	s.refused = map[string]bool{}
	s.decls = map[string]*declT{}
	s.declUsed = map[string]bool{}
	s.relations = map[[2]int]*relPair{}
	s.lastPolityT = s.start
	// R27 slice 3: effective drift rate and emergent-polity state.
	s.driftRateEff = driftRate
	if in.DriftRateMult != nil {
		if !(*in.DriftRateMult > 0) {
			return nil, fmt.Errorf("drift_rate_multiplier must be > 0")
		}
		s.driftRateEff = driftRate * *in.DriftRateMult
	}
	s.foundedCount = map[string]int{}
	switch in.EconomicMode {
	case "", "off":
		s.economicOn = false
	case "on":
		if in.PolityMode != "on" {
			return nil, fmt.Errorf("economic_mode on requires polity_mode on")
		}
		s.economicOn = true
	default:
		return nil, fmt.Errorf("unknown economic_mode: %s", in.EconomicMode)
	}
	for b, lf := range in.LocalFractions {
		if !(lf >= 0 && lf <= 1) {
			return nil, fmt.Errorf("body_local_fractions[%s] out of [0,1]: %v", b, lf)
		}
	}
	if in.PolityMode != "" && in.PolityMode != "off" && in.PolityMode != "on" {
		return nil, fmt.Errorf("unknown polity_mode: %s", in.PolityMode)
	}
	if in.PolityMode != "on" && len(in.Foundings) > 0 {
		return nil, fmt.Errorf("foundings requires polity_mode on")
	}
	if in.PolityMode == "on" {
		s.polityOn = true
		if len(in.FoundedBy) > 0 {
			return nil, fmt.Errorf("founded_by has no founding-declaration surface in the Sol engine; use foundings[] declarations (R27 slice 2)")
		}
		if len(in.Polities) == 0 {
			return nil, fmt.Errorf("polity_mode on requires polities")
		}
		var defs []PolityDef
		pairs := in.PolityRelations
		trimmed := strings.TrimSpace(string(in.Polities))
		if strings.HasPrefix(trimmed, "\"") {
			var fid string
			if err := json.Unmarshal(in.Polities, &fid); err != nil {
				return nil, err
			}
			if len(in.PolitiesData) == 0 {
				return nil, fmt.Errorf("polities fixture reference requires the polities file: %s", fid)
			}
			var pf PolitiesFile
			if err := json.Unmarshal(in.PolitiesData, &pf); err != nil {
				return nil, err
			}
			if pf.FoundingFixture.ID != fid {
				return nil, fmt.Errorf("unknown polities fixture: %s", fid)
			}
			defs = pf.FoundingFixture.Polities
			pairs = append(append([]PolPair{}, pf.FoundingFixture.Initial.Pairs...), pairs...)
		} else {
			if err := json.Unmarshal(in.Polities, &defs); err != nil {
				return nil, err
			}
		}
		var pols []*polityDef
		for _, d := range defs {
			if _, dup := s.polByID[d.ID]; dup {
				return nil, fmt.Errorf("duplicate polity id: %s", d.ID)
			}
			seat := d.Seat
			if seat == "" {
				seat = fx.Origin
			}
			if seat != fx.Origin {
				return nil, fmt.Errorf("polity seat must be the fixture origin in R27 slice 1: %s", d.ID)
			}
			pol := &polityDef{id: d.ID, unlocked: d.Tech.Unlocked,
				tierAccess: map[string]bool{}, priority: d.Tech.Priority,
				diffusionPolicy: d.Traits.DiffusionPolicy, driftOffset: d.DriftOffset}
			regime := d.Traits.MembershipRegime
			if regime == "" {
				regime = "open"
			}
			cap, ok := membershipCaps[regime]
			if !ok {
				return nil, fmt.Errorf("polity %s bad membership_regime: %s", d.ID, regime)
			}
			pol.memberCap = cap
			pol.memberRegime = regime
			// R27 slice 3: the section 4 / section 8 trait values.
			// secession_posture carries the threshold modifiers and
			// the post-secession floor the threshold evaluation
			// reads; the rest are derivation/readout state.
			posture := d.Traits.SecessionPosture
			if posture == "" {
				posture = "neutral"
			}
			mods, ok := postureTable[posture]
			if !ok {
				return nil, fmt.Errorf("polity %s bad secession_posture: %s", d.ID, posture)
			}
			pol.secessionPosture = posture
			pol.schismMod = mods.schism
			pol.secedeMod = mods.secede
			pol.postFloor = mods.floor
			pol.launchAuthority = d.Traits.LaunchAuthority
			est := d.Traits.Establishment
			if est == "" {
				est = "none"
			}
			switch est {
			case "established", "plural", "secular", "none":
			default:
				return nil, fmt.Errorf("polity %s bad establishment: %s", d.ID, est)
			}
			pol.establishment = est
			econ := d.Traits.EconomicPosture
			if econ == "" {
				econ = "neutral"
			}
			if _, ok := econPostures[econ]; !ok {
				return nil, fmt.Errorf("polity %s bad economic_posture: %s", d.ID, econ)
			}
			pol.economicPosture = econ
			if d.Belief != nil && d.Belief.OfficialPackage != nil {
				pol.officialPackage = *d.Belief.OfficialPackage
			}
			for _, n := range d.Tech.Unlocked {
				if fx.Nodes[n] == nil {
					return nil, fmt.Errorf("polity %s unlocks unknown node: %s", d.ID, n)
				}
			}
			for _, t := range d.Tech.TierAccess {
				if t != "T1" && t != "T2" && t != "T3" {
					return nil, fmt.Errorf("polity %s bad tier_access: %s", d.ID, t)
				}
				pol.tierAccess[t] = true
			}
			if d.Tech.Mult == nil || !(*d.Tech.Mult > 0) {
				return nil, fmt.Errorf("polity %s accrual_rate_multiplier must be > 0", d.ID)
			}
			pol.accMult = *d.Tech.Mult
			for _, n := range d.Tech.Priority {
				if fx.Nodes[n] == nil {
					return nil, fmt.Errorf("polity %s priority names unknown node: %s", d.ID, n)
				}
			}
			if pol.diffusionPolicy == "" {
				pol.diffusionPolicy = "open"
			}
			if pol.diffusionPolicy != "open" && pol.diffusionPolicy != "guarded" &&
				pol.diffusionPolicy != "closed" {
				return nil, fmt.Errorf("polity %s bad diffusion_policy: %s", d.ID, pol.diffusionPolicy)
			}
			if d.LaunchPolicy != nil && d.LaunchPolicy.Interval != nil {
				if !(*d.LaunchPolicy.Interval > 0) {
					return nil, fmt.Errorf("polity %s launch_interval_years must be > 0", d.ID)
				}
				pol.launchInterval = d.LaunchPolicy.Interval
			}
			pols = append(pols, pol)
			s.polByID[d.ID] = pol
		}
		if len(pols) == 0 {
			return nil, fmt.Errorf("polity_mode on requires at least one polity")
		}
		s.multi = len(pols) >= 2
		for _, pr := range pairs {
			if pr.A == pr.B || s.polByID[pr.A] == nil || s.polByID[pr.B] == nil {
				return nil, fmt.Errorf("polity_relations pair names undeclared polity: %s/%s", pr.A, pr.B)
			}
			if pr.R < -1.0 || pr.R > 1.0 {
				return nil, fmt.Errorf("polity relation out of range: %v", pr.R)
			}
			key := [2]string{pr.A, pr.B}
			if key[0] > key[1] {
				key[0], key[1] = key[1], key[0]
			}
			s.rpol[key] = pr.R
		}
		// R_pol is state over every distinct declared pair (section
		// 3.3): unlisted pairs initialise at 0.0 and can still relax.
		{
			ids := make([]string, 0, len(s.polByID))
			for id := range s.polByID {
				ids = append(ids, id)
			}
			sort.Strings(ids)
			for i, p := range ids {
				for _, q := range ids[i+1:] {
					if _, ok := s.rpol[[2]string{p, q}]; !ok {
						s.rpol[[2]string{p, q}] = 0.0
					}
				}
			}
		}
		// --- R27 slice 2: founding declarations (section 3.1). A
		// declaration binds at the destination's first successful
		// settle; its carried set is the union over contributor seats
		// at departure (section 3.2). The binding membership cap is
		// the minimum over the founders' membership_regime caps
		// (section 4); exceeding it fails validation, closed.
		for _, fd := range in.Foundings {
			if _, ok := fx.Bodies[fd.To]; !ok || fd.To == fx.Origin {
				return nil, fmt.Errorf("founding declaration names unknown or origin body: %s", fd.To)
			}
			if _, dup := s.decls[fd.To]; dup {
				return nil, fmt.Errorf("duplicate founding declaration: %s", fd.To)
			}
			if len(fd.FoundedBy) == 0 {
				return nil, fmt.Errorf("founding declaration with no founders: %s", fd.To)
			}
			total := 0.0
			minCap := 1 << 30
			seen := map[string]bool{}
			for _, sh := range fd.FoundedBy {
				pol := s.polByID[sh.Polity]
				if pol == nil {
					return nil, fmt.Errorf("founding declaration names undeclared polity: %s", sh.Polity)
				}
				if seen[sh.Polity] {
					return nil, fmt.Errorf("founding declaration lists a polity twice: %s", sh.Polity)
				}
				seen[sh.Polity] = true
				if !(sh.Weight > 0) {
					return nil, fmt.Errorf("founding share must be > 0: %s", sh.Polity)
				}
				if pol.memberCap < minCap {
					minCap = pol.memberCap
				}
				total += sh.Weight
			}
			if len(fd.FoundedBy) > minCap {
				return nil, fmt.Errorf("joint founding exceeds the binding membership cap: %s", fd.To)
			}
			raw := map[string]float64{}
			for _, sh := range fd.FoundedBy {
				raw[sh.Polity] = sh.Weight / total
			}
			weights := map[string]float64{}
			for p, w := range finaliseWeights(raw) {
				if w > 0 {
					weights[p] = w
				}
			}
			if len(weights) == 0 {
				return nil, fmt.Errorf("founding shares normalise to nothing: %s", fd.To)
			}
			d := &declT{weights: weights}
			for _, sh := range fd.FoundedBy {
				if w, ok := weights[sh.Polity]; ok {
					d.shares = append(d.shares, FoundingShare{Polity: sh.Polity, Weight: w})
				}
			}
			s.decls[fd.To] = d
		}
		// Seats: one per founding polity on the origin body, replacing the
		// legacy single Earth colony as launcher/researcher. With the
		// neutral single-polity template the seat is mechanically
		// identical to that colony: the section 11 reduction.
		for _, pol := range pols {
			tech := map[string]bool{}
			for _, n := range pol.unlocked {
				tech[n] = true
			}
			originID := pol.id
			if !s.multi {
				originID = fx.Origin
			}
			sc := s.newSeat(originID, s.start, tech, pol)
			sc.isOrigin = true
			sc.originSince = fptr(s.start)
			sc.mature = fptr(s.start)
			sc.matureEmitted = true
			sc.tLast = s.start
			// Slice 2: a seat's membership is constitutive - it holds
			// its own polity at weight 1 for the whole run (turnover
			// exempts seats) - and its drift is the polity's
			// drift_offset on the root scale (Earth-internal
			// isolation is 0, so it does not accrue).
			sc.memberships = map[string]float64{pol.id: 1.0}
			sc.drift = pol.driftOffset
			sc.civLast = s.start
			s.seats = append(s.seats, sc)
			s.seatByPolity[pol.id] = sc
		}
		s.seatsByPolity = append([]*colony{}, s.seats...)
		sort.Slice(s.seatsByPolity, func(i, j int) bool {
			return s.seatsByPolity[i].polity < s.seatsByPolity[j].polity
		})
		for _, sc := range s.seats {
			s.retarget(sc)
		}
	}
	s.schedPending = append(s.schedPending, in.Scheduled...)
	if !s.polityOn {
		// origin colony
		tech0 := map[string]bool{}
		for _, n := range fx.Model.PreUnlocked {
			tech0[n] = true
		}
		oc := s.newColony(fx.Origin, "", fx.Origin, s.start, tech0)
		oc.isOrigin = true
		oc.originSince = fptr(s.start)
		oc.mature = fptr(s.start)
		oc.matureEmitted = true
		oc.tLast = s.start
		s.retarget(oc)
	}
	s.now = s.start

	for guard := 0; guard < 1000000; guard++ {
		var cand []float64
		for _, sh := range s.ships {
			cand = append(cand, sh.arrive)
		}
		for _, tr := range s.transfers {
			cand = append(cand, tr.arrive)
		}
		if in.Ts != nil {
			for _, c := range s.colonyList {
				if !c.expired {
					if t := c.arrived + *in.Ts; t <= s.end {
						cand = append(cand, t)
					}
				}
			}
		}
		for _, c := range s.colonyList {
			if c.expired {
				continue
			}
			if c.mature == nil {
				gateOK := true
				for _, g := range fx.matGate(c.body) {
					if !c.tech[g] {
						gateOK = false
					}
				}
				if gateOK {
					cand = append(cand, c.arrived+s.lag)
				}
			} else if !c.matureEmitted {
				cand = append(cand, *c.mature)
			}
		}
		if s.techMode == "emergent" || s.techMode == "both" {
			for _, c := range s.colonyList {
				r := s.accrualRate(c)
				if r > 0 && c.hasTarget {
					need := s.effCost(c, c.target) - c.accrued
					base := math.Max(c.tLast, *c.mature)
					if need > 0 {
						cand = append(cand, math.Max(s.now, base+need/r))
					} else {
						cand = append(cand, s.now)
					}
				}
			}
		}
		for _, se := range s.schedPending {
			if strings.HasPrefix(se.Scope, "colony:") {
				tc := s.colonies[se.Scope[7:]]
				if tc == nil && s.polityOn && se.Scope[7:] == fx.Origin && len(s.seats) > 0 {
					tc = s.seats[0] // seats are mature from the start
				}
				if tc == nil || tc.mature == nil {
					continue
				}
			}
			cand = append(cand, math.Max(se.Year, s.now))
		}
		bl := s.nextLaunch()
		if bl != nil {
			cand = append(cand, bl.dep)
		}
		if s.economicOn {
			for _, c := range s.holderRecords() {
				if c.expired {
					continue
				}
				if c.declineCause != "" && c.pop >= pMin {
					cand = append(cand, c.civLast+math.Log(c.pop/pMin)/declineDelta+1e-6)
				} else if c.lsStock > 0 && c.depSupplier == nil {
					p, cons, _ := s.lsRates(c)
					if p < cons-1e-9 {
						cand = append(cand, c.civLast+c.lsStock/(cons-p)+1e-6)
					}
				}
			}
		}
		var filt []float64
		for _, t := range cand {
			if t >= s.now-1e-12 {
				filt = append(filt, t)
			}
		}
		if len(filt) == 0 {
			break
		}
		t := filt[0]
		for _, x := range filt[1:] {
			if x < t {
				t = x
			}
		}
		if t > s.end {
			allOver := true
			for _, x := range filt {
				if x <= s.end {
					allOver = false
				}
			}
			if allOver {
				break
			}
			t = filt[0]
			for _, x := range filt[1:] {
				if x < t {
					t = x
				}
			}
		}
		if t < s.now {
			t = s.now
		}
		s.now = t
		// step (1) ship arrivals
		var dueShips []shipT
		var keepShips []shipT
		for _, sh := range s.ships {
			if math.Abs(sh.arrive-t) < 1e-9 {
				dueShips = append(dueShips, sh)
			} else {
				keepShips = append(keepShips, sh)
			}
		}
		s.ships = keepShips
		sort.Slice(dueShips, func(i, j int) bool {
			if dueShips[i].from != dueShips[j].from {
				return dueShips[i].from < dueShips[j].from
			}
			return dueShips[i].to < dueShips[j].to
		})
		for _, sh := range dueShips {
			delete(s.reserved, sh.to)
			if !sh.settle {
				continue
			}
			techCopy := map[string]bool{}
			for k := range sh.tech {
				techCopy[k] = true
			}
			nc := s.newColony(sh.to, sh.from, sh.origin, sh.arrive, techCopy)
			nc.polity = sh.polity
			if pol := s.polByID[sh.polity]; pol != nil {
				nc.tierAccess = pol.tierAccess
				nc.accMult = pol.accMult
			}
			if sh.priority != nil {
				nc.priority = sh.priority
			}
			if s.polityOn {
				// Slice 2 founding state, snapshotted at departure on
				// the ship: memberships (declared shares, or the
				// launcher's mix inherited whole), initial drift
				// (section 3.2 blend plus the R25 3.1 transit
				// increment), founding-leg isolation factor. Contact
				// with the launcher is route contact (R25 3.2).
				for p, w := range sh.memberships {
					nc.memberships[p] = w
				}
				nc.polity = primaryOf(nc.memberships)
				nc.drift = clampF(rnd(sh.d0Base+
					s.driftRateEff*sh.iRoute*sh.travelYears), 0, 1)
				nc.iso = sh.iRoute
				nc.civLast = sh.arrive
				s.registerContact(sh.launcher, nc, t)
			}
			s.everSettled[sh.to] = true
			e := [2]string{sh.from, sh.to}
			if e[0] > e[1] {
				e[0], e[1] = e[1], e[0]
			}
			s.routes[e] = true
			ev := map[string]interface{}{"type": "SETTLE", "from": sh.from, "to": sh.to,
				"origin": sh.origin, "depart": rnd(sh.depart), "arrive": rnd(sh.arrive)}
			if s.multi {
				ev["polity"] = sh.polity
			}
			gateOK := true
			for _, g := range fx.matGate(sh.to) {
				if !nc.tech[g] {
					gateOK = false
				}
			}
			if gateOK {
				ev["mature"] = rnd(sh.arrive + s.lag)
			}
			s.emit(ev)
			if s.polityOn && sh.declared {
				// Section 3.4: a joint founding emits
				// MEMBERSHIP_GAINED for each member beyond the
				// first-listed.
				s.declUsed[sh.to] = true
				for _, sw := range sh.declShares[1:] {
					s.emit(map[string]interface{}{"type": "MEMBERSHIP_GAINED",
						"colony": sh.to, "polity": sw.Polity,
						"weight": rnd(sw.Weight), "at": rnd(sh.arrive),
						"cause": "founding"})
				}
			}
			if s.techMode != "off" {
				var nodes []string
				for n := range nc.tech {
					nodes = append(nodes, n)
				}
				sort.Strings(nodes)
				for _, n := range nodes {
					uev := map[string]interface{}{"type": "TECH_UNLOCK", "colony": sh.to,
						"node": n, "cause": "inheritance", "at": rnd(sh.arrive)}
					if s.multi {
						uev["polity"] = sh.polity
					}
					s.emit(uev)
				}
			}
			s.retarget(nc)
			s.checkMaturation(nc, t)
		}
		// step (1) tech receives
		var dueTr []transferT
		var keepTr []transferT
		for _, tr := range s.transfers {
			if math.Abs(tr.arrive-t) < 1e-9 {
				dueTr = append(dueTr, tr)
			} else {
				keepTr = append(keepTr, tr)
			}
		}
		s.transfers = keepTr
		sort.Slice(dueTr, func(i, j int) bool {
			if dueTr[i].from != dueTr[j].from {
				return dueTr[i].from < dueTr[j].from
			}
			if dueTr[i].to != dueTr[j].to {
				return dueTr[i].to < dueTr[j].to
			}
			if dueTr[i].node != dueTr[j].node {
				return dueTr[i].node < dueTr[j].node
			}
			if dueTr[i].fromPolity != dueTr[j].fromPolity {
				return dueTr[i].fromPolity < dueTr[j].fromPolity
			}
			return dueTr[i].toPolity < dueTr[j].toPolity
		})
		for _, tr := range dueTr {
			var rc *colony
			if tr.toSeat != "" {
				rc = s.seatByPolity[tr.toSeat]
			} else {
				rc = s.colonies[tr.to]
			}
			if rc == nil || rc.expired || rc.tech[tr.node] {
				continue
			}
			// R27 REFUSE case 5 (export control), evaluated at receipt as
			// R25 section 3.4 case 2 evaluates its refusal: a guarded
			// sender polity's inter-polity transfer is refused when
			// R_pol(sender, receiver) <= the threshold; the node is
			// dropped, not held latent. Once per (node, sender holder,
			// receiver holder), as R25 keys its refusal set.
			fp, tp := tr.fromPolity, tr.toPolity
			if fp != "" && tp != "" && fp != tp &&
				s.polByID[fp].diffusionPolicy == "guarded" {
				key := [2]string{fp, tp}
				if key[0] > key[1] {
					key[0], key[1] = key[1], key[0]
				}
				if s.rpol[key] <= exportControlThreshold {
					rkey := tr.node + "|" + tr.from + "|" + fp + "|" + tr.to + "|" + tp
					if !s.refused[rkey] {
						s.refused[rkey] = true
						ev := map[string]interface{}{"type": "REFUSE", "colony": tr.to,
							"refused": "transfer", "from": tr.from,
							"at": rnd(t), "reason": "export-control"}
						if s.multi {
							ev["from_polity"] = fp
							ev["to_polity"] = tp
						}
						s.emit(ev)
					}
					continue
				}
			}
			rev := map[string]interface{}{"type": "TECH_RECEIVE", "from": tr.from, "to": tr.to,
				"node": tr.node, "at": rnd(t)}
			if s.multi {
				rev["from_polity"] = fp
				rev["to_polity"] = tp
			}
			s.emit(rev)
			rc.latent[tr.node] = true
			if s.polityOn {
				// The activating sender, for the contact pull at gain.
				rc.latentSender[tr.node] = tr.sender
			}
		}
		// step (1) latent activations (fixpoint within step 1)
		for changed := true; changed; {
			changed = false
			for _, c := range s.holderRecords() {
				if c == nil || c.expired {
					continue
				}
				var lat []string
				for n := range c.latent {
					lat = append(lat, n)
				}
				sort.Strings(lat)
				for _, node := range lat {
					if !c.latent[node] {
						continue
					}
					prOK := true
					for _, p := range fx.Nodes[node].Prereqs {
						if !c.tech[p] {
							prOK = false
						}
					}
					if !prOK {
						continue
					}
					// R27 section 6: a node in a tier outside the holder
					// polity's tier_access stays latent (cause tier).
					if !s.tierOK(c, fx.Nodes[node].Tier) {
						continue
					}
					inGate := false
					for _, g := range fx.matGate(c.body) {
						if g == node {
							inGate = true
						}
					}
					if c.mature != nil || inGate {
						sender := c.latentSender[node]
						delete(c.latentSender, node)
						s.gain(c, node, "transfer", t, sender)
						changed = true
					}
				}
			}
		}
		// step (1) maturations due
		for _, c := range s.holderRecords() {
			body := c.body
			if c == nil || c.expired {
				continue
			}
			if c.mature == nil {
				gateOK := true
				for _, g := range fx.matGate(body) {
					if !c.tech[g] {
						gateOK = false
					}
				}
				if gateOK && math.Abs(c.arrived+s.lag-t) < 1e-9 {
					s.checkMaturation(c, t)
				}
			} else if !c.matureEmitted && math.Abs(*c.mature-t) < 1e-9 {
				s.emit(map[string]interface{}{"type": "MATURE", "colony": body, "at": rnd(*c.mature)})
				c.matureEmitted = true
				c.tLast = *c.mature
				s.retarget(c)
				s.checkBreakaway(c, t)
			}
		}
		// step (2) expiries
		if in.Ts != nil {
			for _, c := range s.holderRecords() {
				body := c.body
				if c != nil && !c.expired && math.Abs(c.arrived+*in.Ts-t) < 1e-9 {
					c.expired = true
					delete(s.colonies, body)
					s.emit(map[string]interface{}{"type": "EXPIRE", "colony": body, "at": rnd(t)})
				}
			}
		}
		// step (3a) polity sub-step (slice 2; design section 10)
		if s.polityOn {
			s.polityStep(t)
		}
		// step (3) accrual + emergent unlocks
		s.advanceAccrual(t)
		if s.techMode == "emergent" || s.techMode == "both" {
			for _, c := range s.holderRecords() {
				if c == nil || c.expired || !c.hasTarget {
					continue
				}
				// Knife-edge pin (mirrors oracle.py): accrued within
				// 1e-9 points of the cost counts as reached; without it a
				// candidate time base + need/rate can collapse onto the
				// current time at float resolution and Zeno-crawl.
				if c.accrued >= s.effCost(c, c.target)-1e-9 {
					node := c.target
					c.accrued = 0
					s.gain(c, node, "emergent", t, nil)
				}
			}
		}
		// step (4) scheduled unlocks
		if s.techMode == "scheduled" || s.techMode == "both" {
			var due []SchedEntry
			for _, se := range s.schedPending {
				if se.Year <= t+1e-9 {
					due = append(due, se)
				}
			}
			sort.Slice(due, func(i, j int) bool {
				if due[i].Year != due[j].Year {
					return due[i].Year < due[j].Year
				}
				if due[i].Node != due[j].Node {
					return due[i].Node < due[j].Node
				}
				return due[i].Scope < due[j].Scope
			})
			remove := map[int]bool{}
			indexOf := func(se SchedEntry) int {
				for i, x := range s.schedPending {
					if x == se && !remove[i] {
						return i
					}
				}
				return -1
			}
			for _, se := range due {
				node, scope := se.Node, se.Scope
				var targets []*colony
				deferred := false
				switch {
				case scope == "origin":
					if s.polityOn {
						// The origin's holders are its seats (R27 slice 1
						// pin: an origin-scoped act applies to every seat).
						for _, sc := range s.seats {
							if !sc.expired {
								targets = append(targets, sc)
							}
						}
					} else if oc := s.colonies[fx.Origin]; oc != nil && !oc.expired {
						targets = []*colony{oc}
					}
				case scope == "all-mature":
					for _, c := range s.holderRecords() {
						if c != nil && c.mature != nil && !c.expired {
							targets = append(targets, c)
						}
					}
				case s.polityOn && scope[7:] == fx.Origin:
					for _, sc := range s.seats {
						if !sc.expired && sc.mature != nil {
							targets = append(targets, sc)
						}
					}
				default:
					tc := s.colonies[scope[7:]]
					if tc != nil && !tc.expired {
						if tc.mature == nil {
							deferred = true
						} else {
							targets = []*colony{tc}
						}
					}
				}
				if deferred {
					continue
				}
				applied := false
				for _, c := range targets {
					if !c.tech[node] {
						s.gain(c, node, "scheduled", t, nil)
						applied = true
					}
				}
				allHave := len(targets) > 0
				for _, c := range targets {
					if !c.tech[node] {
						allHave = false
					}
				}
				if len(targets) > 0 && (applied || allHave) {
					if i := indexOf(se); i >= 0 {
						remove[i] = true
					}
				} else if len(targets) == 0 && scope != "all-mature" {
					s.warnings = append(s.warnings, fmt.Sprintf("SCHEDULED_VOID: %s -> %s (no live target)", node, scope))
					if i := indexOf(se); i >= 0 {
						remove[i] = true
					}
				} else if scope == "all-mature" {
					if i := indexOf(se); i >= 0 {
						remove[i] = true
					}
				}
			}
			var keep []SchedEntry
			for i, se := range s.schedPending {
				if !remove[i] {
					keep = append(keep, se)
				}
			}
			s.schedPending = keep
		}
		// step (5) launches at t
		for {
			bl := s.nextLaunch()
			if bl == nil || bl.dep > t+1e-9 {
				break
			}
			c := bl.col
			c.next = bl.dep + c.interval
			outcomeSettle := true
			if s.lam > 0 {
				p := math.Exp(-s.lam * bl.tt)
				if !(failureU(s.seed, c.body, bl.to, bl.dep) < p) {
					outcomeSettle = false
				}
			}
			if !outcomeSettle {
				s.emit(map[string]interface{}{"type": "SHIP_LOST", "from": c.body, "to": bl.to,
					"origin": c.body, "depart": rnd(bl.dep), "arrive": rnd(bl.arr)})
			}
			techCopy := map[string]bool{}
			for k := range c.tech {
				techCopy[k] = true
			}
			// Carriage (R27 section 3.2): the ship carries the launching
			// record's tech state at departure; the founding polity is
			// the launcher's.
			sh := shipT{arrive: bl.arr, depart: bl.dep, from: c.body,
				to: bl.to, origin: c.body, tech: techCopy, settle: outcomeSettle,
				polity: c.polity, priority: c.priority}
			if s.polityOn {
				// Slice 2 departure snapshots: memberships, drift base
				// and the founding leg's isolation factor, stamped at
				// departure and fixed at arrival (section 3.2). A
				// declared founding carries the union over contributor
				// seats and blends their seats' drift by the declared
				// shares; the union does not alter launch feasibility,
				// which remains the launching record's own gates.
				c.lastLaunchTo, c.lastLaunchDep, c.hasLastLaunch = bl.to, bl.dep, true
				lagY := math.Abs(s.fx.lagMin(c.body)-s.fx.lagMin(bl.to)) / (60 * 24 * s.fx.DPY)
				sh.launcher = c
				sh.travelYears = bl.tt
				sh.iRoute = math.Min(1, (lagY+bl.tt)/isoRefYears)
				if d, ok := s.decls[bl.to]; ok && !s.declUsed[bl.to] {
					union := map[string]bool{}
					for k := range c.tech {
						union[k] = true
					}
					d0 := 0.0
					for _, p := range sortedFloatKeys(d.weights) {
						seat := s.seatByPolity[p]
						for n := range seat.tech {
							union[n] = true
						}
						d0 += d.weights[p] * seat.drift
					}
					prim := primaryOf(d.weights)
					sh.tech = union
					sh.memberships = map[string]float64{}
					for p, w := range d.weights {
						sh.memberships[p] = w
					}
					sh.d0Base = d0
					sh.declared = true
					sh.declShares = d.shares
					sh.polity = prim
					sh.priority = s.seatByPolity[prim].priority
				} else {
					sh.memberships = map[string]float64{}
					for p, w := range c.memberships {
						sh.memberships[p] = w
					}
					sh.d0Base = c.drift
					sh.declared = false
				}
			}
			s.ships = append(s.ships, sh)
			s.reserved[bl.to] = true
		}
		if guard == 999999 {
			return nil, fmt.Errorf("iteration cap exceeded")
		}
	}
	for _, se := range s.schedPending {
		s.warnings = append(s.warnings, fmt.Sprintf("SCHEDULED_VOID: %s -> %s (never applied before horizon)", se.Node, se.Scope))
	}
	// output
	cols := append([]*colony{}, s.colonyList...)
	sort.Slice(cols, func(i, j int) bool {
		if cols[i].body != cols[j].body {
			return cols[i].body < cols[j].body
		}
		if cols[i].arrived != cols[j].arrived {
			return cols[i].arrived < cols[j].arrived
		}
		if s.multi {
			return cols[i].polity < cols[j].polity
		}
		return false
	})
	// Slice 2 output surface: memberships/drift on colony records and
	// the relations summaries are emitted only when the membership
	// layer is active in the run (a founding declaration exists, a
	// colony holds two or more memberships, or a membership event
	// fired). Inactive runs - including every slice-1 DOE cell - keep
	// the slice-1 output schema exactly.
	membershipsActive := false
	if s.polityOn {
		membershipsActive = len(s.decls) > 0
		for _, c := range s.colonyList {
			if len(c.memberships) >= 2 {
				membershipsActive = true
			}
		}
		for _, e := range s.events {
			if e["type"] == "MEMBERSHIP_GAINED" || e["type"] == "MEMBERSHIP_LOST" ||
				e["type"] == "POLITY_FOUNDED" {
				membershipsActive = true
			}
		}
	}
	outCols := []interface{}{}
	maturedSet := map[string]bool{}
	for _, c := range cols {
		var mature interface{}
		if c.mature != nil {
			mature = rnd(*c.mature)
		}
		var osince interface{}
		if c.originSince != nil {
			osince = rnd(*c.originSince)
		}
		var techList []string
		for n := range c.tech {
			techList = append(techList, n)
		}
		sort.Strings(techList)
		if techList == nil {
			techList = []string{}
		}
		entry := map[string]interface{}{
			"id": c.body, "parent": c.parent, "origin_id": c.originID,
			"arrived": rnd(c.arrived), "mature": mature, "is_origin": c.isOrigin,
			"origin_since": osince, "tech_unlocked": techList}
		if s.multi {
			entry["polity"] = c.polity
		}
		if membershipsActive {
			mems := []interface{}{}
			for _, p := range sortedFloatKeys(c.memberships) {
				mems = append(mems, map[string]interface{}{
					"polity": p, "weight": c.memberships[p]})
			}
			entry["memberships"] = mems
			entry["drift"] = rnd(c.drift)
		}
		if c.driftRefSelf {
			// Slice 3: the drift reference was re-based to the
			// colony itself (SCHISM / SECEDE, R25 section 3.3).
			// Emitted only for records that crossed, so runs
			// without a crossing keep the prior schema exactly.
			entry["drift_reference"] = c.body
		}
		outCols = append(outCols, entry)
		if c.body != fx.Origin && c.mature != nil && *c.mature <= s.end {
			maturedSet[c.body] = true
		}
	}
	settled := 0
	for b := range s.everSettled {
		if b != fx.Origin {
			settled++
		}
	}
	var originCols []*colony
	for _, c := range cols {
		if c.isOrigin {
			originCols = append(originCols, c)
		}
	}
	sort.Slice(originCols, func(i, j int) bool {
		if originCols[i].body != originCols[j].body {
			return originCols[i].body < originCols[j].body
		}
		if s.multi {
			return originCols[i].polity < originCols[j].polity
		}
		return false
	})
	outOrigins := []interface{}{}
	for _, c := range originCols {
		oid := c.body
		if s.multi && c.isSeat {
			oid = c.polity
		}
		outOrigins = append(outOrigins, map[string]interface{}{
			"origin_id": oid, "body": c.body, "became_origin_at": rnd(*c.originSince)})
	}
	if s.events == nil {
		s.events = []map[string]interface{}{}
	}
	if s.warnings == nil {
		s.warnings = []string{}
	}
	evOut := make([]interface{}, len(s.events))
	for i, e := range s.events {
		evOut[i] = e
	}
	out := map[string]interface{}{
		"schema":     "public.world-systems.expansion.r24.v1",
		"start_year": s.start, "end_year": s.end, "payload": s.payload,
		"settled": settled, "matured": len(maturedSet),
		"colonies": outCols, "origins": outOrigins,
		"events": evOut, "warnings": s.warnings,
	}
	if s.multi || len(s.emergentSeats) > 0 {
		// Polity summary: emitted when the run declares two or more
		// founding polities, or when a secession founded an emergent
		// polity (slice 3). Single-polity runs without a secession
		// (including the section 11 reduction) keep the legacy output
		// schema exactly.
		outPols := []interface{}{}
		for _, sc := range s.seatsByPolity {
			var techList []string
			for n := range sc.tech {
				techList = append(techList, n)
			}
			sort.Strings(techList)
			if techList == nil {
				techList = []string{}
			}
			outPols = append(outPols, map[string]interface{}{
				"polity": sc.polity, "seat": fx.Origin, "tech_unlocked": techList})
		}
		// Emergent polities (section 7), in founding order, with the
		// derived-trait readout of the derivation table.
		for _, sc := range s.emergentSeats {
			np := s.polByID[sc.seatPolity]
			var techList []string
			for n := range sc.tech {
				techList = append(techList, n)
			}
			sort.Strings(techList)
			if techList == nil {
				techList = []string{}
			}
			outPols = append(outPols, map[string]interface{}{
				"polity": sc.seatPolity, "seat": sc.body,
				"tech_unlocked": techList,
				"emergent":      true, "parent_polity": sc.emergentParent,
				"traits": map[string]interface{}{
					"launch_authority":        np.launchAuthority,
					"secession_posture":       np.secessionPosture,
					"diffusion_policy":        np.diffusionPolicy,
					"establishment":           np.establishment,
					"membership_regime":       np.memberRegime,
					"economic_posture":        np.economicPosture,
					"accrual_rate_multiplier": np.accMult,
					"drift_offset":            rnd(np.driftOffset)}})
		}
		out["polities"] = outPols
	}
	if s.economicOn {
		deps := []interface{}{}
		for _, c := range s.holderRecords() {
			if c.expired || c.depSupplier == nil || c.depSupplier.expired {
				continue
			}
			deps = append(deps, map[string]interface{}{
				"colony":          c.body,
				"colony_polity":   c.polity,
				"supplier":        c.depSupplier.body,
				"supplier_polity": c.depSupplier.polity,
				"resource":        "life-support",
			})
		}
		out["dependencies"] = deps
	}
	if membershipsActive {
		relKeys := make([][2]int, 0, len(s.relations))
		for k := range s.relations {
			relKeys = append(relKeys, k)
		}
		sort.Slice(relKeys, func(i, j int) bool {
			if relKeys[i][0] != relKeys[j][0] {
				return relKeys[i][0] < relKeys[j][0]
			}
			return relKeys[i][1] < relKeys[j][1]
		})
		rels := []interface{}{}
		for _, k := range relKeys {
			pr := s.relations[k]
			rels = append(rels, map[string]interface{}{
				"a": pr.a.body, "a_polity": pr.a.polity,
				"b": pr.b.body, "b_polity": pr.b.polity,
				"r": rnd(pr.value)})
		}
		out["relations"] = rels
		rpKeys := make([][2]string, 0, len(s.rpol))
		for k := range s.rpol {
			rpKeys = append(rpKeys, k)
		}
		sort.Slice(rpKeys, func(i, j int) bool {
			if rpKeys[i][0] != rpKeys[j][0] {
				return rpKeys[i][0] < rpKeys[j][0]
			}
			return rpKeys[i][1] < rpKeys[j][1]
		})
		prs := []interface{}{}
		for _, k := range rpKeys {
			prs = append(prs, map[string]interface{}{
				"a": k[0], "b": k[1], "r": rnd(s.rpol[k])})
		}
		out["polity_relations"] = prs
	}
	return out, nil
}

func main() {
	if len(os.Args) != 4 && len(os.Args) != 5 {
		fmt.Fprintln(os.Stderr, "usage: sol scenario.json sol.json model.json [polities.json]")
		os.Exit(2)
	}
	read := func(p string, v interface{}) {
		raw, err := os.ReadFile(p)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(2)
		}
		if err := json.Unmarshal(raw, v); err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(2)
		}
	}
	var in Input
	read(os.Args[1], &in)
	if len(os.Args) == 5 {
		raw, err := os.ReadFile(os.Args[4])
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(2)
		}
		in.PolitiesData = raw
	}
	var sol Sol
	read(os.Args[2], &sol)
	var model Model
	read(os.Args[3], &model)
	fx, err := loadFixture(sol, model)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
	result, err := compute(in, fx)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
	enc := json.NewEncoder(os.Stdout)
	if err := enc.Encode(result); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
}
