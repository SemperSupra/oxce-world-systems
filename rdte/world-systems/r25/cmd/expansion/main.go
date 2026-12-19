// R23 technology-layer expansion engine (design slices 1-2).
// Implements rdte/world-systems/r23/README.md section 6 (profile-driven
// travel time, payload maturation semantics, derived constraints D0-D5,
// settlement lifetime Ts, deterministic failure draws) and section 10
// (tech tree: emergent/scheduled regimes, tier gating, per-colony accrual,
// light-speed diffusion with latent holding, tech loss on EXPIRE).
// Public-original synthetic only; fictional sites only.
package main

import (
	"encoding/json"
	"fmt"
	"math"
	"os"
	"sort"
	"strconv"
	"strings"
)

// ---- constants (profiles.json constants; validator-compatible) ----
const (
	cMS  = 299792458.0
	gMS2 = 9.80665
	lyM  = 9460730472580800.0
	yrS  = 365.25 * 86400.0
)

// ---- scenario input (schema v2, README sections 6.1 + 10.5) ----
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
type SchedEntry struct {
	Node  string  `json:"node"`
	Year  float64 `json:"year"`
	Scope string  `json:"scope"`
}
type Input struct {
	Geometry     Geometry          `json:"geometry"`
	Branching    bool              `json:"branching"`
	MaxLeg       float64           `json:"max_leg_ly"`
	Speed        float64           `json:"speed_c"`
	Lag          float64           `json:"maturation_years"`
	Interval     float64           `json:"launch_interval_years"`
	Start        float64           `json:"start_year"`
	End          float64           `json:"end_year"`
	Propulsion   string            `json:"propulsion_profile"`
	Payload      string            `json:"payload_profile"`
	Toggles      []string          `json:"breakthroughs"`
	Ts           *float64          `json:"settlement_lifetime_years"`
	Lambda       *float64          `json:"failure_rate_per_year"`
	Seed         int64             `json:"scenario_seed"`
	TechMode     string            `json:"tech_mode"`
	TechTiers    *[]string         `json:"tech_tiers_enabled"`
	ResearchRate *float64          `json:"research_rate"`
	Scheduled    []SchedEntry      `json:"scheduled_unlocks"`
	Priority     []string          `json:"research_priority"`
	Jitter       bool              `json:"tech_jitter"`
	LocalMods    []json.RawMessage `json:"local_cost_modifiers"`
	CivMode      string            `json:"civ_mode"`
	Civ          *CivScenario      `json:"civ"`
	ReceiverCap  *float64          `json:"receiver_capability"`
	// R28 regression & recovery fields (optional; default off).
	RegressionMode  string   `json:"regression_mode"`
	RemnantsEnabled *bool    `json:"remnants_enabled"`
	UpkeepScale     *float64 `json:"upkeep_scale"`
}

// ---- R25 civ scenario additions (PINS section 1) ----
type CivScenario struct {
	DriftRate      *float64           `json:"drift_rate"`
	StockCapYears  *float64           `json:"stock_cap_years"`
	Sites          map[string]CivSite `json:"sites"`
	BeliefPackages []string           `json:"belief_packages"`
	BeliefCarriers []string           `json:"belief_carriers"`
	// R26 section 6 normative declarations (normative_model in
	// civ.json): richer than belief declarations — a package carries
	// codification / enforcement and the section 6.4 gate lists.
	NormativePackages []NormDecl `json:"normative_packages"`
	NormativeCarriers []string   `json:"normative_carriers"`
}

// NormDecl: one declared normative package (R26 section 6.1).
// Codification is required (pointer: absence is a validation error);
// InitialAdherence defaults to 1.0 when absent.
type NormDecl struct {
	ID               string   `json:"id"`
	Codification     *float64 `json:"codification"`
	Enforcement      string   `json:"enforcement"`
	InitialAdherence *float64 `json:"initial_adherence"`
	Protects         []string `json:"protects"`
	Forbids          []string `json:"forbids"`
}
type CivSite struct {
	CapacityClass  *string            `json:"capacity_class"`
	LocalFractions map[string]float64 `json:"local_fractions"`
	LifetimeYears  *float64           `json:"lifetime_years"`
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
type TechNode struct {
	ID     string   `json:"id"`
	Tier   string   `json:"tier"`
	Cost   float64  `json:"cost_research_points"`
	Prereq []string `json:"prerequisites"`
}
type Profiles struct {
	Propulsions []Propulsion `json:"propulsion_profiles"`
	Payloads    []Payload    `json:"payload_profiles"`
	Toggles     []struct {
		ID string `json:"id"`
	} `json:"breakthroughs"`
	Interactions []Interaction `json:"interactions"`
	TechTree     struct {
		Nodes    []TechNode `json:"nodes"`
		Research struct {
			PayloadMultipliers map[string]*float64 `json:"payload_multipliers"`
		} `json:"research"`
	} `json:"tech_tree"`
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
type RegressionSummary struct {
	Episodes       int      `json:"episodes"`
	FirstLapseYear *float64 `json:"first_lapse_year,omitempty"`
	MaxDepth       int      `json:"max_depth"`
	TotalLost      int      `json:"total_lost"`
	RecoveredYear  *float64 `json:"recovered_year,omitempty"`
}
type ColonyTech struct {
	ID              string             `json:"id"`
	Parent          string             `json:"parent"`
	Arrived         float64            `json:"arrived"`
	Mature          float64            `json:"mature"`
	Generation      int                `json:"generation"`
	TechUnlocked    []string           `json:"tech_unlocked"`
	ResearchAccrued float64            `json:"research_accrued"`
	TechRemnants    *[]string          `json:"tech_remnants,omitempty"`
	TechLapsed      *[]string          `json:"tech_lapsed,omitempty"`
	Regression      *RegressionSummary `json:"regression,omitempty"`
}
type Event struct {
	Type      string   `json:"type"`
	From      string   `json:"from,omitempty"`
	To        string   `json:"to,omitempty"`
	Colony    string   `json:"colony,omitempty"`
	Node      string   `json:"node,omitempty"`
	Cause     string   `json:"cause,omitempty"`
	Supplier  string   `json:"supplier,omitempty"`
	Resource  string   `json:"resource,omitempty"`
	Drift     *float64 `json:"drift,omitempty"`
	NewOrigin string   `json:"new_origin,omitempty"`
	Refused   string   `json:"refused,omitempty"`
	Reason    string   `json:"reason,omitempty"`
	Origin    string   `json:"origin,omitempty"`
	Via       string   `json:"via,omitempty"`
	Depart    *float64 `json:"depart,omitempty"`
	Arrive    *float64 `json:"arrive,omitempty"`
	Mature    *float64 `json:"mature,omitempty"`
	At        *float64 `json:"at,omitempty"`
	CrewTime  *float64 `json:"crew_time_years,omitempty"`
	// R25 section 4 belief fields (TRANSMIT / RECEIVE / ADOPT /
	// REJECTED / BELIEF_FORK; SETTLE carries the carriage map).
	Package     string            `json:"package,omitempty"`
	Variant     string            `json:"variant,omitempty"`
	Kind        string            `json:"kind,omitempty"`
	Gate        string            `json:"gate,omitempty"`
	FromVariant string            `json:"from_variant,omitempty"`
	ToVariant   string            `json:"to_variant,omitempty"`
	Belief      map[string]string `json:"belief,omitempty"`
	// R26 section 6 fields: BELIEF_FORK gains text_version for a
	// codified package (section 6.3); ADOPT gains adherence = a0
	// (section 6.2); SETTLE carries the normative carriage map.
	TextVersion string            `json:"text_version,omitempty"`
	Adherence   *float64          `json:"adherence,omitempty"`
	Normative   map[string]string `json:"normative,omitempty"`
	Remnant     *bool             `json:"remnant,omitempty"`
}
type Result struct {
	Schema    string      `json:"schema"`
	Branching bool        `json:"branching"`
	Settled   int         `json:"settled"`
	Matured   int         `json:"matured"`
	Colonies  interface{} `json:"colonies"`
	Events    []Event     `json:"events"`
	Warnings  []string    `json:"warnings"`
}

// ---- R25 civ output (PINS section 8) ----
type Stocks struct {
	LS   float64 `json:"life-support"`
	Prop float64 `json:"propellant"`
	Ind  float64 `json:"industry"`
}

// BeliefOut: one held belief variant in a colony record (section 4).
type BeliefOut struct {
	Variant     string  `json:"variant"`
	Issuer      string  `json:"issuer"`
	IssuerDrift float64 `json:"issuer_drift"`
}

// BeliefMap: per-package holdings. Colony records hold a pointer so a
// belief-on colony holding nothing still emits "belief": {}.
type BeliefMap map[string]BeliefOut

// NormOut: one held normative variant in a colony record (R26
// section 6.2): the belief record plus the adherence state.
type NormOut struct {
	Variant     string  `json:"variant"`
	Issuer      string  `json:"issuer"`
	IssuerDrift float64 `json:"issuer_drift"`
	Adherence   float64 `json:"adherence"`
}

// NormMap: per-package normative holdings (pointer-held like
// BeliefMap).
type NormMap map[string]NormOut

type ColonyCiv struct {
	ID         string     `json:"id"`
	Parent     string     `json:"parent"`
	Arrived    float64    `json:"arrived"`
	Mature     float64    `json:"mature"`
	Generation int        `json:"generation"`
	Population *float64   `json:"population"`
	Capacity   float64    `json:"capacity"`
	Stocks     Stocks     `json:"stocks"`
	Drift      *float64   `json:"drift,omitempty"`
	DriftRef   string     `json:"drift_reference,omitempty"`
	OriginID   string     `json:"origin_id,omitempty"`
	Belief     *BeliefMap `json:"belief,omitempty"`
	Normative  *NormMap   `json:"normative,omitempty"`
}
type ColonyCivTech struct {
	ID              string     `json:"id"`
	Parent          string     `json:"parent"`
	Arrived         float64    `json:"arrived"`
	Mature          float64    `json:"mature"`
	Generation      int        `json:"generation"`
	TechUnlocked    []string   `json:"tech_unlocked"`
	ResearchAccrued float64    `json:"research_accrued"`
	Population      *float64   `json:"population"`
	Capacity        float64    `json:"capacity"`
	Stocks          Stocks     `json:"stocks"`
	Drift           *float64   `json:"drift,omitempty"`
	DriftRef        string     `json:"drift_reference,omitempty"`
	OriginID        string     `json:"origin_id,omitempty"`
	Belief          *BeliefMap         `json:"belief,omitempty"`
	Normative       *NormMap           `json:"normative,omitempty"`
	TechRemnants    *[]string          `json:"tech_remnants,omitempty"`
	TechLapsed      *[]string          `json:"tech_lapsed,omitempty"`
	Regression      *RegressionSummary `json:"regression,omitempty"`
}
type Dep struct {
	Colony   string `json:"colony"`
	Supplier string `json:"supplier"`
	Resource string `json:"resource"`
}
type Rel struct {
	A     string  `json:"a"`
	B     string  `json:"b"`
	Value float64 `json:"value"`
}
type ResultCiv struct {
	Schema       string      `json:"schema"`
	Branching    bool        `json:"branching"`
	Settled      int         `json:"settled"`
	Matured      int         `json:"matured"`
	Colonies     interface{} `json:"colonies"`
	Events       []Event     `json:"events"`
	Warnings     []string    `json:"warnings"`
	Dependencies []Dep       `json:"dependencies"`
	Relations    *[]Rel      `json:"relations,omitempty"`
}

func valid(x float64) bool { return !math.IsNaN(x) && !math.IsInf(x, 0) }
func clampf(x, lo, hi float64) float64 {
	if x < lo {
		return lo
	}
	if x > hi {
		return hi
	}
	return x
}
func popOr0(c *colony) float64 {
	if c.pop == nil {
		return 0
	}
	return *c.pop
}

// foundingDrift: daughter drift at founding (PINS section 4).
func foundingDrift(dLauncher, legDist, tt, rate, isoRef float64) float64 {
	ileg := math.Min(1, (legDist+tt)/isoRef)
	return clampf(round(dLauncher+rate*ileg*tt), 0, 1)
}

// ---- R25 civ constants: parsed from civ.json, or the embedded default ----
// Resource order everywhere (PINS section 2).
var resNames = [3]string{"life-support", "propellant", "industry"}
var resIndex = map[string]int{"life-support": 0, "propellant": 1, "industry": 2}

type civParams struct {
	classes        map[string]float64
	fracs          map[string]map[string]float64
	growth         map[string]*float64
	p0             map[string]*float64
	pMin           float64
	capYears       [3]float64
	lsNeed         float64
	propYield      float64
	indRate        float64
	launchFraction float64
	kitCost        float64
	deltaStarv     float64
	deltaSupp      float64
	overshootFac   float64
	driftDefault   float64
	isoRef         float64
	contactPull    float64
	relRate        float64
	thSchism       float64
	thSecede       float64
	thSecedeRel    float64
	thRefLaunch    float64
	thRefTrans     float64
	thDiffusion    float64
	thBeliefSchism float64
	thBeliefTol    float64
	thRetention    float64
	// R26 section 6 constants (carriers.json parameters, mirrored in
	// civ.json thresholds): the section 6.4 gate threshold and the
	// section 6.2 contact step.
	thNormGate    float64
	adherenceStep float64
}

type civFile struct {
	Resources []struct {
		ID            string  `json:"id"`
		Need          float64 `json:"per_capita_need_per_year"`
		CapYears      float64 `json:"stock_cap_years"`
		PropYield     float64 `json:"propellant_yield_per_population_per_year"`
		PerCapitaProd float64 `json:"per_capita_production_per_year_above_gate"`
	} `json:"resources"`
	CapacityModel struct {
		EnvelopeClasses struct {
			Classes map[string]float64 `json:"classes"`
		} `json:"envelope_classes"`
		LocalFractions struct {
			ByClass map[string]map[string]float64 `json:"by_capacity_class"`
		} `json:"local_fractions"`
	} `json:"capacity_model"`
	PopulationModel struct {
		Growth map[string]*float64 `json:"growth_rate_per_year_by_payload"`
		PMin   float64             `json:"p_min"`
	} `json:"population_model"`
	LaunchPolicy struct {
		LaunchFraction float64             `json:"launch_fraction"`
		KitCost        float64             `json:"colony_kit_industry_cost"`
		P0             map[string]*float64 `json:"p0_default_by_payload"`
	} `json:"launch_policy"`
	DeclineModel struct {
		Delta           map[string]json.RawMessage `json:"delta_per_year"`
		OvershootFactor float64                    `json:"overshoot_factor"`
	} `json:"decline_model"`
	DriftModel struct {
		Rate        float64 `json:"drift_rate_per_year"`
		IsoRef      float64 `json:"isolation_reference_years"`
		ContactPull float64 `json:"contact_pull_value"`
	} `json:"drift_model"`
	RelationsModel struct {
		Rate float64 `json:"relations_rate_per_year"`
	} `json:"relations_model"`
	Thresholds struct {
		Schism         float64  `json:"schism"`
		Secede         float64  `json:"secede"`
		SecedeRel      float64  `json:"secede_relations"`
		RefLaunch      float64  `json:"refuse_launch_relations"`
		RefTrans       float64  `json:"refuse_transfer_relations"`
		Diffusion      float64  `json:"diffusion_tolerance"`
		BeliefSchism   float64  `json:"belief_schism"`
		BeliefTol      float64  `json:"belief_tolerance"`
		RetentionDrift float64  `json:"retention_drift_limit"`
		NormGate       *float64 `json:"normative_gate_threshold"`
		AdherenceStep  *float64 `json:"adherence_contact_step"`
	} `json:"thresholds"`
}

func (f *civFile) params() civParams {
	var cp civParams
	cp.classes = f.CapacityModel.EnvelopeClasses.Classes
	cp.fracs = f.CapacityModel.LocalFractions.ByClass
	cp.growth = f.PopulationModel.Growth
	cp.p0 = f.LaunchPolicy.P0
	cp.pMin = f.PopulationModel.PMin
	for _, r := range f.Resources {
		if i, ok := resIndex[r.ID]; ok {
			cp.capYears[i] = r.CapYears
			switch r.ID {
			case "life-support":
				cp.lsNeed = r.Need
			case "propellant":
				cp.propYield = r.PropYield
			case "industry":
				cp.indRate = r.PerCapitaProd
			}
		}
	}
	cp.launchFraction = f.LaunchPolicy.LaunchFraction
	cp.kitCost = f.LaunchPolicy.KitCost
	cp.deltaStarv, cp.deltaSupp = 0.1, 0.1
	if raw, ok := f.DeclineModel.Delta["starvation"]; ok {
		_ = json.Unmarshal(raw, &cp.deltaStarv)
	}
	if raw, ok := f.DeclineModel.Delta["supplier-loss"]; ok {
		_ = json.Unmarshal(raw, &cp.deltaSupp)
	}
	cp.overshootFac = f.DeclineModel.OvershootFactor
	cp.driftDefault = f.DriftModel.Rate
	cp.isoRef = f.DriftModel.IsoRef
	cp.contactPull = f.DriftModel.ContactPull
	cp.relRate = f.RelationsModel.Rate
	cp.thSchism = f.Thresholds.Schism
	cp.thSecede = f.Thresholds.Secede
	cp.thSecedeRel = f.Thresholds.SecedeRel
	cp.thRefLaunch = f.Thresholds.RefLaunch
	cp.thRefTrans = f.Thresholds.RefTrans
	cp.thDiffusion = f.Thresholds.Diffusion
	cp.thBeliefSchism = f.Thresholds.BeliefSchism
	cp.thBeliefTol = f.Thresholds.BeliefTol
	cp.thRetention = f.Thresholds.RetentionDrift
	// R26 section 6 constants default to the carriers.json values
	// when the civ file does not restate them (the oracle's .get
	// defaults).
	cp.thNormGate = 0.5
	if f.Thresholds.NormGate != nil {
		cp.thNormGate = *f.Thresholds.NormGate
	}
	cp.adherenceStep = 0.05
	if f.Thresholds.AdherenceStep != nil {
		cp.adherenceStep = *f.Thresholds.AdherenceStep
	}
	return cp
}

// defaultCivParams mirrors the committed civ.json values (PINS section 1:
// used when no civ path is passed; only exercised with civ off in gates).
func defaultCivParams() civParams {
	fv := func(x float64) *float64 { return &x }
	return civParams{
		classes: map[string]float64{"marginal": 100, "modest": 10000, "none": 0,
			"origin-scale": 100000000, "substantial": 1000000},
		fracs: map[string]map[string]float64{
			"marginal":     {"life-support": 0.6, "propellant": 0.0, "industry": 0.3},
			"modest":       {"life-support": 0.85, "propellant": 0.3, "industry": 0.6},
			"substantial":  {"life-support": 1.0, "propellant": 0.7, "industry": 0.9},
			"origin-scale": {"life-support": 1.0, "propellant": 1.0, "industry": 1.0},
		},
		growth: map[string]*float64{"generation": fv(0.02), "sleeper": fv(0.02),
			"cyborg": fv(0.015), "seed": fv(0.01), "robotic": nil, "meme": nil},
		p0: map[string]*float64{"generation": fv(5000), "sleeper": fv(5000),
			"cyborg": fv(1000), "seed": fv(200), "robotic": nil},
		pMin:           50,
		capYears:       [3]float64{5, 5, 5},
		lsNeed:         1.0,
		propYield:      0.02,
		indRate:        0.05,
		launchFraction: 0.5,
		kitCost:        500,
		deltaStarv:     0.1,
		deltaSupp:      0.1,
		overshootFac:   2,
		driftDefault:   0.002,
		isoRef:         10,
		contactPull:    0.01,
		relRate:        0.05,
		thSchism:       0.6,
		thSecede:       0.75,
		thSecedeRel:    -0.25,
		thRefLaunch:    -0.25,
		thRefTrans:     -0.5,
		thDiffusion:    0.7,
		thBeliefSchism: 0.4,
		thBeliefTol:    0.5,
		thRetention:    0.8,
		thNormGate:     0.5,
		adherenceStep:  0.05,
	}
}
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

// ---- deterministic draws (README sections 6.3 + 10.4) ----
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
func jitterU(seed int64, colonyID, nodeID string) float64 {
	key := colonyID + "|" + nodeID
	z := splitmix64(uint64(seed) ^ fnv1a64([]byte(key)))
	return float64(z>>11) * (1.0 / 9007199254740992.0)
}

// capabilityU: the receiver-capability draw of R23 section 3.6 (used by
// R25 section 4 belief admission): the section 6.3 / 10.4 construction
// keyed by the receiver system alone.
func capabilityU(seed int64, to string) float64 {
	key := to + "|receiver"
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
	lambdaBase float64
	lambdaMult float64
	effCruise  float64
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
	tech            map[string]bool
	latent          map[string]bool
	latentFrom      map[string]*colony
	accrued         float64
	accrLast        *float64
	// R25 civ state (PINS section 4); unused when civ off.
	pop                 *float64
	K                   float64
	frac                [3]float64
	stocks              [3]float64
	civLast             float64
	declineCause        string
	supplierLossPending bool
	edges               map[string]string
	drift               float64
	driftRef            string
	schismed, seceded   bool
	// R25 section 4 belief state (unused unless belief is in play).
	schismCause string
	schismAt    *float64
	belief      map[string]beliefHolding
	beliefNext  map[string]float64
	beliefForks map[string]int
	// R26 section 6 normative state (unused unless normative
	// packages are in play): the belief record plus adherence.
	norm                map[string]normHolding
	normNext            map[string]float64
	normForks           map[string]int
	normRefusedLaunches map[string]bool
	originID, originVia string
	lineage             []string
	lastLaunch          *lastLaunch
	refusedTransfers    map[refKey]bool
	refusedLaunches     map[string]bool
	// scratch per civ step
	ratesProd, ratesCons, coverage [3]float64
	stepDt                         float64
	civProcessed                   bool
	// R28 regression & recovery state (unused unless regression_mode=on)
	lapsed       map[string]bool
	remnants     map[string]bool
	regPreSet    map[string]bool
	regActive    bool
	regEpisodes  int
	regFirstYr   *float64
	regRecovYr   *float64
	regMaxDepth  int
	regTotalLost int
}
type lastLaunch struct {
	to     string
	depart float64
}

// beliefHolding: one held variant of a belief package (section 4):
// the variant id, its issuing colony, and the issuer's drift stamped
// at issuance.
type beliefHolding struct {
	variant     string
	issuer      string
	issuerDrift float64
}

// beliefSignal: an in-flight belief transmission (section 4 over the
// R23 section 3.6 carrier semantics).
type beliefSignal struct {
	from, to    string
	depart      float64
	arrive      float64
	pkg         string
	variant     string
	issuer      string
	issuerDrift float64
	sender      *colony
}

// normHolding: one held variant of a normative package (R26
// section 6.2): the belief record plus the colony's adherence.
type normHolding struct {
	variant     string
	issuer      string
	issuerDrift float64
	adherence   float64
}

// normDeclRun: a validated normative package declaration (R26
// section 6.1) with its section 6.4 gate lists as sets.
type normDeclRun struct {
	id               string
	codification     float64
	enforcement      string
	initialAdherence float64
	protects         map[string]bool
	forbids          map[string]bool
}

// normSignal: an in-flight normative transmission (R26 section 6):
// the belief signal plus the sender's adherence at departure (the
// section 6.2 contact step reads the departure snapshot).
type normSignal struct {
	from, to        string
	depart          float64
	arrive          float64
	pkg             string
	variant         string
	issuer          string
	issuerDrift     float64
	senderAdherence float64
	sender          *colony
}

type beliefKey struct{ pkg, from, to string }

type beliefOption struct {
	dep, arr      float64
	src, dst, pkg string
	col           *colony
}
type refKey struct{ node, from string }
type pairKey struct{ a, b string }
type pairState struct {
	r, lastT float64
}
type ship struct {
	from, to       string
	depart, arrive float64
	outcome        int // 0 settle, 1 lost, 2 flyby
}
type transfer struct {
	from, to, node string
	arrive         float64
	sender         *colony
}

const (
	outSettle = 0
	outLost   = 1
	outFlyby  = 2
)

func simulate(in Input, profs Profiles) (interface{}, error) {
	return simulateCfg(in, profs, nil)
}

func simulateCfg(in Input, profs Profiles, cfgIn *civParams) (interface{}, error) {
	cfg := defaultCivParams()
	if cfgIn != nil {
		cfg = *cfgIn
	}
	civMode := in.CivMode
	if civMode == "" {
		civMode = "off"
	}
	civOn := civMode == "resources" || civMode == "full"
	civFull := civMode == "full"
	if in.Propulsion == "" {
		in.Propulsion = "legacy-ftl"
	}
	if in.Payload == "" {
		in.Payload = "legacy-unspecified"
	}
	if in.TechMode == "" {
		in.TechMode = "off"
	}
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
	if civMode != "off" && !civOn {
		return nil, fmt.Errorf("unknown civ_mode: %s", in.CivMode)
	}
	techOn := in.TechMode != "off"
	if in.TechMode != "off" && in.TechMode != "emergent" && in.TechMode != "scheduled" && in.TechMode != "both" {
		return nil, fmt.Errorf("unknown tech_mode: %s", in.TechMode)
	}
	emergentOn := in.TechMode == "emergent" || in.TechMode == "both"
	schedOn := in.TechMode == "scheduled" || in.TechMode == "both"
	if pay.LedgerVariant == "meme" {
		return nil, fmt.Errorf("payload meme: NOT_RUN (design section 3.6: meme ledger reviewed separately; section 10 diffusion reuses its transmission semantics only)")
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
	// ---- tech-tree validation (README section 10) ----
	nodeByID := map[string]TechNode{}
	for _, n := range profs.TechTree.Nodes {
		nodeByID[n.ID] = n
	}
	tiersEnabled := map[string]bool{"T1": true, "T2": true, "T3": true}
	if in.TechTiers != nil {
		tiersEnabled = map[string]bool{}
		for _, tr := range *in.TechTiers {
			if tr != "T1" && tr != "T2" && tr != "T3" {
				return nil, fmt.Errorf("unknown tech tier: %s", tr)
			}
			tiersEnabled[tr] = true
		}
	}
	if techOn {
		if len(in.LocalMods) > 0 {
			return nil, fmt.Errorf("local_cost_modifiers: NOT_RUN (no envelope fields in this geometry)")
		}
		if in.ResearchRate != nil && (!valid(*in.ResearchRate) || *in.ResearchRate < 0) {
			return nil, fmt.Errorf("invalid research_rate")
		}
		for _, t := range in.Toggles {
			if nd, exists := nodeByID[t]; exists && !tiersEnabled[nd.Tier] {
				return nil, fmt.Errorf("breakthrough %s in disabled tier %s (tech_mode on)", t, nd.Tier)
			}
		}
		if toggles["longevity"] && toggles["mind-uploading"] {
			return nil, fmt.Errorf("mutually exclusive breakthroughs in pre-unlocked set: longevity + mind-uploading (section 10.3)")
		}
		for _, pid := range in.Priority {
			if _, exists := nodeByID[pid]; !exists {
				return nil, fmt.Errorf("unknown research_priority node: %s", pid)
			}
		}
	}
	if !schedOn && len(in.Scheduled) > 0 {
		return nil, fmt.Errorf("scheduled_unlocks require tech_mode scheduled or both")
	}
	// sites (validated before scheduled-scope checks, which reference them)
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
	// ---- R25 civ helpers + validation (PINS sections 1-2) ----
	driftRateEff := cfg.driftDefault
	if in.Civ != nil && in.Civ.DriftRate != nil {
		driftRateEff = *in.Civ.DriftRate
	}
	capYearsEff := func(res int) float64 {
		if in.Civ != nil && in.Civ.StockCapYears != nil {
			return *in.Civ.StockCapYears
		}
		return cfg.capYears[res]
	}
	siteClass := func(sys string) string {
		if in.Civ != nil {
			if cs, ok := in.Civ.Sites[sys]; ok && cs.CapacityClass != nil {
				return *cs.CapacityClass
			}
		}
		if sys == origin {
			return "origin-scale"
		}
		return "substantial"
	}
	siteK := func(sys string) float64 { return cfg.classes[siteClass(sys)] }
	siteFrac := func(sys string) [3]float64 {
		var f [3]float64
		base := cfg.fracs[siteClass(sys)]
		for i, name := range resNames {
			f[i] = base[name]
		}
		if in.Civ != nil {
			if cs, ok := in.Civ.Sites[sys]; ok {
				for name, v := range cs.LocalFractions {
					f[resIndex[name]] = v
				}
			}
		}
		return f
	}
	effTsFor := func(c *colony) *float64 {
		if civOn && in.Civ != nil {
			if cs, ok := in.Civ.Sites[c.sys]; ok && cs.LifetimeYears != nil {
				return cs.LifetimeYears
			}
		}
		return in.Ts
	}
	growthRate, hasGrowth := cfg.growth[in.Payload]
	popFree := !hasGrowth || growthRate == nil
	var p0Default *float64
	if v, ok := cfg.p0[in.Payload]; ok {
		p0Default = v
	}
	if civOn && in.Civ != nil {
		if in.Civ.DriftRate != nil && (!valid(*in.Civ.DriftRate) || *in.Civ.DriftRate < 0) {
			return nil, fmt.Errorf("invalid civ drift_rate")
		}
		if in.Civ.StockCapYears != nil && (!valid(*in.Civ.StockCapYears) || *in.Civ.StockCapYears <= 0) {
			return nil, fmt.Errorf("invalid civ stock_cap_years")
		}
		for sys, cs := range in.Civ.Sites {
			if _, ok := sites[sys]; !ok {
				return nil, fmt.Errorf("civ site not in geometry: %s", sys)
			}
			if cs.CapacityClass != nil {
				if _, ok := cfg.classes[*cs.CapacityClass]; !ok {
					return nil, fmt.Errorf("unknown capacity_class: %s", *cs.CapacityClass)
				}
			}
			for name, v := range cs.LocalFractions {
				if _, ok := resIndex[name]; !ok {
					return nil, fmt.Errorf("unknown civ resource: %s", name)
				}
				if !valid(v) || v < 0 || v > 1 {
					return nil, fmt.Errorf("invalid civ local fraction for resource %s", name)
				}
			}
			if cs.LifetimeYears != nil && (!valid(*cs.LifetimeYears) || *cs.LifetimeYears <= 0) {
				return nil, fmt.Errorf("invalid civ lifetime_years for site %s", sys)
			}
		}
	}
	// ---- R28 regression & recovery validation ----
	regMode := in.RegressionMode
	if regMode == "" {
		regMode = "off"
	}
	if regMode != "off" && regMode != "on" {
		return nil, fmt.Errorf("bad regression_mode: %s", regMode)
	}
	regressionOn := regMode == "on"
	if regressionOn && !civFull {
		return nil, fmt.Errorf("regression_mode on requires civ_mode full")
	}
	if !regressionOn && (in.RemnantsEnabled != nil || in.UpkeepScale != nil) {
		return nil, fmt.Errorf("remnants_enabled and upkeep_scale require regression_mode on")
	}
	remnantsEnabled := true
	if in.RemnantsEnabled != nil {
		remnantsEnabled = *in.RemnantsEnabled
	}
	upkeepScale := 1.0
	if in.UpkeepScale != nil {
		upkeepScale = *in.UpkeepScale
		if !valid(upkeepScale) || upkeepScale < 0 {
			return nil, fmt.Errorf("invalid upkeep_scale")
		}
	}
	type regNodeSpec struct {
		basis  string
		upkeep float64
		minPop float64
	}
	regSpecs := map[string]regNodeSpec{
		"hibernation-torpor":       {basis: "population", upkeep: 1.0, minPop: 500},
		"closed-loop-ecosystem":    {basis: "population", upkeep: 1.5, minPop: 500},
		"artificial-gravity":       {basis: "industry", upkeep: 2.0},
		"ectogenesis":              {basis: "industry", upkeep: 3.0},
		"ai-childrearing":          {basis: "industry", upkeep: 4.0},
		"genome-vault-synthesis":   {basis: "vault", upkeep: 2.0},
		"radiation-hardening":      {basis: "population", upkeep: 3.0, minPop: 2000},
		"directed-panspermia":      {basis: "industry", upkeep: 6.5},
		"synbio-bootstrap":         {basis: "industry", upkeep: 7.0},
		"longevity":                {basis: "population", upkeep: 4.0, minPop: 2000},
		"self-repairing-materials": {basis: "fab", upkeep: 9.0},
		"mind-uploading":           {basis: "fab", upkeep: 15.0},
		"inertial-damping":         {basis: "industry", upkeep: 50.0},
	}
	const remnantMinPop = 200.0
	const remnantCostFraction = 0.25
	// ---- belief declaration validation (design section 4) ----
	// Declared under the scenario civ object; the civ object is ignored
	// entirely when civ_mode is off, so none of this runs then.
	beliefOn := false
	var beliefPkgs []string
	beliefCarriers := map[string]bool{"transmission": true, "carriage": true}
	receiverCap := 1.0
	normOn := false
	var normPkgs []normDeclRun
	normByID := map[string]*normDeclRun{}
	normCarriers := map[string]bool{"transmission": true, "carriage": true}
	if civOn {
		if in.Civ != nil && in.Civ.BeliefPackages != nil {
			if !civFull {
				return nil, fmt.Errorf("belief_packages require civ_mode full (design section 4)")
			}
			seenPkgs := map[string]bool{}
			for _, pkg := range in.Civ.BeliefPackages {
				if !strings.HasPrefix(pkg, "belief:") || len(pkg) <= len("belief:") ||
					len(pkg) > 64 || seenPkgs[pkg] {
					return nil, fmt.Errorf("invalid belief package id: %s", pkg)
				}
				seenPkgs[pkg] = true
			}
			beliefPkgs = in.Civ.BeliefPackages
		}
		if in.Civ != nil && in.Civ.BeliefCarriers != nil {
			if len(beliefPkgs) == 0 {
				return nil, fmt.Errorf("belief_carriers declared but no belief_packages in play")
			}
			if len(in.Civ.BeliefCarriers) == 0 {
				return nil, fmt.Errorf("belief_carriers must be a non-empty subset of [transmission, carriage]")
			}
			beliefCarriers = map[string]bool{}
			for _, cname := range in.Civ.BeliefCarriers {
				if cname != "transmission" && cname != "carriage" {
					return nil, fmt.Errorf("unknown belief carrier: %s", cname)
				}
				beliefCarriers[cname] = true
			}
		}
		beliefOn = civFull && len(beliefPkgs) > 0
		if beliefOn && in.ReceiverCap != nil {
			if !valid(*in.ReceiverCap) || *in.ReceiverCap < 0 || *in.ReceiverCap > 1 {
				return nil, fmt.Errorf("receiver_capability outside [0,1]")
			}
			receiverCap = *in.ReceiverCap
		}
		// ---- normative declaration validation (R26 section 6.1) ----
		if in.Civ != nil && in.Civ.NormativePackages != nil {
			if !civFull {
				return nil, fmt.Errorf("normative_packages require civ_mode full (R26 section 6)")
			}
			for _, decl := range in.Civ.NormativePackages {
				pid := decl.ID
				if !strings.HasPrefix(pid, "norm:") || len(pid) <= len("norm:") ||
					len(pid) > 64 || normByID[pid] != nil {
					return nil, fmt.Errorf("invalid normative package id: %s", pid)
				}
				if decl.Codification == nil || !valid(*decl.Codification) ||
					*decl.Codification < 0 || *decl.Codification > 1 {
					return nil, fmt.Errorf("invalid codification for normative package %s", pid)
				}
				if decl.Enforcement != "institutional" && decl.Enforcement != "social" &&
					decl.Enforcement != "none" {
					return nil, fmt.Errorf("invalid enforcement for normative package %s", pid)
				}
				ia := 1.0
				if decl.InitialAdherence != nil {
					if !valid(*decl.InitialAdherence) || *decl.InitialAdherence < 0 ||
						*decl.InitialAdherence > 1 {
						return nil, fmt.Errorf("invalid initial_adherence for normative package %s", pid)
					}
					ia = *decl.InitialAdherence
				}
				protects := map[string]bool{}
				for _, s := range decl.Protects {
					if _, ok := sites[s]; !ok {
						return nil, fmt.Errorf("invalid protects for normative package %s", pid)
					}
					protects[s] = true
				}
				forbids := map[string]bool{}
				for _, s := range decl.Forbids {
					if s == "" || len(s) > 64 {
						return nil, fmt.Errorf("invalid forbids for normative package %s", pid)
					}
					forbids[s] = true
				}
				nd := normDeclRun{id: pid, codification: *decl.Codification,
					enforcement: decl.Enforcement, initialAdherence: ia,
					protects: protects, forbids: forbids}
				normPkgs = append(normPkgs, nd)
				normByID[pid] = &normPkgs[len(normPkgs)-1]
			}
		}
		if in.Civ != nil && in.Civ.NormativeCarriers != nil {
			if len(normPkgs) == 0 {
				return nil, fmt.Errorf("normative_carriers declared but no normative_packages in play")
			}
			if len(in.Civ.NormativeCarriers) == 0 {
				return nil, fmt.Errorf("normative_carriers must be a non-empty subset of [transmission, carriage]")
			}
			normCarriers = map[string]bool{}
			for _, cname := range in.Civ.NormativeCarriers {
				if cname != "transmission" && cname != "carriage" {
					return nil, fmt.Errorf("unknown normative carrier: %s", cname)
				}
				normCarriers[cname] = true
			}
		}
		normOn = civFull && len(normPkgs) > 0
	}
	if techOn && schedOn {
		for _, se := range in.Scheduled {
			nd, exists := nodeByID[se.Node]
			if !exists {
				return nil, fmt.Errorf("unknown scheduled node: %s", se.Node)
			}
			if !tiersEnabled[nd.Tier] {
				return nil, fmt.Errorf("scheduled node %s in disabled tier %s", se.Node, nd.Tier)
			}
			if !valid(se.Year) {
				return nil, fmt.Errorf("invalid scheduled year for node %s", se.Node)
			}
			if se.Scope != "origin" && se.Scope != "all-mature" {
				if !strings.HasPrefix(se.Scope, "colony:") {
					return nil, fmt.Errorf("invalid scheduled scope: %s", se.Scope)
				}
				id := strings.TrimPrefix(se.Scope, "colony:")
				if _, exists := sites[id]; !exists {
					return nil, fmt.Errorf("scheduled scope names nonexistent colony: %s", id)
				}
			}
		}
	}
	// ---- scenario-level checks (tech off path preserved from slice 1) ----
	if !techOn {
		for _, req := range pay.Viability {
			if !toggles[req] {
				return nil, fmt.Errorf("NOT_VIABLE: payload %s requires breakthrough %s", pay.ID, req)
			}
		}
	}
	if pay.ID == "legacy-unspecified" && in.Ts != nil {
		return nil, fmt.Errorf("settlement_lifetime_years must be null with legacy-unspecified")
	}
	if !pay.CompatOnly && !techOn {
		for _, ix := range profs.Interactions {
			if ix.Payload == pay.ID && ix.Propulsion == prof.ID && ix.Verdict == "INCOMPATIBLE" {
				flipped := pay.ID == "cyborg" && prof.ID == "beam-sail" && toggles["mind-uploading"]
				if !flipped {
					return nil, fmt.Errorf("INCOMPATIBLE: payload %s x propulsion %s", pay.ID, prof.ID)
				}
			}
		}
	}
	globalEff, err := derive(in, prof, pay, toggles)
	if err != nil {
		return nil, err
	}
	// per-colony effective parameters (tech on), cached by unlocked set
	effCache := map[string]effParams{}
	effFor := func(c *colony) effParams {
		if !techOn {
			return globalEff
		}
		ids := make([]string, 0, len(c.tech))
		for id := range c.tech {
			ids = append(ids, id)
		}
		sort.Strings(ids)
		key := strings.Join(ids, ",")
		if e, hit := effCache[key]; hit {
			return e
		}
		set := map[string]bool{}
		for _, id := range ids {
			set[id] = true
		}
		e, derr := derive(in, prof, pay, set)
		if derr != nil {
			e = globalEff
		}
		effCache[key] = e
		return e
	}
	canLaunch := func(c *colony) (effParams, bool) {
		if !techOn {
			return globalEff, true
		}
		for _, req := range pay.Viability {
			if !c.tech[req] {
				return effParams{}, false
			}
		}
		if !pay.CompatOnly {
			for _, ix := range profs.Interactions {
				if ix.Payload == pay.ID && ix.Propulsion == prof.ID && ix.Verdict == "INCOMPATIBLE" {
					flipped := pay.ID == "cyborg" && prof.ID == "beam-sail" && c.tech["mind-uploading"]
					if !flipped {
						return effParams{}, false
					}
				}
			}
		}
		return effFor(c), true
	}
	// ---- simulation state ----
	now := in.Start
	originCol := &colony{sys: origin, parent: "", arrived: in.Start, mature: in.Start, next: in.Start, gen: 1,
		tech: map[string]bool{}, latent: map[string]bool{}, latentFrom: map[string]*colony{}}
	if civOn {
		originCol.K = siteK(origin)
		originCol.frac = siteFrac(origin)
		originCol.edges = map[string]string{}
		originCol.refusedTransfers = map[refKey]bool{}
		originCol.refusedLaunches = map[string]bool{}
		originCol.normRefusedLaunches = map[string]bool{}
		if !popFree {
			v := originCol.K
			originCol.pop = &v
		}
		originCol.stocks[0] = capYearsEff(0) * popOr0(originCol) * cfg.lsNeed
		originCol.civLast = in.Start
		originCol.driftRef = origin
		originCol.originID = origin
		if beliefOn {
			// The root origin holds the root variant of every declared
			// package (section 4): variant <package>@<origin>, issuer
			// the origin itself, issuer drift 0.
			originCol.belief = map[string]beliefHolding{}
			originCol.beliefNext = map[string]float64{}
			originCol.beliefForks = map[string]int{}
			for _, pkg := range beliefPkgs {
				originCol.belief[pkg] = beliefHolding{variant: pkg + "@" + origin, issuer: origin, issuerDrift: 0}
				originCol.beliefNext[pkg] = in.Start
				originCol.beliefForks[pkg] = 0
			}
		}
		if normOn {
			// The origin holds each declared normative package's
			// root variant from the start, at its declared initial
			// adherence (R26 section 6.2).
			originCol.norm = map[string]normHolding{}
			originCol.normNext = map[string]float64{}
			originCol.normForks = map[string]int{}
			for i := range normPkgs {
				decl := &normPkgs[i]
				originCol.norm[decl.id] = normHolding{variant: decl.id + "@" + origin,
					issuer: origin, issuerDrift: 0, adherence: decl.initialAdherence}
				originCol.normNext[decl.id] = in.Start
				originCol.normForks[decl.id] = 0
			}
		}
	}
	if techOn {
		for t := range toggles {
			originCol.tech[t] = true
		}
	}
	colonies := []*colony{originCol}
	alive := map[string]*colony{origin: originCol}
	everSettled := map[string]bool{}
	lastGen := map[string]int{origin: 1}
	reserved := map[string]bool{}
	var pending []ship
	var transfers []transfer
	adjacency := map[string]map[string]bool{}
	var events []Event
	var events18 []Event18
	pairs := map[pairKey]*pairState{}
	var registerContact func(aSys, bSys string, t float64)
	warnings := []string{}
	emit := func(ev Event) {
		events = append(events, ev)
		if globalEff.legacyMode && !techOn {
			events18 = append(events18, Event18{From: ev.From, To: ev.To, Depart: *ev.Depart, Arrive: *ev.Arrive, Mature: *ev.Mature})
		}
	}
	colonyOrder := func() []*colony {
		out := make([]*colony, len(colonies))
		copy(out, colonies)
		sort.Slice(out, func(i, j int) bool {
			if out[i].sys != out[j].sys {
				return out[i].sys < out[j].sys
			}
			return out[i].gen < out[j].gen
		})
		return out
	}
	excluded := func(c *colony, node string) bool {
		return (node == "longevity" && c.tech["mind-uploading"]) ||
			(node == "mind-uploading" && c.tech["longevity"])
	}
	sendTech := func(c *colony, node string, t float64) {
		nbs := []string{}
		for nb := range adjacency[c.sys] {
			nbs = append(nbs, nb)
		}
		sort.Strings(nbs)
		for _, nb := range nbs {
			if alive[nb] == nil {
				continue
			}
			emit(Event{Type: "TECH_SEND", From: c.sys, To: nb, Node: node, Depart: fptr(t)})
			if registerContact != nil {
				registerContact(c.sys, nb, t)
			}
			arr := round(t + dist(sites[c.sys], sites[nb]))
			transfers = append(transfers, transfer{from: c.sys, to: nb, node: node, arrive: arr, sender: c})
		}
	}
	gainNode := func(c *colony, node, cause string, t float64) bool {
		if c.tech[node] {
			return false
		}
		if regressionOn && c.lapsed != nil && c.lapsed[node] {
			cause = "recovery"
			delete(c.lapsed, node)
			if c.remnants != nil {
				delete(c.remnants, node)
			}
		}
		c.tech[node] = true
		delete(c.latent, node)
		if c.latentFrom != nil {
			delete(c.latentFrom, node)
		}
		emit(Event{Type: "TECH_UNLOCK", Colony: c.sys, Node: node, Cause: cause, At: fptr(t)})
		if regressionOn && c.regActive {
			covered := true
			for p := range c.regPreSet {
				if !c.tech[p] {
					covered = false
					break
				}
			}
			if covered {
				c.regActive = false
				c.regRecovYr = fptr(t)
			}
		}
		sendTech(c, node, t)
		return true
	}
	effCost := func(c *colony, node string) float64 {
		cost := nodeByID[node].Cost
		if regressionOn && c.remnants != nil && c.remnants[node] {
			cost *= remnantCostFraction
		}
		if in.Jitter {
			cost *= 0.5 + jitterU(in.Seed, c.sys, node)
		}
		return cost
	}
	pickTarget := func(c *colony) string {
		avail := map[string]bool{}
		for _, nd := range profs.TechTree.Nodes {
			if !tiersEnabled[nd.Tier] || c.tech[nd.ID] || c.latent[nd.ID] || excluded(c, nd.ID) {
				continue
			}
			okp := true
			for _, p := range nd.Prereq {
				if !(c.tech[p] || (regressionOn && c.remnants != nil && c.remnants[nd.ID] && c.remnants[p])) {
					okp = false
					break
				}
			}
			if okp {
				avail[nd.ID] = true
			}
		}
		for _, pid := range in.Priority {
			if avail[pid] {
				return pid
			}
		}
		best := ""
		for id := range avail {
			if best == "" || effCost(c, id) < effCost(c, best) ||
				(effCost(c, id) == effCost(c, best) && id < best) {
				best = id
			}
		}
		return best
	}
	researchRate := 1.0
	if in.ResearchRate != nil {
		researchRate = *in.ResearchRate
	}
	payMult := 1.0
	if m, exists := profs.TechTree.Research.PayloadMultipliers[pay.ID]; exists && m != nil {
		payMult = *m
	}
	accrualRate := researchRate * payMult
	// scheduled entries, sorted (year, node, scope); applied/voided tracked by index
	type schedState struct {
		e    SchedEntry
		done bool
	}
	var scheds []*schedState
	if techOn && schedOn {
		for _, se := range in.Scheduled {
			scheds = append(scheds, &schedState{e: se})
		}
		sort.SliceStable(scheds, func(i, j int) bool {
			if scheds[i].e.Year != scheds[j].e.Year {
				return scheds[i].e.Year < scheds[j].e.Year
			}
			if scheds[i].e.Node != scheds[j].e.Node {
				return scheds[i].e.Node < scheds[j].e.Node
			}
			return scheds[i].e.Scope < scheds[j].e.Scope
		})
	}
	type candidate struct {
		from, to       string
		depart, arrive float64
		src            *colony
		eff            effParams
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
			eff, okc := canLaunch(c)
			if !okc {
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
				x := candidate{c.sys, id, depart, arrival, c, eff}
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

	// ================= R25 civ machinery (PINS sections 2-7) =================
	pairOf := func(a, b string) pairKey {
		if a < b {
			return pairKey{a, b}
		}
		return pairKey{b, a}
	}
	sharedParentage := func(a, b *colony) bool {
		return a.parent == b.sys || b.parent == a.sys ||
			(a.parent != "" && a.parent == b.parent)
	}
	registerContact = func(aSys, bSys string, t float64) {
		if !civFull || aSys == bSys {
			return
		}
		k := pairOf(aSys, bSys)
		if _, ok := pairs[k]; ok {
			return
		}
		r := 0.4
		if ca, cb := alive[aSys], alive[bSys]; ca != nil && cb != nil && sharedParentage(ca, cb) {
			r = 0.8
		}
		pairs[k] = &pairState{r: r, lastT: t}
	}
	// civRates: production/consumption rates from CURRENT stored state.
	civRates := func(c *colony) (prod, cons [3]float64) {
		cons[0] = popOr0(c)
		if c.frac[0] == 1.0 {
			prod[0] = 1.2 * cons[0]
		} else {
			prod[0] = c.frac[0] * cons[0]
		}
		scale := popOr0(c)
		if c.pop == nil {
			scale = c.K
		}
		prod[1] = scale * cfg.propYield * c.frac[1]
		if c.pop == nil || *c.pop >= cfg.launchFraction*c.K {
			prod[2] = scale * cfg.indRate * c.frac[2]
		}
		return prod, cons
	}
	civCaps := func(prod, cons [3]float64) [3]float64 {
		return [3]float64{capYearsEff(0) * cons[0], capYearsEff(1) * prod[1], capYearsEff(2) * prod[2]}
	}
	declineDelta := func(c *colony, P float64) float64 {
		switch c.declineCause {
		case "starvation":
			return cfg.deltaStarv
		case "supplier-loss":
			return cfg.deltaSupp
		case "overshoot":
			if c.K == 0 {
				return 0.1
			}
			return 0.1 * (P/c.K - 1)
		}
		return 0
	}
	expireColony := func(c *colony) {
		c.expired = true
		if alive[c.sys] == c {
			delete(alive, c.sys)
		}
		c.tech = map[string]bool{}
		c.latent = map[string]bool{}
		c.latentFrom = map[string]*colony{}
		c.accrued = 0
		c.accrLast = nil
		c.edges = map[string]string{}
		// Beliefs die with the colony; a re-founded colony at the site
		// starts with no holdings (fork counts are kept on the record,
		// as in the oracle).
		c.belief = map[string]beliefHolding{}
		c.beliefNext = map[string]float64{}
		// Normative holdings die with the colony too (R26 section 6
		// rides the belief lifecycle).
		c.norm = map[string]normHolding{}
		c.normNext = map[string]float64{}
	}
	legCost := func(from, to string) float64 {
		return round(100 * dist(sites[from], sites[to]) / 11)
	}
	effP0Of := func(c *colony) float64 {
		if c.pop == nil {
			return math.Inf(1)
		}
		if p0Default == nil {
			return -1
		}
		return math.Min(math.Min(*p0Default, 0.1**c.pop), *c.pop-cfg.pMin)
	}
	// Dijkstra route distances over settled adjacency.
	routeDists := func(from string) map[string]float64 {
		dists := map[string]float64{from: 0}
		done := map[string]bool{}
		for {
			u := ""
			ud := math.Inf(1)
			for sys, d := range dists {
				if !done[sys] && d < ud {
					u, ud = sys, d
				}
			}
			if u == "" {
				break
			}
			done[u] = true
			nbs := []string{}
			for nb := range adjacency[u] {
				nbs = append(nbs, nb)
			}
			sort.Strings(nbs)
			for _, nb := range nbs {
				nd := ud + dist(sites[u], sites[nb])
				if cur, ok := dists[nb]; !ok || nd < cur {
					dists[nb] = nd
				}
			}
		}
		return dists
	}
	// isolationOf: lexicographic (distance, travel) Dijkstra to root origin.
	isolationOf := func(c *colony) float64 {
		if c.sys == origin {
			return 0
		}
		type cost struct{ d, tr float64 }
		eff := effFor(c)
		best := map[string]cost{c.sys: {}}
		done := map[string]bool{}
		for {
			u := ""
			var uc cost
			first := true
			for sys, co := range best {
				if done[sys] {
					continue
				}
				if first || co.d < uc.d || (co.d == uc.d && (co.tr < uc.tr || (co.tr == uc.tr && sys < u))) {
					u, uc, first = sys, co, false
				}
			}
			if first {
				break
			}
			done[u] = true
			if u == origin {
				break
			}
			nbs := []string{}
			for nb := range adjacency[u] {
				nbs = append(nbs, nb)
			}
			sort.Strings(nbs)
			for _, nb := range nbs {
				dd := dist(sites[u], sites[nb])
				ttRaw, _, _ := travelTime(dd, prof, eff.effCruise, in.Speed)
				nc := cost{uc.d + dd, uc.tr + round(ttRaw)}
				if cur, ok := best[nb]; !ok || nc.d < cur.d || (nc.d == cur.d && nc.tr < cur.tr) {
					best[nb] = nc
				}
			}
		}
		oc, ok := best[origin]
		if !ok {
			return 1
		}
		return math.Min(1, (oc.d+oc.tr)/cfg.isoRef)
	}
	relationsTarget := func(a, b *colony) float64 {
		diff := math.Abs(a.drift - b.drift)
		comp := 0.0
		for _, rn := range resNames {
			ea, oka := a.edges[rn]
			eb, okb := b.edges[rn]
			if oka && okb && ea == eb {
				comp = 0.3
			}
		}
		if a.lastLaunch != nil && b.lastLaunch != nil && a.lastLaunch.to == b.lastLaunch.to &&
			math.Abs(a.lastLaunch.depart-b.lastLaunch.depart) <= in.Interval {
			comp = 0.3
		}
		kin := 0.0
		if sharedParentage(a, b) && diff <= 0.5 {
			kin = 0.2
		}
		// Section 3.2 belief term, summed over packages: +0.2 when
		// both colonies hold the same variant of a package, -0.4 for
		// incompatible variants of the same package, 0 otherwise.
		beliefTerm := 0.0
		if beliefOn {
			seen := map[string]bool{}
			var pkgs []string
			for pkg := range a.belief {
				seen[pkg] = true
				pkgs = append(pkgs, pkg)
			}
			for pkg := range b.belief {
				if !seen[pkg] {
					pkgs = append(pkgs, pkg)
				}
			}
			for _, pkg := range pkgs {
				ha, oka := a.belief[pkg]
				hb, okb := b.belief[pkg]
				if oka && okb {
					if ha.variant == hb.variant {
						beliefTerm += 0.2
					} else {
						beliefTerm -= 0.4
					}
				}
			}
		}
		if normOn {
			// R26 section 6.5: a normative variant IS a belief
			// variant for relations purposes — the same unweighted
			// term, summed over normative packages.
			seen := map[string]bool{}
			var pkgs []string
			for pkg := range a.norm {
				seen[pkg] = true
				pkgs = append(pkgs, pkg)
			}
			for pkg := range b.norm {
				if !seen[pkg] {
					pkgs = append(pkgs, pkg)
				}
			}
			for _, pkg := range pkgs {
				ha, oka := a.norm[pkg]
				hb, okb := b.norm[pkg]
				if oka && okb {
					if ha.variant == hb.variant {
						beliefTerm += 0.2
					} else {
						beliefTerm -= 0.4
					}
				}
			}
		}
		return clampf(0.8-1.6*diff-comp+kin+beliefTerm, -1, 1)
	}
	// civCandidates: sorted candidate list (civOn path only, PINS section 7).
	civCandidates := func() []candidate {
		var out []candidate
		for _, c := range colonies {
			if c.expired {
				continue
			}
			eff, okc := canLaunch(c)
			if !okc {
				continue
			}
			depart := math.Max(math.Max(c.mature, c.next), now)
			if ets := effTsFor(c); ets != nil && !(depart-c.arrived < *ets) {
				continue
			}
			for id, s := range sites {
				if alive[id] != nil || reserved[id] {
					continue
				}
				if siteK(id) == 0 {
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
				out = append(out, candidate{c.sys, id, depart, arrival, c, eff})
			}
		}
		sort.Slice(out, func(i, j int) bool {
			a, b := out[i], out[j]
			if math.Abs(a.depart-b.depart) >= 1e-9 {
				return a.depart < b.depart
			}
			if math.Abs(a.arrive-b.arrive) >= 1e-9 {
				return a.arrive < b.arrive
			}
			if a.from != b.from {
				return a.from < b.from
			}
			return a.to < b.to
		})
		return out
	}
	type civLaunchCtx struct {
		effP0   *float64
		legCost float64
	}
	var pendingCiv *civLaunchCtx
	initDaughter := func(nc, src *colony, effP0 *float64, tt, legDist float64) {
		nc.K = siteK(nc.sys)
		nc.frac = siteFrac(nc.sys)
		nc.edges = map[string]string{}
		nc.refusedTransfers = map[refKey]bool{}
		nc.refusedLaunches = map[string]bool{}
		nc.normRefusedLaunches = map[string]bool{}
		if !popFree && effP0 != nil {
			v := *effP0
			nc.pop = &v
		}
		nc.stocks[0] = capYearsEff(0) * popOr0(nc) * cfg.lsNeed
		nc.civLast = nc.arrived
		nc.drift = foundingDrift(src.drift, legDist, tt, driftRateEff, cfg.isoRef)
		nc.driftRef = origin
		nc.originID = src.originID
		nc.originVia = src.originVia
		nc.lineage = append(append([]string{}, src.lineage...), src.sys)
		if beliefOn {
			nc.belief = map[string]beliefHolding{}
			nc.beliefNext = map[string]float64{}
			nc.beliefForks = map[string]int{}
		}
		if normOn {
			nc.norm = map[string]normHolding{}
			nc.normNext = map[string]float64{}
			nc.normForks = map[string]int{}
		}
	}
	// R26 section 6.4 gate test, shared by every receive path: does
	// the receiving colony hold a normative package at or above the
	// gate threshold whose declaration forbids this item (a package
	// id for adoptions, a node id for tech transfers)?
	normForbids := func(tgt *colony, item string) bool {
		if !normOn {
			return false
		}
		for qpkg, qh := range tgt.norm {
			if qh.adherence >= cfg.thNormGate && normByID[qpkg].forbids[item] {
				return true
			}
		}
		return false
	}
	// ---- belief transmission machinery (design section 4, over the
	// R23 section 3.6 semantics): TRANSMIT at exactly c, RECEIVE at
	// arrival, ADOPT after the adoption lag if admission passes,
	// REJECTED if not. R25 extends section 3.6 admission with the
	// drift gates of section 3.4 case 3 and the section 4 transplant
	// ceiling. A rejected or refused (package, transmitter, receiver)
	// pair is terminal for that transmitter (section 3.6's recorded
	// pair rule, per package).
	var beliefSignals []beliefSignal
	beliefRejected := map[beliefKey]bool{}
	bestBeliefTransmit := func() *beliefOption {
		if !beliefOn || !beliefCarriers["transmission"] {
			return nil
		}
		var best *beliefOption
		for _, c := range colonies {
			if c.expired || len(c.belief) == 0 {
				continue
			}
			if !in.Branching && c.sys != origin {
				continue
			}
			pkgs := make([]string, 0, len(c.belief))
			for pkg := range c.belief {
				pkgs = append(pkgs, pkg)
			}
			sort.Strings(pkgs)
			for _, pkg := range pkgs {
				dep, ok := c.beliefNext[pkg]
				if !ok || dep < now {
					dep = now
				}
				dsts := make([]string, 0, len(alive))
				for sys := range alive {
					dsts = append(dsts, sys)
				}
				sort.Strings(dsts)
				for _, dstSys := range dsts {
					if dstSys == c.sys {
						continue
					}
					if beliefRejected[beliefKey{pkg, c.sys, dstSys}] {
						continue
					}
					if held, ok := alive[dstSys].belief[pkg]; ok && held.variant == c.belief[pkg].variant {
						continue
					}
					d := dist(sites[c.sys], sites[dstSys])
					if d < 1e-9 || d > in.MaxLeg+1e-9 {
						continue
					}
					arr := round(dep + round(d))
					if arr > in.End {
						continue
					}
					o := beliefOption{dep: dep, arr: arr, src: c.sys, dst: dstSys, pkg: pkg, col: c}
					if best == nil || o.dep < best.dep ||
						(o.dep == best.dep && (o.arr < best.arr ||
							(o.arr == best.arr && (o.src < best.src ||
								(o.src == best.src && (o.dst < best.dst ||
									(o.dst == best.dst && o.pkg < best.pkg))))))) {
						b := o
						best = &b
					}
				}
			}
		}
		return best
	}
	executeBeliefTransmit := func(o *beliefOption) {
		src := o.col
		src.beliefNext[o.pkg] = round(o.dep + in.Interval)
		holding := src.belief[o.pkg]
		emit(Event{Type: "TRANSMIT", From: o.src, To: o.dst, Depart: fptr(o.dep),
			Package: o.pkg, Variant: holding.variant, Kind: "belief"})
		beliefSignals = append(beliefSignals, beliefSignal{from: o.src, to: o.dst,
			depart: o.dep, arrive: o.arr, pkg: o.pkg, variant: holding.variant,
			issuer: holding.issuer, issuerDrift: holding.issuerDrift, sender: src})
		registerContact(o.src, o.dst, o.dep)
	}
	processBeliefReceive := func(sg beliefSignal, t float64) {
		frm, to, pkg := sg.from, sg.to, sg.pkg
		arr := sg.arrive
		emit(Event{Type: "RECEIVE", From: frm, To: to, Depart: fptr(sg.depart), Arrive: fptr(arr),
			Package: pkg, Variant: sg.variant, Kind: "belief"})
		registerContact(to, frm, t)
		tgt := alive[to]
		senderCol := sg.sender
		// Contact pull (section 3.1): a belief RECEIVE from a colony
		// of lower drift reduces the receiver's D, floor 0.
		if tgt != nil && senderCol.drift < tgt.drift {
			tgt.drift = round(math.Max(0, tgt.drift-cfg.contactPull))
		}
		rejected := func(gate string) {
			emit(Event{Type: "REJECTED", From: frm, To: to, Depart: fptr(sg.depart), Arrive: fptr(arr),
				Gate: gate, Package: pkg, Variant: sg.variant, Kind: "belief"})
			beliefRejected[beliefKey{pkg, frm, to}] = true
		}
		refused := func(reason, gate string) {
			// REFUSE is the colony's act (section 3.4 case 3), emitted
			// once per (package, sender, receiver) pair — the refusal
			// stands, as with case 2's once-per-pair rule; REJECTED is
			// the section 3.6 bookkeeping it rides alongside, recorded
			// per signal (signals already in flight are not recalled).
			if !beliefRejected[beliefKey{pkg, frm, to}] {
				emit(Event{Type: "REFUSE", Colony: to, Refused: "adoption", From: frm, At: fptr(t), Reason: reason})
			}
			rejected(gate)
		}
		if tgt == nil {
			rejected("no-receiver")
			return
		}
		if held, has := tgt.belief[pkg]; has {
			if held.variant == sg.variant {
				return // already holds this variant: RECEIVE only
			}
			// Section 3.4 case 3a: an incompatible variant is held. A
			// held variant is never displaced by broadcast (the
			// section 3.6 holding rule: adoption is for colonies
			// holding no variant of the package); past
			// belief_tolerance the colony actively refuses (REFUSE +
			// REJECTED), below it the broadcast is received and not
			// adopted.
			if math.Abs(tgt.drift-senderCol.drift) > cfg.thBeliefTol {
				refused("belief", "belief-incompatible")
			}
			return
		}
		// R26 section 6.4: a held normative package whose content
		// forbids this package refuses its adoption on stated
		// ethical grounds, ahead of the drift gates.
		if normForbids(tgt, pkg) {
			refused("normative", "normative-forbidden")
			return
		}
		// Section 4 transplant ceiling (gap to the variant's issuer),
		// then section 3.4 case 3b (gap to the sender).
		if math.Abs(tgt.drift-sg.issuerDrift) >= cfg.thRetention {
			refused("drift", "retention-ceiling")
			return
		}
		if math.Abs(tgt.drift-senderCol.drift) > cfg.thBeliefTol {
			refused("drift", "belief-tolerance")
			return
		}
		if capabilityU(in.Seed, to) >= receiverCap {
			rejected("receiver-capability")
			return
		}
		adopt := round(arr + in.Lag)
		emit(Event{Type: "ADOPT", From: frm, To: to, Depart: fptr(sg.depart), Arrive: fptr(arr),
			At: fptr(adopt), Package: pkg, Variant: sg.variant, Kind: "belief"})
		if tgt.belief == nil {
			tgt.belief = map[string]beliefHolding{}
		}
		if tgt.beliefNext == nil {
			tgt.beliefNext = map[string]float64{}
		}
		if tgt.beliefForks == nil {
			tgt.beliefForks = map[string]int{}
		}
		tgt.belief[pkg] = beliefHolding{variant: sg.variant, issuer: sg.issuer, issuerDrift: sg.issuerDrift}
		tgt.beliefNext[pkg] = adopt
		if _, ok := tgt.beliefForks[pkg]; !ok {
			tgt.beliefForks[pkg] = 0
		}
	}
	// ---- normative transmission machinery (R26 section 6): the
	// section 3.6 carrier semantics unchanged — same selection rule
	// (a holder of the same variant is never a target), same drift
	// gates, same capability admission — with the section 6.2
	// adherence state on top: adoption by transmission sets
	// a0 = codification; a reception by a same-variant holder (an
	// in-flight signal sent before the receiver adopted) steps the
	// receiver's adherence toward the sender's departure adherence
	// by adherence_contact_step, never overshooting. No draws are
	// added (section 7.2).
	var normSignals []normSignal
	normRejected := map[beliefKey]bool{}
	bestNormTransmit := func() *beliefOption {
		if !normOn || !normCarriers["transmission"] {
			return nil
		}
		var best *beliefOption
		for _, c := range colonies {
			if c.expired || len(c.norm) == 0 {
				continue
			}
			if !in.Branching && c.sys != origin {
				continue
			}
			pkgs := make([]string, 0, len(c.norm))
			for pkg := range c.norm {
				pkgs = append(pkgs, pkg)
			}
			sort.Strings(pkgs)
			for _, pkg := range pkgs {
				dep, ok := c.normNext[pkg]
				if !ok || dep < now {
					dep = now
				}
				dsts := make([]string, 0, len(alive))
				for sys := range alive {
					dsts = append(dsts, sys)
				}
				sort.Strings(dsts)
				for _, dstSys := range dsts {
					if dstSys == c.sys {
						continue
					}
					if normRejected[beliefKey{pkg, c.sys, dstSys}] {
						continue
					}
					if held, ok := alive[dstSys].norm[pkg]; ok && held.variant == c.norm[pkg].variant {
						continue
					}
					d := dist(sites[c.sys], sites[dstSys])
					if d < 1e-9 || d > in.MaxLeg+1e-9 {
						continue
					}
					arr := round(dep + round(d))
					if arr > in.End {
						continue
					}
					o := beliefOption{dep: dep, arr: arr, src: c.sys, dst: dstSys, pkg: pkg, col: c}
					if best == nil || o.dep < best.dep ||
						(o.dep == best.dep && (o.arr < best.arr ||
							(o.arr == best.arr && (o.src < best.src ||
								(o.src == best.src && (o.dst < best.dst ||
									(o.dst == best.dst && o.pkg < best.pkg))))))) {
						b := o
						best = &b
					}
				}
			}
		}
		return best
	}
	executeNormTransmit := func(o *beliefOption) {
		src := o.col
		src.normNext[o.pkg] = round(o.dep + in.Interval)
		holding := src.norm[o.pkg]
		emit(Event{Type: "TRANSMIT", From: o.src, To: o.dst, Depart: fptr(o.dep),
			Package: o.pkg, Variant: holding.variant, Kind: "normative"})
		normSignals = append(normSignals, normSignal{from: o.src, to: o.dst,
			depart: o.dep, arrive: o.arr, pkg: o.pkg, variant: holding.variant,
			issuer: holding.issuer, issuerDrift: holding.issuerDrift,
			senderAdherence: holding.adherence, sender: src})
		registerContact(o.src, o.dst, o.dep)
	}
	processNormReceive := func(sg normSignal, t float64) {
		frm, to, pkg := sg.from, sg.to, sg.pkg
		arr := sg.arrive
		emit(Event{Type: "RECEIVE", From: frm, To: to, Depart: fptr(sg.depart), Arrive: fptr(arr),
			Package: pkg, Variant: sg.variant, Kind: "normative"})
		registerContact(to, frm, t)
		tgt := alive[to]
		senderCol := sg.sender
		// Contact pull (section 3.1): a meme RECEIVE from a colony
		// of lower drift reduces the receiver's D, floor 0.
		if tgt != nil && senderCol.drift < tgt.drift {
			tgt.drift = round(math.Max(0, tgt.drift-cfg.contactPull))
		}
		rejected := func(gate string) {
			emit(Event{Type: "REJECTED", From: frm, To: to, Depart: fptr(sg.depart), Arrive: fptr(arr),
				Gate: gate, Package: pkg, Variant: sg.variant, Kind: "normative"})
			normRejected[beliefKey{pkg, frm, to}] = true
		}
		refused := func(reason, gate string) {
			if !normRejected[beliefKey{pkg, frm, to}] {
				emit(Event{Type: "REFUSE", Colony: to, Refused: "adoption", From: frm, At: fptr(t), Reason: reason})
			}
			rejected(gate)
		}
		if tgt == nil {
			rejected("no-receiver")
			return
		}
		if held, has := tgt.norm[pkg]; has {
			if held.variant == sg.variant {
				// Section 6.2 contact step: the sender's practice,
				// as embodied in the transmission at departure,
				// pulls the receiver's adherence toward it by one
				// step, never overshooting.
				delta := sg.senderAdherence - held.adherence
				if delta != 0 {
					step := math.Min(cfg.adherenceStep, math.Abs(delta))
					if delta > 0 {
						held.adherence = round(held.adherence + step)
					} else {
						held.adherence = round(held.adherence - step)
					}
					tgt.norm[pkg] = held
				}
				return
			}
			// Section 3.4 case 3a, as for belief.
			if math.Abs(tgt.drift-senderCol.drift) > cfg.thBeliefTol {
				refused("belief", "belief-incompatible")
			}
			return
		}
		// Section 6.4 forbids gate first (the receiver's own
		// commitments), then the section 4 ceiling and case 3b.
		if normForbids(tgt, pkg) {
			refused("normative", "normative-forbidden")
			return
		}
		if math.Abs(tgt.drift-sg.issuerDrift) >= cfg.thRetention {
			refused("drift", "retention-ceiling")
			return
		}
		if math.Abs(tgt.drift-senderCol.drift) > cfg.thBeliefTol {
			refused("drift", "belief-tolerance")
			return
		}
		if capabilityU(in.Seed, to) >= receiverCap {
			rejected("receiver-capability")
			return
		}
		adopt := round(arr + in.Lag)
		// Section 6.2: adoption by transmission sets initial
		// adherence a0 = codification. The ADOPT event gains the
		// adherence field (R26 carriers.json, section 6.2 delta).
		a0 := normByID[pkg].codification
		emit(Event{Type: "ADOPT", From: frm, To: to, Depart: fptr(sg.depart), Arrive: fptr(arr),
			At: fptr(adopt), Package: pkg, Variant: sg.variant, Kind: "normative",
			Adherence: fptr(a0)})
		if tgt.norm == nil {
			tgt.norm = map[string]normHolding{}
		}
		if tgt.normNext == nil {
			tgt.normNext = map[string]float64{}
		}
		if tgt.normForks == nil {
			tgt.normForks = map[string]int{}
		}
		tgt.norm[pkg] = normHolding{variant: sg.variant, issuer: sg.issuer, issuerDrift: sg.issuerDrift, adherence: a0}
		tgt.normNext[pkg] = adopt
		if _, ok := tgt.normForks[pkg]; !ok {
			tgt.normForks[pkg] = 0
		}
	}
	// ---- (3) CIV step ----
	civStep := func(t float64) {
		for _, c := range colonies {
			c.civProcessed = false
		}
		// (3a) rates, population advance, own stock update
		for _, c := range colonyOrder() {
			if c.expired || alive[c.sys] != c || c.arrived > t {
				continue
			}
			dt := t - c.civLast
			if dt < 0 {
				dt = 0
			}
			c.stepDt = dt
			if dt > 0 {
				// Coverage scratch is refreshed only on a real advance:
				// a zero-dt repeat step transfers nothing, and zeroing
				// the scratch there makes W4 fire a bump micro-step on
				// every repeat (Zeno churn). The last real step's
				// coverage remains the estimate.
				c.coverage = [3]float64{}
			}
			c.civProcessed = true
			prod, cons := civRates(c)
			c.ratesProd, c.ratesCons = prod, cons
			caps := civCaps(prod, cons)
			if c.pop != nil {
				P := *c.pop
				r := 0.0
				if growthRate != nil {
					r = *growthRate
				}
				switch {
				case c.declineCause != "":
					v := round(P * math.Exp(-declineDelta(c, P)*dt))
					c.pop = &v
				case P > 0 && P < c.K:
					v := round(c.K / (1 + (c.K/P-1)*math.Exp(-r*dt)))
					c.pop = &v
				case P > c.K:
					v := round(c.K + (P-c.K)*math.Exp(-r*dt))
					c.pop = &v
				}
			}
			for i := 0; i < 3; i++ {
				c.stocks[i] = clampf(round(c.stocks[i]+(prod[i]-cons[i])*dt), 0, caps[i])
			}
			c.civLast = t
		}
		// supplier selection helper (shared by (3c) and the (3d) cascade)
		distCache := map[*colony]map[string]float64{}
		bestFor := func(c *colony, ri int) string {
			dists, ok := distCache[c]
			if !ok {
				dists = routeDists(c.sys)
				distCache[c] = dists
			}
			best := ""
			bestD := math.Inf(1)
			for _, s2 := range colonyOrder() {
				if s2 == c || !s2.civProcessed || s2.expired {
					continue
				}
				if !(s2.ratesProd[ri] > s2.ratesCons[ri]) || s2.stocks[ri] <= 0 {
					continue
				}
				dd, ok := dists[s2.sys]
				if !ok {
					continue
				}
				if best == "" || dd < bestD || (dd == bestD && s2.sys < best) {
					best, bestD = s2.sys, dd
				}
			}
			return best
		}
		reselect := func(d *colony, ri int) {
			if !(d.ratesProd[ri] < d.ratesCons[ri]) {
				return
			}
			b := bestFor(d, ri)
			if b == "" {
				return
			}
			d.edges[resNames[ri]] = b
			emit(Event{Type: "DEPEND", Colony: d.sys, Supplier: b, Resource: resNames[ri], At: fptr(t)})
			registerContact(d.sys, b, t)
			if ri == 0 {
				d.supplierLossPending = false
			}
		}
		// (3b) import transfers, resources in fixed order
		for ri, rname := range resNames {
			supSet := map[string]bool{}
			for _, c := range colonies {
				if c.civProcessed {
					if sup, ok := c.edges[rname]; ok {
						supSet[sup] = true
					}
				}
			}
			sups := []string{}
			for sup := range supSet {
				sups = append(sups, sup)
			}
			sort.Strings(sups)
			for _, sup := range sups {
				sc := alive[sup]
				if sc == nil || !sc.civProcessed {
					continue
				}
				budget := 0.0
				budgetInit := false
				for _, d := range colonyOrder() {
					if !d.civProcessed || d.expired || d.edges[rname] != sup {
						continue
					}
					deficit := d.ratesCons[ri] - d.ratesProd[ri]
					if deficit <= 0 || d.stepDt <= 0 {
						continue
					}
					if !budgetInit {
						budget = math.Max(0, sc.ratesProd[ri]-sc.ratesCons[ri])*d.stepDt + sc.stocks[ri]
						budgetInit = true
					}
					cov := math.Min(deficit, budget/d.stepDt)
					if cov <= 0 {
						continue
					}
					amt := cov * d.stepDt
					dCaps := civCaps(d.ratesProd, d.ratesCons)
					sCaps := civCaps(sc.ratesProd, sc.ratesCons)
					d.stocks[ri] = clampf(round(d.stocks[ri]+amt), 0, dCaps[ri])
					sc.stocks[ri] = clampf(round(sc.stocks[ri]-amt), 0, sCaps[ri])
					budget -= amt
					d.coverage[ri] = cov
				}
			}
		}
		// (3c) dependency re-selection
		for _, c := range colonyOrder() {
			if !c.civProcessed || c.expired {
				continue
			}
			for ri, rname := range resNames {
				e, has := c.edges[rname]
				deficit := c.ratesProd[ri] < c.ratesCons[ri]
				switch {
				case has && alive[e] == nil:
					emit(Event{Type: "DEPEND_LOST", Colony: c.sys, Supplier: e, Resource: rname, At: fptr(t), Cause: "supplier-expired"})
					delete(c.edges, rname)
					if ri == 0 {
						c.supplierLossPending = true
					}
					if deficit {
						reselect(c, ri)
					}
				case has && !deficit:
					delete(c.edges, rname)
				case has && deficit:
					b := bestFor(c, ri)
					if b == "" {
						emit(Event{Type: "DEPEND_LOST", Colony: c.sys, Supplier: e, Resource: rname, At: fptr(t), Cause: "no-source"})
						delete(c.edges, rname)
					} else if b != e {
						c.edges[rname] = b
						emit(Event{Type: "DEPEND", Colony: c.sys, Supplier: b, Resource: rname, At: fptr(t)})
						registerContact(c.sys, b, t)
						if ri == 0 {
							c.supplierLossPending = false
						}
					}
				case !has && deficit:
					reselect(c, ri)
				}
			}
		}
		// (3d) decline evaluation, fixed-point
		for {
			progress := false
			for _, c := range colonyOrder() {
				if c.expired || alive[c.sys] != c || c.arrived > t || c.pop == nil {
					continue
				}
				netLS := c.ratesProd[0] + c.coverage[0] - c.ratesCons[0]
				if c.declineCause == "" {
					driver := ""
					_, hasEdge := c.edges[resNames[0]]
					switch {
					case c.supplierLossPending && !hasEdge && c.stocks[0] == 0 && netLS < 0:
						driver = "supplier-loss"
					case c.stocks[0] == 0 && netLS < 0:
						driver = "starvation"
					case *c.pop > cfg.overshootFac*c.K:
						driver = "overshoot"
					}
					if driver != "" {
						c.declineCause = driver
						emit(Event{Type: "DECLINE", Colony: c.sys, At: fptr(t), Cause: driver})
						progress = true
					}
				}
				if c.declineCause != "" {
					if *c.pop < cfg.pMin {
						cause, sys := c.declineCause, c.sys
						emit(Event{Type: "EXPIRE", Colony: sys, At: fptr(t), Cause: cause})
						expireColony(c)
						for _, d := range colonyOrder() {
							if d.expired || alive[d.sys] != d {
								continue
							}
							for ri, rname := range resNames {
								if d.edges[rname] != sys {
									continue
								}
								emit(Event{Type: "DEPEND_LOST", Colony: d.sys, Supplier: sys, Resource: rname, At: fptr(t), Cause: "supplier-expired"})
								delete(d.edges, rname)
								if ri == 0 {
									d.supplierLossPending = true
								}
								if d.civProcessed {
									reselect(d, ri)
								}
							}
						}
						progress = true
					} else {
						cleared := false
						switch c.declineCause {
						case "supplier-loss", "starvation":
							cleared = !(c.stocks[0] == 0 && netLS < 0)
						case "overshoot":
							cleared = *c.pop <= cfg.overshootFac*c.K
						}
						if cleared {
							c.declineCause = ""
							emit(Event{Type: "RECOVER", Colony: c.sys, At: fptr(t)})
						}
					}
				}
			}
			if !progress {
				break
			}
		}
		if regressionOn {
			// (3d-reg) R28 regression evaluation: sustainment, stock-grace debit, lapse, remnant rot
			isLapsable := func(c *colony, n string) bool {
				for held := range c.tech {
					if held == n {
						continue
					}
					for _, p := range nodeByID[held].Prereq {
						if p == n {
							return false
						}
					}
				}
				return true
			}
			basisFail := func(c *colony, n string) string {
				sp, ok := regSpecs[n]
				if !ok {
					return ""
				}
				switch sp.basis {
				case "population":
					if c.pop != nil && *c.pop < sp.minPop {
						return "population"
					}
				}
				return ""
			}
			hasAncestorFail := func(c *colony, n string) bool {
				var visit func(string) bool
				visit = func(cur string) bool {
					for _, p := range nodeByID[cur].Prereq {
						if c.tech[p] && (basisFail(c, p) != "" || visit(p)) {
							return true
						}
					}
					return false
				}
				return visit(n)
			}
			lapseNode := func(c *colony, n, cause string) {
				if !c.regActive {
					c.regActive = true
					c.regEpisodes++
					c.regFirstYr = fptr(t)
					c.regRecovYr = nil
					c.regPreSet = make(map[string]bool, len(c.tech))
					for k := range c.tech {
						c.regPreSet[k] = true
					}
				}
				delete(c.tech, n)
				if c.lapsed == nil {
					c.lapsed = map[string]bool{}
				}
				c.lapsed[n] = true
				c.regTotalLost++
				if len(c.lapsed) > c.regMaxDepth {
					c.regMaxDepth = len(c.lapsed)
				}
				rem := remnantsEnabled && c.pop != nil && *c.pop >= remnantMinPop
				if rem {
					if c.remnants == nil {
						c.remnants = map[string]bool{}
					}
					c.remnants[n] = true
				}
				emit(Event{Type: "TECH_LOST", Colony: c.sys, Node: n, At: fptr(t), Cause: cause, Remnant: &rem})
			}
			for _, c := range colonyOrder() {
				if c.expired || alive[c.sys] != c || c.arrived > t || !c.civProcessed || c.stepDt <= 0 {
					continue
				}
				if c.mature <= t && len(c.tech) > 0 {
					// 1) basis failures (dependents first)
					for {
						var direct []string
						var cascade []string
						for n := range c.tech {
							if !isLapsable(c, n) {
								continue
							}
							if basisFail(c, n) != "" {
								direct = append(direct, n)
							} else if hasAncestorFail(c, n) {
								cascade = append(cascade, n)
							}
						}
						pick := ""
						cause := ""
						cands := direct
						if len(cands) == 0 {
							cands = cascade
						}
						if len(cands) == 0 {
							break
						}
						for _, n := range cands {
							if pick == "" || regSpecs[n].upkeep > regSpecs[pick].upkeep ||
								(regSpecs[n].upkeep == regSpecs[pick].upkeep && n < pick) {
								pick = n
							}
						}
						if len(direct) > 0 {
							cause = basisFail(c, pick)
						} else {
							cause = "upkeep"
						}
						lapseNode(c, pick, cause)
					}
					// 2) upkeep deficit + industry stock grace
					sustRate := (*c.pop) * 0.05 * c.frac[2]
					upkeepTotal := 0.0
					for n := range c.tech {
						upkeepTotal += upkeepScale * regSpecs[n].upkeep
					}
					if upkeepTotal > sustRate+1e-12 {
						deficit := upkeepTotal - sustRate
						draw := deficit * c.stepDt
						if c.stocks[2] >= draw-1e-12 {
							c.stocks[2] = round(math.Max(0, c.stocks[2]-draw))
						} else {
							c.stocks[2] = 0
							for upkeepTotal > sustRate+1e-12 && len(c.tech) > 0 {
								pick := ""
								for n := range c.tech {
									if !isLapsable(c, n) {
										continue
									}
									if pick == "" || regSpecs[n].upkeep > regSpecs[pick].upkeep ||
										(regSpecs[n].upkeep == regSpecs[pick].upkeep && n < pick) {
										pick = n
									}
								}
								if pick == "" {
									break
								}
								lapseNode(c, pick, "upkeep")
								upkeepTotal -= upkeepScale * regSpecs[pick].upkeep
							}
						}
					}
				}
				// 3) remnant rot (P < remnant_min_population)
				if len(c.remnants) > 0 && c.pop != nil && *c.pop < remnantMinPop {
					rems := make([]string, 0, len(c.remnants))
					for n := range c.remnants {
						rems = append(rems, n)
					}
					sort.Strings(rems)
					for _, n := range rems {
						delete(c.remnants, n)
						emit(Event{Type: "REMNANT_LOST", Colony: c.sys, Node: n, At: fptr(t), Cause: "population"})
					}
				}
			}
		}
		if civFull {
			// (3e) drift accrual
			for _, c := range colonyOrder() {
				if c.expired || alive[c.sys] != c || c.arrived > t || !c.civProcessed || c.stepDt <= 0 {
					continue
				}
				iso := isolationOf(c)
				if len(c.edges) > 0 {
					iso *= 0.5
				}
				c.drift = clampf(round(c.drift+driftRateEff*iso*c.stepDt), 0, 1)
			}
			// (3f) relations relaxation
			keys := make([]pairKey, 0, len(pairs))
			for k := range pairs {
				keys = append(keys, k)
			}
			sort.Slice(keys, func(i, j int) bool {
				if keys[i].a != keys[j].a {
					return keys[i].a < keys[j].a
				}
				return keys[i].b < keys[j].b
			})
			for _, k := range keys {
				pr := pairs[k]
				ca, cb := alive[k.a], alive[k.b]
				if ca == nil || cb == nil {
					continue
				}
				dt := t - pr.lastT
				rstar := relationsTarget(ca, cb)
				pr.r = clampf(round(pr.r+clampf(rstar-pr.r, -cfg.relRate*dt, cfg.relRate*dt)), -1, 1)
				pr.lastT = t
			}
			// (3g) thresholds: BELIEF_FORK, then SCHISM, then SECEDE,
			// then REFUSE-flag clearing (design section 6 order).
			for _, c := range colonyOrder() {
				if c.expired || alive[c.sys] != c || c.arrived > t {
					continue
				}
				if beliefOn {
					pkgs := make([]string, 0, len(c.belief))
					for pkg := range c.belief {
						pkgs = append(pkgs, pkg)
					}
					sort.Strings(pkgs)
					for _, pkg := range pkgs {
						h := c.belief[pkg]
						if math.Abs(c.drift-h.issuerDrift) < cfg.thBeliefSchism {
							continue
						}
						fromVariant := h.variant
						issuerSys := h.issuer
						n := c.beliefForks[pkg] + 1
						if c.beliefForks == nil {
							c.beliefForks = map[string]int{}
						}
						c.beliefForks[pkg] = n
						toVariant := pkg + "@" + c.sys
						if n > 1 {
							toVariant += "#" + strconv.Itoa(n)
						}
						c.belief[pkg] = beliefHolding{variant: toVariant, issuer: c.sys, issuerDrift: c.drift}
						emit(Event{Type: "BELIEF_FORK", Colony: c.sys, Package: pkg,
							FromVariant: fromVariant, ToVariant: toVariant, At: fptr(t)})
						// A fork in a colony whose variant's issuing
						// colony still holds the parent variant fires
						// SCHISM with cause belief at the fork
						// (section 4); SCHISM fires once per colony
						// (section 3.3).
						if !c.schismed {
							if iss := alive[issuerSys]; iss != nil {
								if ih, ok := iss.belief[pkg]; ok && ih.variant == fromVariant {
									c.schismed = true
									c.schismCause = "belief"
									tt := t
									c.schismAt = &tt
									c.driftRef = c.sys
									dv := c.drift
									emit(Event{Type: "SCHISM", Colony: c.sys, At: fptr(t), Cause: "belief", Drift: fptr(dv)})
								}
							}
						}
					}
				}
				if normOn {
					// R26 section 6.3: a normative package forks
					// exactly as a belief package does, with one
					// addition — for codification > 0 the fork
					// records text_version, the identifier of the
					// codified text the fork revises (the parent
					// variant id). The forked holding keeps the
					// colony's adherence (section 6.2).
					pkgs := make([]string, 0, len(c.norm))
					for pkg := range c.norm {
						pkgs = append(pkgs, pkg)
					}
					sort.Strings(pkgs)
					for _, pkg := range pkgs {
						h := c.norm[pkg]
						if math.Abs(c.drift-h.issuerDrift) < cfg.thBeliefSchism {
							continue
						}
						fromVariant := h.variant
						issuerSys := h.issuer
						n := c.normForks[pkg] + 1
						if c.normForks == nil {
							c.normForks = map[string]int{}
						}
						c.normForks[pkg] = n
						toVariant := pkg + "@" + c.sys
						if n > 1 {
							toVariant += "#" + strconv.Itoa(n)
						}
						c.norm[pkg] = normHolding{variant: toVariant, issuer: c.sys,
							issuerDrift: c.drift, adherence: h.adherence}
						fev := Event{Type: "BELIEF_FORK", Colony: c.sys, Package: pkg,
							FromVariant: fromVariant, ToVariant: toVariant, At: fptr(t)}
						if normByID[pkg].codification > 0 {
							fev.TextVersion = fromVariant
						}
						emit(fev)
						if !c.schismed {
							if iss := alive[issuerSys]; iss != nil {
								if ih, ok := iss.norm[pkg]; ok && ih.variant == fromVariant {
									c.schismed = true
									c.schismCause = "belief"
									tt := t
									c.schismAt = &tt
									c.driftRef = c.sys
									dv := c.drift
									emit(Event{Type: "SCHISM", Colony: c.sys, At: fptr(t), Cause: "belief", Drift: fptr(dv)})
								}
							}
						}
					}
				}
				if !c.schismed && c.drift >= cfg.thSchism {
					c.schismed = true
					c.schismCause = "drift"
					tt := t
					c.schismAt = &tt
					c.driftRef = c.sys
					dv := c.drift
					emit(Event{Type: "SCHISM", Colony: c.sys, At: fptr(t), Cause: "drift", Drift: fptr(dv)})
				}
				if !c.seceded {
					driftOK := c.drift >= cfg.thSecede
					relOK := false
					if c.sys != origin && alive[origin] != nil {
						if pr, ok := pairs[pairOf(c.sys, origin)]; ok && pr.r <= cfg.thSecedeRel {
							relOK = true
						}
					}
					cause := ""
					if driftOK || relOK {
						// Section 3.3 precedence: a belief schism
						// crossed strictly earlier takes the cause
						// (the secession is its escalation); same-step
						// ties break in the order drift, relations,
						// belief.
						switch {
						case c.schismCause == "belief" && c.schismAt != nil && *c.schismAt < t:
							cause = "belief"
						case driftOK:
							cause = "drift"
						case relOK:
							cause = "relations"
						}
					}
					if cause != "" {
						c.seceded = true
						c.originID = c.sys
						c.originVia = "secession"
						c.driftRef = c.sys
						emit(Event{Type: "SECEDE", Colony: c.sys, NewOrigin: c.sys, At: fptr(t), Cause: cause})
					}
				}
				if len(c.refusedLaunches) > 0 {
					pr, ok := pairs[pairOf(c.sys, origin)]
					if !ok || alive[origin] == nil || pr.r > cfg.thRefLaunch {
						c.refusedLaunches = map[string]bool{}
					}
				}
			}
		}
	}
	// civ research multiplier (PINS section 2, step 4)
	civMult := func(c *colony) float64 {
		if c.declineCause != "" {
			return 0.5
		}
		if c.civProcessed {
			lsBal := c.ratesProd[0] + c.coverage[0] - c.ratesCons[0]
			if lsBal >= 0 && c.ratesProd[1] >= 0 && c.ratesProd[2] >= 0 &&
				(c.pop == nil || *c.pop >= 0.75*c.K) {
				return 1.25
			}
		}
		return 1.0
	}
	// civ step-time wakes W1-W6 (PINS section 5)
	civWakeTimes := func() []float64 {
		var wakes []float64
		add := func(w float64) {
			w = round(w)
			if w <= now {
				// Crossing rounds to the current ledger time (round6
				// knife-edge, e.g. P landing a hair above p_min at a W3
				// wake): fire one 6dp quantum later so the crossing is
				// actually stepped over instead of deadlocking.
				w = round(now + 1e-6)
			}
			if now < w && w <= in.End {
				wakes = append(wakes, w)
			}
		}
		var candCache []candidate
		candDone := false
		for _, c := range colonies {
			if c.expired || alive[c.sys] != c || c.arrived > now {
				continue
			}
			prod, cons := civRates(c)
			// W1 gate crossing
			if c.pop != nil && c.declineCause == "" && growthRate != nil && *growthRate > 0 &&
				c.K > 0 && *c.pop < cfg.launchFraction*c.K && *c.pop > 0 {
				add(c.civLast + (1 / *growthRate)*math.Log(c.K / *c.pop - 1))
			}
			// W2 stock sufficiency
			if !candDone {
				candCache = civCandidates()
				candDone = true
			}
			{
				cheapest := math.Inf(1)
				n := 0
				for _, x := range candCache {
					if x.src == c {
						n++
						if lc := legCost(x.from, x.to); lc < cheapest {
							cheapest = lc
						}
					}
				}
				if n > 0 {
					needP := c.stocks[1] < cheapest
					needI := c.stocks[2] < cfg.kitCost
					gateOK := c.pop == nil ||
						(*c.pop >= cfg.launchFraction*c.K && effP0Of(c) >= cfg.pMin)
					if (needP || needI) && gateOK && !(needP && prod[1] <= 0) && !(needI && prod[2] <= 0) {
						w := math.Inf(-1)
						if needP {
							w = math.Max(w, c.civLast+(cheapest-c.stocks[1])/prod[1])
						}
						if needI {
							w = math.Max(w, c.civLast+(cfg.kitCost-c.stocks[2])/prod[2])
						}
						add(w)
					}
				}
			}
			// W3 decline crossing
			if c.declineCause != "" && c.pop != nil && *c.pop >= cfg.pMin {
				if delta := declineDelta(c, *c.pop); delta > 0 {
					add(c.civLast + math.Log(*c.pop/cfg.pMin)/delta)
				}
			}
			// W4 LS exhaustion
			if c.declineCause == "" && c.pop != nil {
				net := prod[0] + c.coverage[0] - cons[0]
				if net < 0 && c.stocks[0] > 0 {
					add(c.civLast + c.stocks[0]/math.Abs(net))
				}
			}
			if civFull {
				// W5 drift thresholds
				iso := isolationOf(c)
				if len(c.edges) > 0 {
					iso *= 0.5
				}
				a := driftRateEff * iso
				if a > 0 {
					w := math.Inf(1)
					if !c.schismed && c.drift < cfg.thSchism {
						w = math.Min(w, c.civLast+(cfg.thSchism-c.drift)/a)
					}
					if !c.seceded && c.drift < cfg.thSecede {
						w = math.Min(w, c.civLast+(cfg.thSecede-c.drift)/a)
					}
					if !math.IsInf(w, 1) {
						add(w)
					}
				}
				// W7 belief fork crossings (design section 4): the
				// next time a held variant's issuer gap reaches
				// belief_schism.
				if beliefOn {
					pkgs := make([]string, 0, len(c.belief))
					for pkg := range c.belief {
						pkgs = append(pkgs, pkg)
					}
					sort.Strings(pkgs)
					for _, pkg := range pkgs {
						h := c.belief[pkg]
						if math.Abs(c.drift-h.issuerDrift) >= cfg.thBeliefSchism {
							add(c.civLast + 0.0)
						} else if a > 0 && c.drift < h.issuerDrift+cfg.thBeliefSchism {
							add(c.civLast + (h.issuerDrift+cfg.thBeliefSchism-c.drift)/a)
						}
					}
				}
				// W7 for normative holdings (R26 section 6.3):
				// same crossing, same wake.
				if normOn {
					pkgs := make([]string, 0, len(c.norm))
					for pkg := range c.norm {
						pkgs = append(pkgs, pkg)
					}
					sort.Strings(pkgs)
					for _, pkg := range pkgs {
						h := c.norm[pkg]
						if math.Abs(c.drift-h.issuerDrift) >= cfg.thBeliefSchism {
							add(c.civLast + 0.0)
						} else if a > 0 && c.drift < h.issuerDrift+cfg.thBeliefSchism {
							add(c.civLast + (h.issuerDrift+cfg.thBeliefSchism-c.drift)/a)
						}
					}
				}
				// W6 relations secession
				if !c.seceded && c.sys != origin && alive[origin] != nil {
					if pr, ok := pairs[pairOf(c.sys, origin)]; ok && pr.r > cfg.thSecedeRel {
						if relationsTarget(c, alive[origin]) < cfg.thSecedeRel {
							add(c.civLast + (pr.r-cfg.thSecedeRel)/cfg.relRate)
						}
					}
				}
			}
		}
		return wakes
	}
	voidSched := func(ss *schedState) {
		warnings = append(warnings, fmt.Sprintf("SCHEDULED_VOID %s year=%.6f scope=%s", ss.e.Node, ss.e.Year, ss.e.Scope))
		ss.done = true
	}
	applySched := func(ss *schedState, t float64) {
		node := ss.e.Node
		switch {
		case ss.e.Scope == "origin":
			c := alive[origin]
			if c == nil {
				voidSched(ss)
				return
			}
			if t < c.mature {
				return // deferred
			}
			if c.tech[node] {
				ss.done = true
				return
			}
			if excluded(c, node) {
				voidSched(ss)
				return
			}
			gainNode(c, node, "scheduled", t)
			ss.done = true
		case ss.e.Scope == "all-mature":
			for _, c := range colonyOrder() {
				if c.arrived > ss.e.Year || c.mature > ss.e.Year {
					continue
				}
				if in.Ts != nil && c.arrived+*in.Ts <= ss.e.Year {
					continue
				}
				if c.expired || c.tech[node] || excluded(c, node) {
					continue
				}
				gainNode(c, node, "scheduled", t)
			}
			ss.done = true
		default: // colony:<id>
			id := strings.TrimPrefix(ss.e.Scope, "colony:")
			c := alive[id]
			if c != nil {
				if t < c.mature {
					return // deferred
				}
				if c.tech[node] {
					ss.done = true
					return
				}
				if excluded(c, node) {
					voidSched(ss)
					return
				}
				gainNode(c, node, "scheduled", t)
				ss.done = true
				return
			}
			ever := false
			for _, cc := range colonies {
				if cc.sys == id {
					ever = true
					break
				}
			}
			if ever {
				voidSched(ss) // target colony expired
			} // else not yet settled: deferred
		}
	}
	executeLaunch := func(best *candidate) {
		src := best.src
		eff := best.eff
		src.next = round(best.depart + in.Interval)
		if civOn && pendingCiv != nil {
			src.stocks[1] = round(src.stocks[1] - pendingCiv.legCost)
			src.stocks[2] = round(src.stocks[2] - cfg.kitCost)
			if src.pop != nil && pendingCiv.effP0 != nil {
				v := round(*src.pop - *pendingCiv.effP0)
				src.pop = &v
			}
			src.lastLaunch = &lastLaunch{to: best.to, depart: best.depart}
		}
		d := dist(sites[best.from], sites[best.to])
		ttRaw, crew, hasCrew := travelTime(d, prof, eff.effCruise, in.Speed)
		tt := round(ttRaw)
		ctoggles := toggles
		if techOn {
			ctoggles = src.tech
		}
		outcome := outSettle
		if prof.DecelMode == "none-flyby" && !beamSailDelivery(pay, ctoggles) {
			outcome = outFlyby
		}
		if eff.lambdaBase > 0 {
			lam := eff.lambdaBase * eff.lambdaMult
			if pay.ID == "generation" && prof.ID != "one-g-flip" && prof.ID != "legacy-ftl" &&
				!ctoggles["artificial-gravity"] && tt > 10 {
				lam *= 2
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
			if civFull && src.originID != origin {
				ev.Origin = src.originID
				if src.originVia == "secession" {
					ev.Via = "secession"
				}
			}
			if beliefOn && beliefCarriers["carriage"] && len(src.belief) > 0 {
				// Ship-borne belief carriage (design section 4 via
				// the R23 section 3.6 carriage record): the SETTLE
				// event names the carried variant of each package.
				bm := map[string]string{}
				for pkg, h := range src.belief {
					bm[pkg] = h.variant
				}
				ev.Belief = bm
			}
			if normOn && normCarriers["carriage"] && len(src.norm) > 0 {
				// Ship-borne normative carriage (R26 section 6.2):
				// the SETTLE event names the carried variant of
				// each normative package.
				nm := map[string]string{}
				for pkg, h := range src.norm {
					nm[pkg] = h.variant
				}
				ev.Normative = nm
			}
			if hasCrew {
				ev.CrewTime = fptr(round(crew))
			}
			emit(ev)
			gen := lastGen[best.to] + 1
			if !everSettled[best.to] && best.to != origin {
				gen = 1
			}
			lastGen[best.to] = gen
			nc := &colony{sys: best.to, parent: best.from, arrived: best.arrive, mature: mat, next: mat, gen: gen,
				tech: map[string]bool{}, latent: map[string]bool{}, latentFrom: map[string]*colony{}}
			if techOn {
				for id := range src.tech {
					nc.tech[id] = true
				}
			}
			colonies = append(colonies, nc)
			alive[best.to] = nc
			everSettled[best.to] = true
			if adjacency[best.from] == nil {
				adjacency[best.from] = map[string]bool{}
			}
			if adjacency[best.to] == nil {
				adjacency[best.to] = map[string]bool{}
			}
			adjacency[best.from][best.to] = true
			adjacency[best.to][best.from] = true
			if civOn && pendingCiv != nil {
				initDaughter(nc, src, pendingCiv.effP0, tt, d)
				registerContact(src.sys, nc.sys, now)
				if beliefOn && beliefCarriers["carriage"] {
					// The carried holdings move with the ship: variant
					// and issuer (with its drift stamp) are preserved;
					// the daughter becomes a transmission source at
					// its maturation time.
					for pkg, h := range src.belief {
						nc.belief[pkg] = h
						nc.beliefNext[pkg] = mat
						if _, ok := nc.beliefForks[pkg]; !ok {
							nc.beliefForks[pkg] = 0
						}
					}
				}
				if normOn && normCarriers["carriage"] {
					// The carried holdings move with the ship,
					// adherence included (R26 section 6.2: the
					// daughter inherits the launcher's adherence at
					// departure).
					for pkg, h := range src.norm {
						nc.norm[pkg] = h
						nc.normNext[pkg] = mat
						if _, ok := nc.normForks[pkg]; !ok {
							nc.normForks[pkg] = 0
						}
					}
				}
			}
			if techOn {
				ids := make([]string, 0, len(nc.tech))
				for id := range nc.tech {
					ids = append(ids, id)
				}
				sort.Strings(ids)
				for _, id := range ids {
					emit(Event{Type: "TECH_UNLOCK", Colony: nc.sys, Node: id, Cause: "inheritance", At: fptr(best.arrive)})
				}
			}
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
	// ---- step loop (README section 10.5 processing order) ----
	// Force-advance bookkeeping (PINS section 5): if an iteration at
	// t == now changes nothing, later step-time candidates must be > now.
	forceAdvance := false
	signature := func() string {
		done := 0
		for _, ss := range scheds {
			if ss.done {
				done++
			}
		}
		acc := 0.0
		for _, c := range colonies {
			acc += c.accrued + c.next
		}
		return fmt.Sprintf("%d|%d|%d|%d|%d|%d|%.6f", len(events), len(colonies), len(pending), len(transfers), done, len(alive), acc)
	}
	for iter := 0; iter < 1000000; iter++ {
		sigBefore := signature()
		nowBefore := now
		// next step time: min(next happening, next launch, next future scheduled year)
		t := math.Inf(1)
		consider := func(x float64) {
			if forceAdvance {
				if x > now && x < t {
					t = x
				}
			} else if x < t {
				t = x
			}
		}
		for _, s := range pending {
			consider(s.arrive)
		}
		for _, tr := range transfers {
			consider(tr.arrive)
		}
		if in.Ts != nil || civOn {
			for _, c := range colonies {
				if c.expired {
					continue
				}
				ets := effTsFor(c)
				if ets == nil {
					continue
				}
				if et := c.arrived + *ets; et <= in.End {
					consider(et)
				}
			}
		}
		best := bestLaunch()
		if best != nil {
			consider(best.depart)
		}
		for _, ss := range scheds {
			if !ss.done && ss.e.Year > now && ss.e.Year <= in.End {
				consider(ss.e.Year)
			}
		}
		if civOn {
			for _, c := range colonies {
				if !c.expired && c.arrived > now {
					consider(c.arrived)
				}
			}
			for _, cand := range civCandidates() {
				consider(cand.depart)
			}
			for _, w := range civWakeTimes() {
				consider(w)
			}
			if beliefOn {
				for _, sg := range beliefSignals {
					consider(sg.arrive)
				}
				if bt := bestBeliefTransmit(); bt != nil {
					consider(bt.dep)
				}
			}
			if normOn {
				for _, sg := range normSignals {
					consider(sg.arrive)
				}
				if nt := bestNormTransmit(); nt != nil {
					consider(nt.dep)
				}
			}
		}
		if math.IsInf(t, 1) {
			break
		}
		if t > now {
			now = t
		}
		// (1) arrivals: ship releases + belief RECEIVE + TECH_RECEIVE,
		// (from, to, node) order with ship < signal < transfer on ties
		// (signals carry node ""), as R23 section 10.5 step (1).
		type arrival struct {
			from, to, node string
			shipIdx        int
			trIdx          int
			sigIdx         int
			normIdx        int
			isShip         bool
			isSig          bool
			isNormSig      bool
		}
		var arrs []arrival
		for i, s := range pending {
			if s.arrive <= t {
				arrs = append(arrs, arrival{from: s.from, to: s.to, shipIdx: i, isShip: true})
			}
		}
		for i, sg := range beliefSignals {
			if sg.arrive <= t {
				arrs = append(arrs, arrival{from: sg.from, to: sg.to, sigIdx: i, isSig: true})
			}
		}
		for i, sg := range normSignals {
			if sg.arrive <= t {
				arrs = append(arrs, arrival{from: sg.from, to: sg.to, normIdx: i, isNormSig: true})
			}
		}
		for i, tr := range transfers {
			if tr.arrive <= t {
				arrs = append(arrs, arrival{from: tr.from, to: tr.to, node: tr.node, trIdx: i})
			}
		}
		rankOf := func(a arrival) int {
			if a.isShip {
				return 0
			}
			if a.isSig {
				return 1
			}
			if a.isNormSig {
				return 2
			}
			return 3
		}
		idxOf := func(a arrival) int {
			if a.isShip {
				return a.shipIdx
			}
			if a.isSig {
				return a.sigIdx
			}
			if a.isNormSig {
				return a.normIdx
			}
			return a.trIdx
		}
		sort.Slice(arrs, func(i, j int) bool {
			a, b := arrs[i], arrs[j]
			if a.from != b.from {
				return a.from < b.from
			}
			if a.to != b.to {
				return a.to < b.to
			}
			if a.node != b.node {
				return a.node < b.node
			}
			if rankOf(a) != rankOf(b) {
				return rankOf(a) < rankOf(b)
			}
			return idxOf(a) < idxOf(b)
		})
		usedShip := map[int]bool{}
		usedTr := map[int]bool{}
		usedSig := map[int]bool{}
		usedNormSig := map[int]bool{}
		for _, a := range arrs {
			if a.isShip {
				usedShip[a.shipIdx] = true
				delete(reserved, a.to)
			} else if a.isSig {
				usedSig[a.sigIdx] = true
				processBeliefReceive(beliefSignals[a.sigIdx], t)
			} else if a.isNormSig {
				usedNormSig[a.normIdx] = true
				processNormReceive(normSignals[a.normIdx], t)
			} else {
				usedTr[a.trIdx] = true
				tgt := alive[a.to]
				if tgt == nil {
					continue
				}
				refused := false
				// R26 section 6.4: a held normative package whose
				// content forbids this node refuses its transfer
				// on stated ethical grounds — a content refusal,
				// evaluated ahead of the relations band, with the
				// same once-per-(node, sender) standing.
				if normForbids(tgt, a.node) {
					key := refKey{a.node, a.from}
					if tgt.refusedTransfers == nil {
						tgt.refusedTransfers = map[refKey]bool{}
					}
					if !tgt.refusedTransfers[key] {
						emit(Event{Type: "REFUSE", Colony: a.to, Refused: "transfer", From: a.from, At: fptr(t), Reason: "normative"})
						tgt.refusedTransfers[key] = true
					}
					refused = true
				}
				if !refused && civFull {
					if pr, ok := pairs[pairOf(a.to, a.from)]; ok && pr.r <= cfg.thRefTrans {
						key := refKey{a.node, a.from}
						if tgt.refusedTransfers == nil {
							tgt.refusedTransfers = map[refKey]bool{}
						}
						if !tgt.refusedTransfers[key] {
							emit(Event{Type: "REFUSE", Colony: a.to, Refused: "transfer", From: a.from, At: fptr(t), Reason: "relations"})
							tgt.refusedTransfers[key] = true
						}
						refused = true
					}
				}
				if refused {
					continue
				}
				emit(Event{Type: "TECH_RECEIVE", From: a.from, To: a.to, Node: a.node, Arrive: fptr(t)})
				registerContact(a.to, a.from, t)
				if !tgt.tech[a.node] {
					tgt.latent[a.node] = true
					if tgt.latentFrom == nil {
						tgt.latentFrom = map[string]*colony{}
					}
					tgt.latentFrom[a.node] = transfers[a.trIdx].sender
				}
			}
		}
		if len(usedShip) > 0 {
			var keep []ship
			for i, s := range pending {
				if !usedShip[i] {
					keep = append(keep, s)
				}
			}
			pending = keep
		}
		if len(usedTr) > 0 {
			var keep []transfer
			for i, tr := range transfers {
				if !usedTr[i] {
					keep = append(keep, tr)
				}
			}
			transfers = keep
		}
		if len(usedSig) > 0 {
			var keep []beliefSignal
			for i, sg := range beliefSignals {
				if !usedSig[i] {
					keep = append(keep, sg)
				}
			}
			beliefSignals = keep
		}
		if len(usedNormSig) > 0 {
			var keep []normSignal
			for i, sg := range normSignals {
				if !usedNormSig[i] {
					keep = append(keep, sg)
				}
			}
			normSignals = keep
		}
		// (1b) latent re-check
		if techOn {
			for changed := true; changed; {
				changed = false
				for _, c := range colonyOrder() {
					if c.expired || t < c.mature {
						continue
					}
					nodes := make([]string, 0, len(c.latent))
					for id := range c.latent {
						nodes = append(nodes, id)
					}
					sort.Strings(nodes)
					for _, node := range nodes {
						if c.tech[node] {
							delete(c.latent, node)
							continue
						}
						nd := nodeByID[node]
						if !tiersEnabled[nd.Tier] || excluded(c, node) {
							continue
						}
						okp := true
						for _, p := range nd.Prereq {
							if !(c.tech[p] || (regressionOn && c.remnants != nil && c.remnants[node] && c.remnants[p])) {
								okp = false
								break
							}
						}
						if !okp {
							continue
						}
						var sender *colony
						if civFull {
							sender = c.latentFrom[node]
							if sender != nil && math.Abs(c.drift-sender.drift) > cfg.thDiffusion {
								continue
							}
						}
						if gainNode(c, node, "transfer", t) {
							changed = true
							if civFull && sender != nil && sender.drift < c.drift {
								c.drift = round(math.Max(0, c.drift-cfg.contactPull))
							}
						}
					}
				}
			}
		}
		// (2) EXPIRE
		if in.Ts != nil || civOn {
			for _, c := range colonyOrder() {
				if c.expired {
					continue
				}
				ets := effTsFor(c)
				if ets == nil {
					continue
				}
				et := c.arrived + *ets
				if et <= t && et <= in.End {
					expireColony(c)
					ev := Event{Type: "EXPIRE", Colony: c.sys, At: fptr(et)}
					if civOn {
						ev.Cause = "lifetime"
					}
					emit(ev)
				}
			}
		}
		// (3) CIV step
		if civOn {
			civStep(t)
		}
		// (3) accrual + emergent unlocks
		if techOn && emergentOn {
			for _, c := range colonyOrder() {
				if c.expired || t < c.mature {
					continue
				}
				base := c.mature
				if c.accrLast != nil {
					base = *c.accrLast
				}
				if t > base {
					rate := accrualRate
					if civOn {
						rate *= civMult(c)
					}
					c.accrued += rate * (t - base)
				}
				lt := t
				c.accrLast = &lt
				if tgt := pickTarget(c); tgt != "" && c.accrued >= effCost(c, tgt) {
					c.accrued = 0
					gainNode(c, tgt, "emergent", t)
				}
			}
		}
		// (4) scheduled unlocks due
		if techOn && schedOn {
			for _, ss := range scheds {
				if !ss.done && ss.e.Year <= t {
					applySched(ss, t)
				}
			}
		}
		// (5) launch selection
		if civOn {
			for _, cand := range civCandidates() {
				if cand.depart > t {
					continue
				}
				L := cand.src
				if civFull && !in.Branching && L.sys != origin && L.originID == origin {
					if pr, ok := pairs[pairOf(L.sys, origin)]; ok && pr.r <= cfg.thRefLaunch {
						if L.refusedLaunches == nil {
							L.refusedLaunches = map[string]bool{}
						}
						if !L.refusedLaunches[cand.to] {
							emit(Event{Type: "REFUSE", Colony: L.sys, Refused: "launch", From: origin, At: fptr(t), Reason: "relations"})
							L.refusedLaunches[cand.to] = true
						}
						continue
					}
				}
				// R26 section 6.4 planetary-protection gate: a
				// colony holding a protection package at or above
				// the gate threshold will not launch a seed
				// delivery (this engine's panspermia delivery
				// class) to a biosphere the package protects. The
				// REFUSE is the colony's own act (from = the
				// colony itself), recorded once per destination
				// while the gate binds; the marker clears when the
				// gate no longer applies to that destination.
				if normOn && in.Payload == "seed" && len(L.norm) > 0 {
					gated := false
					for qpkg, qh := range L.norm {
						if qh.adherence >= cfg.thNormGate && normByID[qpkg].protects[cand.to] {
							gated = true
							break
						}
					}
					if L.normRefusedLaunches == nil {
						L.normRefusedLaunches = map[string]bool{}
					}
					if gated {
						if !L.normRefusedLaunches[cand.to] {
							emit(Event{Type: "REFUSE", Colony: L.sys, Refused: "launch", From: L.sys, At: fptr(t), Reason: "normative"})
							L.normRefusedLaunches[cand.to] = true
						}
						continue
					}
					delete(L.normRefusedLaunches, cand.to)
				}
				if L.pop != nil && *L.pop < cfg.launchFraction*L.K {
					continue
				}
				var effP0 *float64
				if L.pop != nil {
					v := effP0Of(L)
					if v < cfg.pMin {
						continue
					}
					effP0 = &v
				}
				lc := legCost(cand.from, cand.to)
				if L.stocks[1] < lc || L.stocks[2] < cfg.kitCost {
					continue
				}
				pendingCiv = &civLaunchCtx{effP0: effP0, legCost: lc}
				cc := cand
				executeLaunch(&cc)
				pendingCiv = nil
				break
			}
		} else {
			best = bestLaunch()
			if best != nil && best.depart <= t {
				executeLaunch(best)
			}
		}
		// (6b) belief transmission departure (section 4): one
		// transmission per step, at the end of launch selection.
		if beliefOn {
			if bt := bestBeliefTransmit(); bt != nil && bt.dep <= t {
				executeBeliefTransmit(bt)
			}
		}
		if normOn {
			if nt := bestNormTransmit(); nt != nil && nt.dep <= t {
				executeNormTransmit(nt)
			}
		}
		if signature() != sigBefore || now != nowBefore {
			forceAdvance = false
		} else {
			forceAdvance = true
		}
	}
	// ---- output ----
	if globalEff.legacyMode && !techOn && !civOn {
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
	if civOn {
		// ---- R25 civ output (PINS section 8) ----
		cout := ResultCiv{Schema: "public.world-systems.expansion.r25.v1", Branching: in.Branching,
			Events: events, Warnings: warnings, Dependencies: []Dep{}}
		if cout.Events == nil {
			cout.Events = []Event{}
		}
		ordered := colonyOrder()
		maturedSys := map[string]bool{}
		mkStocks := func(c *colony) Stocks {
			return Stocks{LS: c.stocks[0], Prop: c.stocks[1], Ind: c.stocks[2]}
		}
		if techOn {
			cols := []ColonyCivTech{}
			for _, c := range ordered {
				ids := make([]string, 0, len(c.tech))
				for id := range c.tech {
					ids = append(ids, id)
				}
				sort.Strings(ids)
				cc := ColonyCivTech{ID: c.sys, Parent: c.parent, Arrived: c.arrived, Mature: c.mature,
					Generation: c.gen, TechUnlocked: ids, ResearchAccrued: round(c.accrued),
					Population: c.pop, Capacity: c.K, Stocks: mkStocks(c)}
				if regressionOn {
					rems := []string{}
					for r := range c.remnants {
						rems = append(rems, r)
					}
					sort.Strings(rems)
					laps := []string{}
					for l := range c.lapsed {
						laps = append(laps, l)
					}
					sort.Strings(laps)
					cc.TechRemnants = &rems
					cc.TechLapsed = &laps
					cc.Regression = &RegressionSummary{
						Episodes:       c.regEpisodes,
						FirstLapseYear: c.regFirstYr,
						MaxDepth:       c.regMaxDepth,
						TotalLost:      c.regTotalLost,
						RecoveredYear:  c.regRecovYr,
					}
				}
				if civFull {
					dv := c.drift
					cc.Drift, cc.DriftRef, cc.OriginID = &dv, c.driftRef, c.originID
				}
				if beliefOn {
					bm := BeliefMap{}
					for pkg, h := range c.belief {
						bm[pkg] = BeliefOut{Variant: h.variant, Issuer: h.issuer, IssuerDrift: h.issuerDrift}
					}
					cc.Belief = &bm
				}
				if normOn {
					nm := NormMap{}
					for pkg, h := range c.norm {
						nm[pkg] = NormOut{Variant: h.variant, Issuer: h.issuer, IssuerDrift: h.issuerDrift, Adherence: h.adherence}
					}
					cc.Normative = &nm
				}
				cols = append(cols, cc)
				if c.sys != origin && c.mature <= in.End {
					maturedSys[c.sys] = true
				}
			}
			cout.Colonies = cols
		} else {
			cols := []ColonyCiv{}
			for _, c := range ordered {
				cc := ColonyCiv{ID: c.sys, Parent: c.parent, Arrived: c.arrived, Mature: c.mature,
					Generation: c.gen, Population: c.pop, Capacity: c.K, Stocks: mkStocks(c)}
				if civFull {
					dv := c.drift
					cc.Drift, cc.DriftRef, cc.OriginID = &dv, c.driftRef, c.originID
				}
				if beliefOn {
					bm := BeliefMap{}
					for pkg, h := range c.belief {
						bm[pkg] = BeliefOut{Variant: h.variant, Issuer: h.issuer, IssuerDrift: h.issuerDrift}
					}
					cc.Belief = &bm
				}
				if normOn {
					nm := NormMap{}
					for pkg, h := range c.norm {
						nm[pkg] = NormOut{Variant: h.variant, Issuer: h.issuer, IssuerDrift: h.issuerDrift, Adherence: h.adherence}
					}
					cc.Normative = &nm
				}
				cols = append(cols, cc)
				if c.sys != origin && c.mature <= in.End {
					maturedSys[c.sys] = true
				}
			}
			cout.Colonies = cols
		}
		for _, c := range alive {
			for rname, sup := range c.edges {
				cout.Dependencies = append(cout.Dependencies, Dep{Colony: c.sys, Supplier: sup, Resource: rname})
			}
		}
		sort.Slice(cout.Dependencies, func(i, j int) bool {
			a, b := cout.Dependencies[i], cout.Dependencies[j]
			if a.Colony != b.Colony {
				return a.Colony < b.Colony
			}
			if a.Resource != b.Resource {
				return a.Resource < b.Resource
			}
			return a.Supplier < b.Supplier
		})
		if civFull {
			rels := []Rel{}
			for k, pr := range pairs {
				rels = append(rels, Rel{A: k.a, B: k.b, Value: pr.r})
			}
			sort.Slice(rels, func(i, j int) bool {
				if rels[i].A != rels[j].A {
					return rels[i].A < rels[j].A
				}
				return rels[i].B < rels[j].B
			})
			cout.Relations = &rels
		}
		cout.Settled = 0
		for sys := range everSettled {
			if sys != origin {
				cout.Settled++
			}
		}
		cout.Matured = len(maturedSys)
		return cout, nil
	}
	out := Result{Schema: "public.world-systems.expansion.r23.v1", Branching: in.Branching,
		Events: events, Warnings: warnings}
	if out.Events == nil {
		out.Events = []Event{}
	}
	ordered := colonyOrder()
	maturedSys := map[string]bool{}
	if techOn {
		cols := []ColonyTech{}
		for _, c := range ordered {
			ids := make([]string, 0, len(c.tech))
			for id := range c.tech {
				ids = append(ids, id)
			}
			sort.Strings(ids)
			cols = append(cols, ColonyTech{ID: c.sys, Parent: c.parent, Arrived: c.arrived, Mature: c.mature,
				Generation: c.gen, TechUnlocked: ids, ResearchAccrued: round(c.accrued)})
			if c.sys != origin && c.mature <= in.End {
				maturedSys[c.sys] = true
			}
		}
		out.Colonies = cols
	} else {
		cols := []Colony{}
		for _, c := range ordered {
			cols = append(cols, Colony{ID: c.sys, Parent: c.parent, Arrived: c.arrived, Mature: c.mature, Generation: c.gen})
			if c.sys != origin && c.mature <= in.End {
				maturedSys[c.sys] = true
			}
		}
		out.Colonies = cols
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
	if len(os.Args) != 3 && len(os.Args) != 4 {
		fmt.Fprintln(os.Stderr, "usage: expansion scenario.json profiles.json [civ.json]")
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
	var civCfg *civParams
	if len(os.Args) == 4 {
		craw, err := os.ReadFile(os.Args[3])
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(2)
		}
		var cf civFile
		if err = json.Unmarshal(craw, &cf); err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(2)
		}
		cp := cf.params()
		civCfg = &cp
	}
	result, err := simulateCfg(in, profs, civCfg)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
	if err = json.NewEncoder(os.Stdout).Encode(result); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
}
