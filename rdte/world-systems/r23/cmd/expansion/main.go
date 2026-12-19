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
	MemePackage  *string           `json:"meme_package"`
	MemeCarriers *[]string         `json:"meme_carriers"`
	ReceiverCap  *float64          `json:"receiver_capability"`
	// R26 slice 1 additions (knowledge two-carrier retrofit, sections 2 + 7.3)
	SpreadMode         string `json:"spread_mode"`
	CarrierMode        string `json:"carrier_mode"`
	DependencyCarriage bool   `json:"dependency_carriage"`
	// R26 slice 2 additions (genetic packages, section 4 + 7.2)
	GenePackages []string `json:"gene_packages"`
	GeneCarryP   *float64 `json:"gene_founder_carry_p"`
	// R26 slice 3 additions (machine design packages, section 5 + 7.2)
	DesignPackages []DesignPkg        `json:"design_packages"`
	DesignCarryP   *float64           `json:"design_founder_carry_p"`
	RadiationIndex map[string]float64 `json:"radiation_index"`
	ColonyFabClass map[string]string  `json:"colony_fab_class"`
	// R26 slice 4 additions (normative packages, section 6)
	NormativePackages         []NormativePkg `json:"normative_packages"`
	ProtectedSystems          []string       `json:"protected_systems"`
	NormativeGateThreshold    *float64       `json:"normative_gate_threshold"`
	AdherenceContactStep      *float64       `json:"adherence_contact_step"`
	NormativeTransmitInterval *float64       `json:"normative_transmit_interval"`
}

type NormativePkg struct {
	ID                 string   `json:"id"`
	Codification       float64  `json:"codification"`
	Enforcement        string   `json:"enforcement"`
	ProtectsBiospheres bool     `json:"protects_biospheres"`
	InitialAdherence   *float64 `json:"initial_adherence"`
}

type DesignPkg struct {
	ID                  string   `json:"id"`
	RequiresFab         string   `json:"requires_fab"`
	ReplicationCritical bool     `json:"replication_critical"`
	FabLagYears         *float64 `json:"fab_lag_years"`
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
type MemeHolding struct {
	Package string `json:"package"`
	Variant string `json:"variant"`
	Issuer  string `json:"issuer"`
}
type Colony struct {
	ID         string        `json:"id"`
	Parent     string        `json:"parent"`
	Arrived    float64       `json:"arrived"`
	Mature     float64       `json:"mature"`
	Generation int           `json:"generation"`
	Memes      []MemeHolding `json:"memes,omitempty"`
	Genes      []string           `json:"genes,omitempty"`
	Designs    []string           `json:"designs,omitempty"`
	Normative  map[string]float64 `json:"normative,omitempty"`
}
type ColonyTech struct {
	ID              string        `json:"id"`
	Parent          string        `json:"parent"`
	Arrived         float64       `json:"arrived"`
	Mature          float64       `json:"mature"`
	Generation      int           `json:"generation"`
	TechUnlocked    []string      `json:"tech_unlocked"`
	ResearchAccrued float64       `json:"research_accrued"`
	Memes           []MemeHolding `json:"memes,omitempty"`
	Genes           []string           `json:"genes,omitempty"`
	Designs         []string           `json:"designs,omitempty"`
	Normative       map[string]float64 `json:"normative,omitempty"`
}
type Event struct {
	Type            string   `json:"type"`
	From            string   `json:"from,omitempty"`
	To              string   `json:"to,omitempty"`
	Colony          string   `json:"colony,omitempty"`
	Node            string   `json:"node,omitempty"`
	Cause           string   `json:"cause,omitempty"`
	Carrier         string   `json:"carrier,omitempty"`
	Via             string   `json:"via,omitempty"`
	Outcome         string   `json:"outcome,omitempty"`
	PackagesCarried *int     `json:"packages_carried,omitempty"`
	PackagesTotal   *int     `json:"packages_total,omitempty"`
	CriticalMissing []string `json:"critical_missing,omitempty"`
	Defective       *bool    `json:"defective,omitempty"`
	Package         string   `json:"package,omitempty"`
	Variant     string   `json:"variant,omitempty"`
	Gate        string   `json:"gate,omitempty"`
	Reason      string   `json:"reason,omitempty"`
	Enforcement string   `json:"enforcement,omitempty"`
	Adherence   *float64 `json:"adherence,omitempty"`
	MemePackage string   `json:"meme_package,omitempty"`
	MemeVariant string   `json:"meme_variant,omitempty"`
	Depart      *float64 `json:"depart,omitempty"`
	Arrive      *float64 `json:"arrive,omitempty"`
	Mature      *float64 `json:"mature,omitempty"`
	At          *float64 `json:"at,omitempty"`
	CrewTime    *float64 `json:"crew_time_years,omitempty"`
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

func geneDrawU(seed int64, from, to, pkg string, depart float64) float64 {
	key := "gene|" + from + "|" + to + "|" + pkg + "|" + fmt.Sprintf("%.6f", depart)
	z := splitmix64(uint64(seed) ^ fnv1a64([]byte(key)))
	return float64(z>>11) * (1.0 / 9007199254740992.0)
}

var geneFounderCarryP = map[string]float64{
	"generation": 1.0,
	"sleeper":    1.0,
	"cyborg":     0.9,
	"seed":       0.5,
}

func designDrawU(seed int64, from, to, pkg string, depart float64) float64 {
	key := "design|" + from + "|" + to + "|" + pkg + "|" + fmt.Sprintf("%.6f", depart)
	z := splitmix64(uint64(seed) ^ fnv1a64([]byte(key)))
	return float64(z>>11) * (1.0 / 9007199254740992.0)
}
func corruptDrawU(seed int64, from, to, pkg string, arrive float64) float64 {
	key := "corrupt|" + from + "|" + to + "|" + pkg + "|" + fmt.Sprintf("%.6f", arrive)
	z := splitmix64(uint64(seed) ^ fnv1a64([]byte(key)))
	return float64(z>>11) * (1.0 / 9007199254740992.0)
}
func fabDrawU(seed int64, colony, pkg string, at float64) float64 {
	key := "fab|" + colony + "|" + pkg + "|" + fmt.Sprintf("%.6f", at)
	z := splitmix64(uint64(seed) ^ fnv1a64([]byte(key)))
	return float64(z>>11) * (1.0 / 9007199254740992.0)
}

var fabClassRank = map[string]int{"F0": 0, "F1": 1, "F2": 2, "F3": 3}
var fabDefectRate = map[string]float64{"F0": 0.0, "F1": 0.05, "F2": 0.02, "F3": 0.005}

// Receiver-capability draw (section 3.6 admission): the section 6.3 /
// 10.4 construction keyed on the target system. Capability is a stable
// per-system property (Landis P / Carroll-Nellenback f read in reverse).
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
	latentWaiveMat  map[string]bool
	latentCause     map[string]string
	genes           map[string]bool
	heldGenes       map[string]bool
	storedGenes     map[string]bool
	designs         map[string]bool
	heldDesigns     map[string]bool
	fabClass        string
	designStalled   bool
	accrued         float64
	accrLast        *float64
	meme            *MemeHolding
	memeNext        float64
	normative       map[string]float64
	normNext        float64
}
type ship struct {
	from, to       string
	depart, arrive float64
	outcome        int // 0 settle, 1 lost, 2 flyby
}
type transfer struct {
	from, to, node string
	arrive         float64
	carrier        string
}
type signal struct {
	from, to           string
	depart, arrive     float64
	packageID, variant string
	issuer             string
}
type geneSignal struct {
	from, to, pkg string
	arrive        float64
}
type designSignal struct {
	from, to, pkg string
	arrive        float64
}
type designInst struct {
	colony, pkg, cause string
	at                 float64
}
type normSignal struct {
	from, to, pkg          string
	depart, arrive, adhere float64
}

const (
	outSettle = 0
	outLost   = 1
	outFlyby  = 2
)

func simulate(in Input, profs Profiles) (interface{}, error) {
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
	techOn := in.TechMode != "off"
	if in.TechMode != "off" && in.TechMode != "emergent" && in.TechMode != "scheduled" && in.TechMode != "both" {
		return nil, fmt.Errorf("unknown tech_mode: %s", in.TechMode)
	}
	emergentOn := in.TechMode == "emergent" || in.TechMode == "both"
	schedOn := in.TechMode == "scheduled" || in.TechMode == "both"
	// ---- R26 slice 1: spread_mode / carrier_mode / dependency_carriage ----
	spreadMode := in.SpreadMode
	if spreadMode == "" {
		spreadMode = "legacy"
	}
	if spreadMode != "legacy" && spreadMode != "two-carrier" {
		return nil, fmt.Errorf("unknown spread_mode: %s", spreadMode)
	}
	twoCarrier := spreadMode == "two-carrier"
	carrierMode := in.CarrierMode
	if carrierMode == "" {
		carrierMode = "both"
	}
	if !twoCarrier && (in.CarrierMode != "" || in.DependencyCarriage) {
		return nil, fmt.Errorf("carrier_mode and dependency_carriage require spread_mode two-carrier")
	}
	if carrierMode != "both" && carrierMode != "transmission-only" && carrierMode != "carriage-only" {
		return nil, fmt.Errorf("unknown carrier_mode: %s", carrierMode)
	}
	depCarriage := twoCarrier && in.DependencyCarriage && carrierMode != "transmission-only"
	if !twoCarrier && (len(in.GenePackages) > 0 || in.GeneCarryP != nil) {
		return nil, fmt.Errorf("gene_packages and gene_founder_carry_p require spread_mode two-carrier")
	}
	if in.GeneCarryP != nil && (!valid(*in.GeneCarryP) || *in.GeneCarryP < 0 || *in.GeneCarryP > 1) {
		return nil, fmt.Errorf("gene_founder_carry_p outside [0,1]")
	}
	geneSeen := map[string]bool{}
	for _, gp := range in.GenePackages {
		if gp == "" || geneSeen[gp] {
			return nil, fmt.Errorf("invalid or duplicate gene package: %s", gp)
		}
		geneSeen[gp] = true
	}
	genesActive := twoCarrier && len(in.GenePackages) > 0
	if !twoCarrier && (len(in.DesignPackages) > 0 || in.DesignCarryP != nil || len(in.RadiationIndex) > 0 || len(in.ColonyFabClass) > 0) {
		return nil, fmt.Errorf("design_packages, design_founder_carry_p, radiation_index, and colony_fab_class require spread_mode two-carrier")
	}
	if in.DesignCarryP != nil && (!valid(*in.DesignCarryP) || *in.DesignCarryP < 0 || *in.DesignCarryP > 1) {
		return nil, fmt.Errorf("design_founder_carry_p outside [0,1]")
	}
	for s, ri := range in.RadiationIndex {
		if !valid(ri) || ri < 0 {
			return nil, fmt.Errorf("radiation_index[%s] must be >= 0", s)
		}
	}
	for s, fc := range in.ColonyFabClass {
		if _, ok := fabClassRank[fc]; !ok {
			return nil, fmt.Errorf("colony_fab_class[%s] invalid: %s", s, fc)
		}
	}
	designByID := map[string]DesignPkg{}
	for i := range in.DesignPackages {
		dp := &in.DesignPackages[i]
		if dp.ID == "" {
			return nil, fmt.Errorf("design package id required")
		}
		if _, dup := designByID[dp.ID]; dup {
			return nil, fmt.Errorf("duplicate design package: %s", dp.ID)
		}
		if dp.RequiresFab == "" {
			dp.RequiresFab = "F1"
		}
		if _, ok := fabClassRank[dp.RequiresFab]; !ok {
			return nil, fmt.Errorf("design package %s bad requires_fab: %s", dp.ID, dp.RequiresFab)
		}
		if dp.FabLagYears != nil && (!valid(*dp.FabLagYears) || *dp.FabLagYears < 0) {
			return nil, fmt.Errorf("design package %s bad fab_lag_years", dp.ID)
		}
		designByID[dp.ID] = *dp
	}
	designsActive := twoCarrier && len(in.DesignPackages) > 0
	// ---- R26 slice 4: normative packages (section 6) ----
	if !twoCarrier && (len(in.NormativePackages) > 0 || len(in.ProtectedSystems) > 0 || in.NormativeGateThreshold != nil || in.AdherenceContactStep != nil || in.NormativeTransmitInterval != nil) {
		return nil, fmt.Errorf("normative_packages, protected_systems, normative_gate_threshold, adherence_contact_step, and normative_transmit_interval require spread_mode two-carrier")
	}
	normGateThreshold := 0.5
	if in.NormativeGateThreshold != nil {
		normGateThreshold = *in.NormativeGateThreshold
		if !valid(normGateThreshold) || normGateThreshold < 0 || normGateThreshold > 1 {
			return nil, fmt.Errorf("normative_gate_threshold outside [0,1]")
		}
	}
	adherenceStep := 0.05
	if in.AdherenceContactStep != nil {
		adherenceStep = *in.AdherenceContactStep
		if !valid(adherenceStep) || adherenceStep < 0 || adherenceStep > 1 {
			return nil, fmt.Errorf("adherence_contact_step outside [0,1]")
		}
	}
	if in.NormativeTransmitInterval != nil && (!valid(*in.NormativeTransmitInterval) || *in.NormativeTransmitInterval <= 0) {
		return nil, fmt.Errorf("normative_transmit_interval must be > 0")
	}
	normByID := map[string]NormativePkg{}
	for i := range in.NormativePackages {
		np := &in.NormativePackages[i]
		if np.ID == "" {
			return nil, fmt.Errorf("normative package id required")
		}
		if _, dup := normByID[np.ID]; dup {
			return nil, fmt.Errorf("duplicate normative package: %s", np.ID)
		}
		if !valid(np.Codification) || np.Codification < 0 || np.Codification > 1 {
			return nil, fmt.Errorf("normative package %s codification outside [0,1]", np.ID)
		}
		if np.Enforcement == "" {
			np.Enforcement = "social"
		}
		if np.Enforcement != "institutional" && np.Enforcement != "social" && np.Enforcement != "none" {
			return nil, fmt.Errorf("normative package %s bad enforcement: %s", np.ID, np.Enforcement)
		}
		if np.InitialAdherence != nil && (!valid(*np.InitialAdherence) || *np.InitialAdherence < 0 || *np.InitialAdherence > 1) {
			return nil, fmt.Errorf("normative package %s initial_adherence outside [0,1]", np.ID)
		}
		normByID[np.ID] = *np
	}
	protectedSystems := map[string]bool{}
	for _, ps := range in.ProtectedSystems {
		protectedSystems[ps] = true
	}
	normativeActive := twoCarrier && len(in.NormativePackages) > 0
	// ---- meme layer (README section 3.6 + ship-borne carriage) ----
	memePayload := pay.LedgerVariant == "meme"
	memePackage := ""
	if in.MemePackage != nil {
		if *in.MemePackage == "" {
			return nil, fmt.Errorf("invalid meme_package")
		}
		memePackage = *in.MemePackage
	}
	if memePayload && in.MemePackage == nil {
		memePackage = "meme"
	}
	memeInPlay := memePackage != ""
	if memeInPlay && len(memePackage) > 64 {
		return nil, fmt.Errorf("invalid meme_package")
	}
	if memeInPlay && pay.CompatOnly {
		return nil, fmt.Errorf("meme_package with compat-only payload legacy-unspecified: not a scenario combination")
	}
	carriers := map[string]bool{}
	if in.MemeCarriers == nil {
		if memePayload {
			carriers["transmission"] = true
		} else if memeInPlay {
			carriers["transmission"] = true
			carriers["carriage"] = true
		}
	} else {
		if !memeInPlay {
			return nil, fmt.Errorf("meme_carriers declared but no meme_package in play")
		}
		for _, cname := range *in.MemeCarriers {
			if cname != "transmission" && cname != "carriage" {
				return nil, fmt.Errorf("unknown meme carrier: %s", cname)
			}
			carriers[cname] = true
		}
		if len(carriers) == 0 {
			return nil, fmt.Errorf("meme_carriers must be a non-empty subset of [transmission, carriage]")
		}
	}
	receiverCapability := 1.0
	if in.ReceiverCap != nil {
		if !valid(*in.ReceiverCap) || *in.ReceiverCap < 0 || *in.ReceiverCap > 1 {
			return nil, fmt.Errorf("receiver_capability outside [0,1]")
		}
		receiverCapability = *in.ReceiverCap
	}
	if memePayload {
		if techOn {
			return nil, fmt.Errorf("payload meme with tech_mode %s: NOT_RUN (section 10.3: meme does not discover; tech tree over meme colonies unspecified)", in.TechMode)
		}
		if len(in.Toggles) > 0 {
			return nil, fmt.Errorf("payload meme with breakthroughs: NOT_RUN (no catalogued mechanical effect on meme transmission)")
		}
		if in.Ts != nil || in.Lambda != nil {
			return nil, fmt.Errorf("payload meme with settlement_lifetime_years/failure_rate_per_year overlays: NOT_RUN (section 3.6: failure lives entirely in admission; expiry of meme-founded colonies is unspecified)")
		}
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
	rootVariant := ""
	if memeInPlay {
		rootVariant = memePackage + "@" + origin
	}
	originCol := &colony{sys: origin, parent: "", arrived: in.Start, mature: in.Start, next: in.Start, gen: 1,
		tech: map[string]bool{}, latent: map[string]bool{},
		latentWaiveMat: map[string]bool{}, latentCause: map[string]string{},
		genes: map[string]bool{}, heldGenes: map[string]bool{}, storedGenes: map[string]bool{},
		designs: map[string]bool{}, heldDesigns: map[string]bool{}, fabClass: "F3",
		memeNext: in.Start, normative: map[string]float64{}, normNext: in.Start}
	if fc, ok := in.ColonyFabClass[origin]; ok {
		originCol.fabClass = fc
	}
	if normativeActive {
		for _, np := range in.NormativePackages {
			adh := 1.0
			if np.InitialAdherence != nil {
				adh = *np.InitialAdherence
			}
			originCol.normative[np.ID] = round(adh)
		}
	}
	if designsActive {
		for _, dp := range in.DesignPackages {
			originCol.designs[dp.ID] = true
		}
	}
	if genesActive {
		for _, gp := range in.GenePackages {
			originCol.genes[gp] = true
		}
	}
	if memeInPlay {
		originCol.meme = &MemeHolding{Package: memePackage, Variant: rootVariant, Issuer: origin}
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
	var signals []signal
	rejectedPairs := map[[2]string]bool{}
	adjacency := map[string]map[string]bool{}
	var events []Event
	var events18 []Event18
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
	var geneSignals []geneSignal
	var designSignals []designSignal
	var designInsts []designInst
	var normSignals []normSignal
	normSent := map[string]float64{}
	refusedLaunch := map[[2]string]bool{}
	sendNorm := func(c *colony, pkg string, t float64) {
		if !normativeActive || carrierMode == "carriage-only" {
			return
		}
		adh, ok := c.normative[pkg]
		if !ok {
			return
		}
		targets := []string{}
		for _, dst := range colonies {
			if dst.expired || dst.sys == c.sys {
				continue
			}
			if dist(sites[c.sys], sites[dst.sys]) <= in.MaxLeg+1e-9 {
				targets = append(targets, dst.sys)
			}
		}
		sort.Strings(targets)
		for _, nb := range targets {
			key := c.sys + "|" + nb + "|" + pkg
			if prev, seen := normSent[key]; seen && adh <= prev+1e-9 {
				continue
			}
			d := dist(sites[c.sys], sites[nb])
			arr := round(t + d/in.Speed)
			if arr <= in.End {
				normSent[key] = adh
				normSignals = append(normSignals, normSignal{from: c.sys, to: nb, pkg: pkg, depart: t, arrive: arr, adhere: adh})
			}
		}
	}
	sendDesign := func(c *colony, pkg string, t float64) {
		if !designsActive || carrierMode == "carriage-only" {
			return
		}
		nbs := []string{}
		for nb := range adjacency[c.sys] {
			nbs = append(nbs, nb)
		}
		sort.Strings(nbs)
		for _, nb := range nbs {
			tgt := alive[nb]
			if tgt == nil || tgt.designs[pkg] {
				continue
			}
			emit(Event{Type: "DESIGN_SEND", From: c.sys, To: nb, Package: pkg, Depart: fptr(t)})
			arr := round(t + dist(sites[c.sys], sites[nb]))
			designSignals = append(designSignals, designSignal{from: c.sys, to: nb, pkg: pkg, arrive: arr})
		}
	}
	integrateDesign := func(c *colony, pkg, cause string, t float64) {
		if c.designs[pkg] {
			return
		}
		c.designs[pkg] = true
		delete(c.heldDesigns, pkg)
		defRate := fabDefectRate[c.fabClass]
		def := defRate > 0 && fabDrawU(in.Seed, c.sys, pkg, t) < defRate
		ev := Event{Type: "DESIGN_INTEGRATE", Colony: c.sys, Package: pkg, At: fptr(t), Cause: cause}
		if def {
			dTrue := true
			ev.Defective = &dTrue
		}
		emit(ev)
		if c.designStalled {
			allCrit := true
			for _, dp := range in.DesignPackages {
				if dp.ReplicationCritical && !c.designs[dp.ID] {
					allCrit = false
					break
				}
			}
			if allCrit {
				c.designStalled = false
				c.mature = round(t + in.Lag)
				c.next = c.mature
			}
		}
		sendDesign(c, pkg, t)
	}
	sendGene := func(c *colony, pkg string, t float64) {
		if !genesActive || carrierMode == "carriage-only" {
			return
		}
		nbs := []string{}
		for nb := range adjacency[c.sys] {
			nbs = append(nbs, nb)
		}
		sort.Strings(nbs)
		for _, nb := range nbs {
			tgt := alive[nb]
			if tgt == nil || tgt.genes[pkg] {
				continue
			}
			emit(Event{Type: "GENE_SEND", From: c.sys, To: nb, Package: pkg, Depart: fptr(t)})
			arr := round(t + dist(sites[c.sys], sites[nb]))
			geneSignals = append(geneSignals, geneSignal{from: c.sys, to: nb, pkg: pkg, arrive: arr})
		}
	}
	sendTech := func(c *colony, node string, t float64) {
		nbs := []string{}
		for nb := range adjacency[c.sys] {
			nbs = append(nbs, nb)
		}
		sort.Strings(nbs)
		for _, nb := range nbs {
			tgt := alive[nb]
			if tgt == nil {
				continue
			}
			if !twoCarrier || carrierMode != "carriage-only" {
				ev := Event{Type: "TECH_SEND", From: c.sys, To: nb, Node: node, Depart: fptr(t)}
				if twoCarrier {
					ev.Carrier = "transmission"
				}
				emit(ev)
				arr := round(t + dist(sites[c.sys], sites[nb]))
				transfers = append(transfers, transfer{from: c.sys, to: nb, node: node, arrive: arr, carrier: "transmission"})
			}
			if depCarriage && tgt.parent == c.sys {
				tt, _, _ := travelTime(dist(sites[c.sys], sites[nb]), prof, effFor(c).effCruise, in.Speed)
				arr := round(t + tt)
				transfers = append(transfers, transfer{from: c.sys, to: nb, node: node, arrive: arr, carrier: "carriage"})
			}
		}
	}
	gainNode := func(c *colony, node, cause string, t float64) bool {
		if c.tech[node] {
			return false
		}
		c.tech[node] = true
		delete(c.latent, node)
		delete(c.latentWaiveMat, node)
		delete(c.latentCause, node)
		emit(Event{Type: "TECH_UNLOCK", Colony: c.sys, Node: node, Cause: cause, At: fptr(t)})
		sendTech(c, node, t)
		return true
	}
	effCost := func(c *colony, node string) float64 {
		cost := nodeByID[node].Cost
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
				if !c.tech[p] {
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
		if memePayload {
			return nil // section 3.6: there is no ship
		}
		var best *candidate
		for _, c := range colonies {
			if c.expired || c.designStalled {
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
				if alive[id] != nil || reserved[id] || refusedLaunch[[2]string{c.sys, id}] {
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
		if normativeActive && protectedSystems[best.to] && (in.Payload == "seed" || in.Payload == "panspermia") {
			npids := make([]string, 0, len(src.normative))
			for pid := range src.normative {
				npids = append(npids, pid)
			}
			sort.Strings(npids)
			for _, pid := range npids {
				np := normByID[pid]
				adh := src.normative[pid]
				if np.ProtectsBiospheres && adh >= normGateThreshold-1e-9 {
					emit(Event{Type: "REFUSE", From: best.from, To: best.to, Depart: fptr(best.depart),
						Package: pid, Reason: "normative", Adherence: fptr(adh)})
					refusedLaunch[[2]string{best.from, best.to}] = true
					return
				}
			}
		}
		eff := best.eff
		src.next = round(best.depart + in.Interval)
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
			if hasCrew {
				ev.CrewTime = fptr(round(crew))
			}
			// Ship-borne meme carriage: founders are the carriers (no
			// receiver-capability gate, no ADOPT/REJECTED). Carriage is
			// recorded in the SETTLE event's fields and the daughter's
			// colony record; cargo/data carriage is the same mechanism.
			var carried *MemeHolding
			if carriers["carriage"] && src.meme != nil {
				h := *src.meme
				carried = &h
				ev.MemePackage = h.Package
				ev.MemeVariant = h.Variant
			}
			emit(ev)
			gen := lastGen[best.to] + 1
			if !everSettled[best.to] && best.to != origin {
				gen = 1
			}
			lastGen[best.to] = gen
			defFab := "F1"
			if in.Payload == "robotic" {
				defFab = "F2"
			}
			if fc, ok := in.ColonyFabClass[best.to]; ok {
				defFab = fc
			}
			nc := &colony{sys: best.to, parent: best.from, arrived: best.arrive, mature: mat, next: mat, gen: gen,
				tech: map[string]bool{}, latent: map[string]bool{},
				latentWaiveMat: map[string]bool{}, latentCause: map[string]string{},
				genes: map[string]bool{}, heldGenes: map[string]bool{}, storedGenes: map[string]bool{},
				designs: map[string]bool{}, heldDesigns: map[string]bool{}, fabClass: defFab,
				meme: carried, normative: map[string]float64{}, normNext: mat}
			if normativeActive && carrierMode != "transmission-only" && len(src.normative) > 0 {
				npids := make([]string, 0, len(src.normative))
				for pid := range src.normative {
					npids = append(npids, pid)
				}
				sort.Strings(npids)
				for _, pid := range npids {
					adh := src.normative[pid]
					nc.normative[pid] = adh
					np := normByID[pid]
					emit(Event{Type: "ADOPT", From: best.from, To: best.to, Depart: fptr(best.depart),
						Arrive: fptr(best.arrive), At: fptr(best.arrive), Carrier: "carriage",
						Package: pid, Enforcement: np.Enforcement, Adherence: fptr(adh)})
				}
			}
			var carriedDesigns []string
			if designsActive && carrierMode != "transmission-only" && len(src.designs) > 0 {
				pool := make([]string, 0, len(src.designs))
				for d := range src.designs {
					pool = append(pool, d)
				}
				sort.Strings(pool)
				var critMissing []string
				for _, d := range pool {
					dp := designByID[d]
					p := 0.7
					if dp.ReplicationCritical {
						p = 0.95
					}
					if in.DesignCarryP != nil {
						p = *in.DesignCarryP
					}
					if p >= 1.0 || (p > 0.0 && designDrawU(in.Seed, best.from, best.to, d, best.depart) < p) {
						carriedDesigns = append(carriedDesigns, d)
					} else if dp.ReplicationCritical {
						critMissing = append(critMissing, d)
					}
				}
				pc, pt := len(carriedDesigns), len(pool)
				emit(Event{Type: "DESIGN_CARRY", From: best.from, To: best.to,
					Depart: fptr(best.depart), Arrive: fptr(best.arrive), Via: "founding",
					PackagesCarried: &pc, PackagesTotal: &pt, CriticalMissing: critMissing})
				if in.Payload == "robotic" && len(critMissing) > 0 {
					nc.designStalled = true
				}
				for _, d := range carriedDesigns {
					nc.designs[d] = true
					defRate := fabDefectRate[nc.fabClass]
					def := defRate > 0 && fabDrawU(in.Seed, nc.sys, d, best.arrive) < defRate
					ev := Event{Type: "DESIGN_INTEGRATE", Colony: nc.sys, Package: d,
						At: fptr(best.arrive), Cause: "carriage"}
					if def {
						dTrue := true
						ev.Defective = &dTrue
					}
					emit(ev)
				}
			}
			if carried != nil {
				nc.memeNext = mat
			}
			if techOn && (!twoCarrier || carrierMode != "transmission-only") {
				for id := range src.tech {
					nc.tech[id] = true
				}
			}
			var carriedGenes []string
			if genesActive && carrierMode != "transmission-only" && len(src.genes) > 0 {
				p := geneFounderCarryP[in.Payload]
				if in.GeneCarryP != nil {
					p = *in.GeneCarryP
				}
				if p > 0 {
					pool := make([]string, 0, len(src.genes))
					for g := range src.genes {
						pool = append(pool, g)
					}
					sort.Strings(pool)
					for _, g := range pool {
						if p >= 1.0 || geneDrawU(in.Seed, best.from, best.to, g, best.depart) < p {
							carriedGenes = append(carriedGenes, g)
						}
					}
					pc, pt := len(carriedGenes), len(pool)
					emit(Event{Type: "GENE_CARRY", From: best.from, To: best.to,
						Depart: fptr(best.depart), Arrive: fptr(best.arrive), Via: "founding",
						PackagesCarried: &pc, PackagesTotal: &pt})
					if in.Payload == "seed" && mat > best.arrive {
						for _, g := range carriedGenes {
							nc.storedGenes[g] = true
						}
					} else {
						for _, g := range carriedGenes {
							nc.genes[g] = true
							emit(Event{Type: "GENE_INTEGRATE", Colony: nc.sys, Package: g,
								At: fptr(best.arrive), Cause: "carriage"})
						}
					}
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
			if !(in.Payload == "seed" && mat > best.arrive) {
				for _, g := range carriedGenes {
					sendGene(nc, g, best.arrive)
				}
			}
			for _, d := range carriedDesigns {
				sendDesign(nc, d, best.arrive)
			}
			if designsActive && carrierMode != "carriage-only" && len(src.designs) > 0 {
				sd := make([]string, 0, len(src.designs))
				for d := range src.designs {
					if !nc.designs[d] {
						sd = append(sd, d)
					}
				}
				sort.Strings(sd)
				for _, d := range sd {
					emit(Event{Type: "DESIGN_SEND", From: best.from, To: best.to, Package: d, Depart: fptr(best.arrive)})
					arr := round(best.arrive + dist(sites[best.from], sites[best.to]))
					designSignals = append(designSignals, designSignal{from: best.from, to: best.to, pkg: d, arrive: arr})
				}
			}
			if genesActive && carrierMode != "carriage-only" && len(src.genes) > 0 {
				sg := make([]string, 0, len(src.genes))
				for g := range src.genes {
					if !nc.genes[g] && !nc.storedGenes[g] {
						sg = append(sg, g)
					}
				}
				sort.Strings(sg)
				for _, g := range sg {
					emit(Event{Type: "GENE_SEND", From: best.from, To: best.to, Package: g, Depart: fptr(best.arrive)})
					arr := round(best.arrive + dist(sites[best.from], sites[best.to]))
					geneSignals = append(geneSignals, geneSignal{from: best.from, to: best.to, pkg: g, arrive: arr})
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
	type txCandidate struct {
		from, to       string
		depart, arrive float64
		src            *colony
	}
	bestTransmit := func() *txCandidate {
		if !memeInPlay || !carriers["transmission"] {
			return nil
		}
		var best *txCandidate
		for _, c := range colonies {
			if c.expired || c.meme == nil {
				continue
			}
			if !in.Branching && c.sys != origin {
				continue
			}
			depart := math.Max(c.memeNext, now)
			if in.Ts != nil && !(depart-c.arrived < *in.Ts) {
				continue
			}
			var targets []string
			if memePayload {
				for id := range sites {
					if alive[id] == nil && !reserved[id] {
						targets = append(targets, id)
					}
				}
			} else {
				// Overlay: transmissions target existing non-holding
				// colonies only; an uncolonised system has no receiver.
				for _, cc := range colonies {
					if alive[cc.sys] == cc && cc.meme == nil {
						targets = append(targets, cc.sys)
					}
				}
			}
			sort.Strings(targets)
			for _, dst := range targets {
				if dst == c.sys || rejectedPairs[[2]string{c.sys, dst}] {
					continue
				}
				d := dist(sites[c.sys], sites[dst])
				if d > in.MaxLeg+1e-9 || d < 1e-9 {
					continue
				}
				arrival := round(depart + round(d))
				if arrival > in.End {
					continue
				}
				x := txCandidate{c.sys, dst, depart, arrival, c}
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
	executeTransmit := func(best *txCandidate) {
		src := best.src
		src.memeNext = round(best.depart + in.Interval)
		holding := *src.meme
		emit(Event{Type: "TRANSMIT", From: best.from, To: best.to, Depart: fptr(best.depart),
			Package: holding.Package, Variant: holding.Variant})
		if memePayload {
			reserved[best.to] = true
		}
		signals = append(signals, signal{from: best.from, to: best.to, depart: best.depart,
			arrive: best.arrive, packageID: holding.Package, variant: holding.Variant, issuer: holding.Issuer})
	}
	processReceive := func(sg signal) {
		rejected := func(gate string) {
			emit(Event{Type: "REJECTED", From: sg.from, To: sg.to, Depart: fptr(sg.depart),
				Arrive: fptr(sg.arrive), Gate: gate, Package: sg.packageID, Variant: sg.variant})
			rejectedPairs[[2]string{sg.from, sg.to}] = true
		}
		if !memePayload {
			tgt := alive[sg.to]
			if tgt == nil {
				rejected("no-receiver")
				return
			}
			if tgt.meme != nil {
				return // already holds the package: RECEIVE only
			}
		}
		if capabilityU(in.Seed, sg.to) >= receiverCapability {
			rejected("receiver-capability")
			return
		}
		adopt := round(sg.arrive + in.Lag)
		emit(Event{Type: "ADOPT", From: sg.from, To: sg.to, Depart: fptr(sg.depart),
			Arrive: fptr(sg.arrive), At: fptr(adopt), Package: sg.packageID, Variant: sg.variant})
		holding := MemeHolding{Package: sg.packageID, Variant: sg.variant, Issuer: sg.issuer}
		if memePayload {
			gen := lastGen[sg.to] + 1
			if !everSettled[sg.to] && sg.to != origin {
				gen = 1
			}
			lastGen[sg.to] = gen
			h := holding
			nc := &colony{sys: sg.to, parent: sg.from, arrived: sg.arrive, mature: adopt, next: adopt, gen: gen,
				tech: map[string]bool{}, latent: map[string]bool{},
				latentWaiveMat: map[string]bool{}, latentCause: map[string]string{},
				genes: map[string]bool{}, heldGenes: map[string]bool{}, storedGenes: map[string]bool{},
				designs: map[string]bool{}, heldDesigns: map[string]bool{}, fabClass: "F1",
				meme: &h, memeNext: adopt}
			colonies = append(colonies, nc)
			alive[sg.to] = nc
			everSettled[sg.to] = true
			if adjacency[sg.from] == nil {
				adjacency[sg.from] = map[string]bool{}
			}
			if adjacency[sg.to] == nil {
				adjacency[sg.to] = map[string]bool{}
			}
			adjacency[sg.from][sg.to] = true
			adjacency[sg.to][sg.from] = true
		} else {
			tgt := alive[sg.to]
			h := holding
			tgt.meme = &h
			tgt.memeNext = adopt
		}
	}
	// ---- step loop (README section 10.5 processing order) ----
	for iter := 0; iter < 1000000; iter++ {
		// next step time: min(next happening, next launch, next future scheduled year)
		t := math.Inf(1)
		for _, s := range pending {
			if s.arrive < t {
				t = s.arrive
			}
		}
		for _, tr := range transfers {
			if tr.arrive < t {
				t = tr.arrive
			}
		}
		for _, sg := range signals {
			if sg.arrive < t {
				t = sg.arrive
			}
		}
		for _, gs := range geneSignals {
			if gs.arrive < t {
				t = gs.arrive
			}
		}
		for _, ds := range designSignals {
			if ds.arrive < t {
				t = ds.arrive
			}
		}
		for _, di := range designInsts {
			if di.at < t {
				t = di.at
			}
		}
		for _, ns := range normSignals {
			if ns.arrive < t {
				t = ns.arrive
			}
		}
		if normativeActive && carrierMode != "carriage-only" && in.NormativeTransmitInterval != nil {
			for _, c := range colonies {
				if c.expired || len(c.normative) == 0 {
					continue
				}
				nt := math.Max(c.normNext, c.mature)
				if nt <= in.End && nt < t {
					t = nt
				}
			}
		}
		if genesActive {
			for _, c := range colonies {
				if !c.expired && len(c.storedGenes) > 0 && c.mature > now && c.mature <= in.End && c.mature < t {
					t = c.mature
				}
			}
		}
		if in.Ts != nil {
			for _, c := range colonies {
				if c.expired {
					continue
				}
				et := c.arrived + *in.Ts
				if et <= in.End && et < t {
					t = et
				}
			}
		}
		best := bestLaunch()
		if best != nil && best.depart < t {
			t = best.depart
		}
		if bt := bestTransmit(); bt != nil && bt.depart < t {
			t = bt.depart
		}
		for _, ss := range scheds {
			if !ss.done && ss.e.Year > now && ss.e.Year <= in.End && ss.e.Year < t {
				t = ss.e.Year
			}
		}
		if math.IsInf(t, 1) {
			break
		}
		if t > now {
			now = t
		}
		// (1) arrivals: ship releases + meme RECEIVE + TECH_RECEIVE,
		// (from, to, node, kind-rank) order
		type arrival struct {
			from, to, node string
			rank           int
			shipIdx        int
			trIdx          int
			sigIdx         int
			geneIdx        int
			desIdx         int
			normIdx        int
			isShip         bool
			isSignal       bool
			isGene         bool
			isDesign       bool
			isNorm         bool
		}
		var arrs []arrival
		for i, s := range pending {
			if s.arrive <= t {
				arrs = append(arrs, arrival{from: s.from, to: s.to, rank: 0, shipIdx: i, isShip: true})
			}
		}
		for i, sg := range signals {
			if sg.arrive <= t {
				arrs = append(arrs, arrival{from: sg.from, to: sg.to, rank: 1, sigIdx: i, isSignal: true})
			}
		}
		for i, gs := range geneSignals {
			if gs.arrive <= t {
				arrs = append(arrs, arrival{from: gs.from, to: gs.to, node: gs.pkg, rank: 4, geneIdx: i, isGene: true})
			}
		}
		for i, ds := range designSignals {
			if ds.arrive <= t {
				arrs = append(arrs, arrival{from: ds.from, to: ds.to, node: ds.pkg, rank: 5, desIdx: i, isDesign: true})
			}
		}
		for i, ns := range normSignals {
			if ns.arrive <= t {
				arrs = append(arrs, arrival{from: ns.from, to: ns.to, node: ns.pkg, rank: 6, normIdx: i, isNorm: true})
			}
		}
		for i, tr := range transfers {
			if tr.arrive <= t {
				rk := 2
				if tr.carrier == "carriage" {
					rk = 3
				}
				arrs = append(arrs, arrival{from: tr.from, to: tr.to, node: tr.node, rank: rk, trIdx: i})
			}
		}
		sort.Slice(arrs, func(i, j int) bool {
			if arrs[i].from != arrs[j].from {
				return arrs[i].from < arrs[j].from
			}
			if arrs[i].to != arrs[j].to {
				return arrs[i].to < arrs[j].to
			}
			if arrs[i].node != arrs[j].node {
				return arrs[i].node < arrs[j].node
			}
			return arrs[i].rank < arrs[j].rank
		})
		usedShip := map[int]bool{}
		usedTr := map[int]bool{}
		usedSig := map[int]bool{}
		usedGene := map[int]bool{}
		usedDes := map[int]bool{}
		usedNorm := map[int]bool{}
		for _, a := range arrs {
			if a.isShip {
				usedShip[a.shipIdx] = true
				delete(reserved, a.to)
			} else if a.isSignal {
				usedSig[a.sigIdx] = true
				sg := signals[a.sigIdx]
				if memePayload {
					delete(reserved, a.to)
				}
				emit(Event{Type: "RECEIVE", From: sg.from, To: sg.to, Depart: fptr(sg.depart),
					Arrive: fptr(sg.arrive), Package: sg.packageID, Variant: sg.variant})
				processReceive(sg)
			} else if a.isGene {
				usedGene[a.geneIdx] = true
				gs := geneSignals[a.geneIdx]
				tgt := alive[gs.to]
				if tgt == nil {
					continue
				}
				if tgt.tech["genome-vault-synthesis"] || (!techOn && toggles["genome-vault-synthesis"]) {
					emit(Event{Type: "GENE_RECEIVE", From: gs.from, To: gs.to,
						Package: gs.pkg, Arrive: fptr(t), Outcome: "integrated"})
					if !tgt.genes[gs.pkg] {
						tgt.genes[gs.pkg] = true
						delete(tgt.heldGenes, gs.pkg)
						emit(Event{Type: "GENE_INTEGRATE", Colony: tgt.sys, Package: gs.pkg,
							At: fptr(t), Cause: "transmission"})
						sendGene(tgt, gs.pkg, t)
					}
				} else {
					emit(Event{Type: "GENE_RECEIVE", From: gs.from, To: gs.to,
						Package: gs.pkg, Arrive: fptr(t), Outcome: "held-no-synthesis"})
					if !tgt.genes[gs.pkg] {
						tgt.heldGenes[gs.pkg] = true
					}
				}
			} else if a.isDesign {
				usedDes[a.desIdx] = true
				ds := designSignals[a.desIdx]
				tgt := alive[ds.to]
				if tgt == nil {
					continue
				}
				radIdx := in.RadiationIndex[ds.to]
				pCorrupt := math.Min(1.0, 0.05*radIdx)
				if pCorrupt > 0 && corruptDrawU(in.Seed, ds.from, ds.to, ds.pkg, t) < pCorrupt {
					emit(Event{Type: "DESIGN_RECEIVE", From: ds.from, To: ds.to,
						Package: ds.pkg, Arrive: fptr(t), Outcome: "held-corrupt"})
					continue
				}
				dp := designByID[ds.pkg]
				if fabClassRank[tgt.fabClass] < fabClassRank[dp.RequiresFab] {
					emit(Event{Type: "DESIGN_RECEIVE", From: ds.from, To: ds.to,
						Package: ds.pkg, Arrive: fptr(t), Outcome: "held-no-fabricator"})
					if !tgt.designs[ds.pkg] {
						tgt.heldDesigns[ds.pkg] = true
					}
					continue
				}
				emit(Event{Type: "DESIGN_RECEIVE", From: ds.from, To: ds.to,
					Package: ds.pkg, Arrive: fptr(t), Outcome: "integrated"})
				lag := 1.0
				if dp.FabLagYears != nil {
					lag = *dp.FabLagYears
				}
				if lag == 0 {
					integrateDesign(tgt, ds.pkg, "transmission", t)
				} else {
					designInsts = append(designInsts, designInst{colony: tgt.sys, pkg: ds.pkg,
						at: round(t + lag), cause: "transmission"})
				}
			} else if a.isNorm {
				usedNorm[a.normIdx] = true
				ns := normSignals[a.normIdx]
				tgt := alive[ns.to]
				if tgt == nil || tgt.expired {
					continue
				}
				np := normByID[ns.pkg]
				if cur, ok := tgt.normative[ns.pkg]; !ok {
					a0 := round(np.Codification)
					tgt.normative[ns.pkg] = a0
					emit(Event{Type: "ADOPT", From: ns.from, To: ns.to, Depart: fptr(ns.depart),
						Arrive: fptr(t), At: fptr(t), Carrier: "transmission",
						Package: ns.pkg, Enforcement: np.Enforcement, Adherence: fptr(a0)})
				} else {
					delta := ns.adhere - cur
					if math.Abs(delta) > 1e-9 {
						step := adherenceStep
						if math.Abs(delta) < step {
							step = math.Abs(delta)
						}
						if delta < 0 {
							step = -step
						}
						nextAdh := round(cur + step)
						tgt.normative[ns.pkg] = nextAdh
						emit(Event{Type: "ADHERENCE_STEP", From: ns.from, To: ns.to, Depart: fptr(ns.depart),
							Arrive: fptr(t), At: fptr(t), Carrier: "transmission",
							Package: ns.pkg, Adherence: fptr(nextAdh)})
					}
				}
			} else {
				usedTr[a.trIdx] = true
				tr := transfers[a.trIdx]
				tgt := alive[a.to]
				if tgt == nil {
					continue
				}
				ev := Event{Type: "TECH_RECEIVE", From: a.from, To: a.to, Node: a.node, Arrive: fptr(t)}
				if twoCarrier {
					ev.Carrier = tr.carrier
				}
				emit(ev)
				if !tgt.tech[a.node] {
					tgt.latent[a.node] = true
					if twoCarrier && tr.carrier == "carriage" {
						tgt.latentWaiveMat[a.node] = true
						tgt.latentCause[a.node] = "carriage"
					} else if tgt.latentCause[a.node] == "" {
						tgt.latentCause[a.node] = "transfer"
					}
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
		if len(usedSig) > 0 {
			var keep []signal
			for i, sg := range signals {
				if !usedSig[i] {
					keep = append(keep, sg)
				}
			}
			signals = keep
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
		if len(usedGene) > 0 {
			var keep []geneSignal
			for i, gs := range geneSignals {
				if !usedGene[i] {
					keep = append(keep, gs)
				}
			}
			geneSignals = keep
		}
		if len(usedDes) > 0 {
			var keep []designSignal
			for i, ds := range designSignals {
				if !usedDes[i] {
					keep = append(keep, ds)
				}
			}
			designSignals = keep
		}
		if len(usedNorm) > 0 {
			var keep []normSignal
			for i, ns := range normSignals {
				if !usedNorm[i] {
					keep = append(keep, ns)
				}
			}
			normSignals = keep
		}
		if designsActive && len(designInsts) > 0 {
			var due []designInst
			var keep []designInst
			for _, di := range designInsts {
				if di.at <= t {
					due = append(due, di)
				} else {
					keep = append(keep, di)
				}
			}
			designInsts = keep
			sort.Slice(due, func(i, j int) bool {
				if due[i].colony != due[j].colony {
					return due[i].colony < due[j].colony
				}
				return due[i].pkg < due[j].pkg
			})
			for _, di := range due {
				if c := alive[di.colony]; c != nil && !c.expired {
					integrateDesign(c, di.pkg, di.cause, t)
				}
			}
		}
		// (1b) latent re-check + stored/held genes
		if genesActive {
			for _, c := range colonyOrder() {
				if c.expired {
					continue
				}
				if t >= c.mature && len(c.storedGenes) > 0 {
					sg := make([]string, 0, len(c.storedGenes))
					for g := range c.storedGenes {
						sg = append(sg, g)
					}
					sort.Strings(sg)
					c.storedGenes = map[string]bool{}
					for _, g := range sg {
						if !c.genes[g] {
							c.genes[g] = true
							delete(c.heldGenes, g)
							emit(Event{Type: "GENE_INTEGRATE", Colony: c.sys, Package: g,
								At: fptr(t), Cause: "carriage"})
							sendGene(c, g, t)
						}
					}
				}
			}
		}
		if techOn {
			for changed := true; changed; {
				changed = false
				for _, c := range colonyOrder() {
					if c.expired {
						continue
					}
					nodes := make([]string, 0, len(c.latent))
					for id := range c.latent {
						if t < c.mature && !(twoCarrier && c.latentWaiveMat[id]) {
							continue
						}
						nodes = append(nodes, id)
					}
					sort.Strings(nodes)
					for _, node := range nodes {
						if c.tech[node] {
							delete(c.latent, node)
							delete(c.latentWaiveMat, node)
							delete(c.latentCause, node)
							continue
						}
						nd := nodeByID[node]
						if !tiersEnabled[nd.Tier] || excluded(c, node) {
							continue
						}
						okp := true
						for _, p := range nd.Prereq {
							if !c.tech[p] {
								okp = false
								break
							}
						}
						if !okp {
							continue
						}
						cause := "transfer"
						if twoCarrier && c.latentCause[node] != "" {
							cause = c.latentCause[node]
						}
						gainNode(c, node, cause, t)
						changed = true
					}
				}
			}
		}
		if genesActive {
			for _, c := range colonyOrder() {
				if c.expired || !(c.tech["genome-vault-synthesis"] || (!techOn && toggles["genome-vault-synthesis"])) || len(c.heldGenes) == 0 {
					continue
				}
				hg := make([]string, 0, len(c.heldGenes))
				for g := range c.heldGenes {
					hg = append(hg, g)
				}
				sort.Strings(hg)
				c.heldGenes = map[string]bool{}
				for _, g := range hg {
					if !c.genes[g] {
						c.genes[g] = true
						emit(Event{Type: "GENE_INTEGRATE", Colony: c.sys, Package: g,
							At: fptr(t), Cause: "transmission"})
						sendGene(c, g, t)
					}
				}
			}
		}
		// (2) EXPIRE
		if in.Ts != nil {
			for _, c := range colonyOrder() {
				if c.expired {
					continue
				}
				et := c.arrived + *in.Ts
				if et <= t && et <= in.End {
					c.expired = true
					if alive[c.sys] == c {
						delete(alive, c.sys)
					}
					c.tech = map[string]bool{}
					c.latent = map[string]bool{}
					c.latentWaiveMat = map[string]bool{}
					c.latentCause = map[string]string{}
					c.genes = map[string]bool{}
					c.heldGenes = map[string]bool{}
					c.storedGenes = map[string]bool{}
					c.designs = map[string]bool{}
					c.heldDesigns = map[string]bool{}
					c.normative = map[string]float64{}
					c.accrued = 0
					c.accrLast = nil
					c.meme = nil
					if depCarriage {
						var keep []transfer
						for _, tr := range transfers {
							if tr.from == c.sys && tr.carrier == "carriage" {
								continue
							}
							keep = append(keep, tr)
						}
						transfers = keep
					}
					emit(Event{Type: "EXPIRE", Colony: c.sys, At: fptr(et)})
				}
			}
		}
		// (3) accrual + emergent unlocks
		if techOn && emergentOn {
			for _, c := range colonyOrder() {
				if c.expired || c.designStalled || t < c.mature {
					continue
				}
				base := c.mature
				if c.accrLast != nil {
					base = *c.accrLast
				}
				if t > base {
					c.accrued += accrualRate * (t - base)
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
		// (4b) periodic normative transmissions when normative_transmit_interval is set
		if normativeActive && carrierMode != "carriage-only" && in.NormativeTransmitInterval != nil {
			for _, c := range colonyOrder() {
				if c.expired || len(c.normative) == 0 {
					continue
				}
				nt := math.Max(c.normNext, c.mature)
				if nt <= t+1e-9 {
					npids := make([]string, 0, len(c.normative))
					for pid := range c.normative {
						npids = append(npids, pid)
					}
					sort.Strings(npids)
					for _, pid := range npids {
						sendNorm(c, pid, t)
					}
					c.normNext = round(t + *in.NormativeTransmitInterval)
				}
			}
		}
		// (5) launch selection: ships and transmissions share the greedy
		// order (depart, arrive, from, to); a ship wins an exact tie.
		best = bestLaunch()
		bt := bestTransmit()
		shipWins := true
		if bt != nil && bt.depart <= t {
			if best == nil {
				shipWins = false
			} else if bt.depart < best.depart-1e-9 ||
				math.Abs(bt.depart-best.depart) < 1e-9 && (bt.arrive < best.arrive-1e-9 ||
					math.Abs(bt.arrive-best.arrive) < 1e-9 && (bt.from < best.from ||
						bt.from == best.from && bt.to < best.to)) {
				shipWins = false
			}
		}
		if bt != nil && bt.depart <= t && !shipWins {
			executeTransmit(bt)
		} else if best != nil && best.depart <= t {
			executeLaunch(best)
		}
	}
	// ---- output ----
	if globalEff.legacyMode && !techOn {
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
		Events: events, Warnings: warnings}
	if out.Events == nil {
		out.Events = []Event{}
	}
	ordered := colonyOrder()
	maturedSys := map[string]bool{}
	memesOf := func(c *colony) []MemeHolding {
		if memeInPlay && c.meme != nil {
			return []MemeHolding{*c.meme}
		}
		return nil
	}
	genesOf := func(c *colony) []string {
		if !genesActive || len(c.genes) == 0 {
			return nil
		}
		gs := make([]string, 0, len(c.genes))
		for g := range c.genes {
			gs = append(gs, g)
		}
		sort.Strings(gs)
		return gs
	}
	designsOf := func(c *colony) []string {
		if !designsActive || len(c.designs) == 0 {
			return nil
		}
		ds := make([]string, 0, len(c.designs))
		for d := range c.designs {
			ds = append(ds, d)
		}
		sort.Strings(ds)
		return ds
	}
	normativeOf := func(c *colony) map[string]float64 {
		if !normativeActive || len(c.normative) == 0 {
			return nil
		}
		out := make(map[string]float64, len(c.normative))
		for k, v := range c.normative {
			out[k] = v
		}
		return out
	}
	if techOn {
		cols := []ColonyTech{}
		for _, c := range ordered {
			ids := make([]string, 0, len(c.tech))
			for id := range c.tech {
				ids = append(ids, id)
			}
			sort.Strings(ids)
			cols = append(cols, ColonyTech{ID: c.sys, Parent: c.parent, Arrived: c.arrived, Mature: c.mature,
				Generation: c.gen, TechUnlocked: ids, ResearchAccrued: round(c.accrued), Memes: memesOf(c), Genes: genesOf(c), Designs: designsOf(c), Normative: normativeOf(c)})
			if c.sys != origin && !c.designStalled && c.mature <= in.End {
				maturedSys[c.sys] = true
			}
		}
		out.Colonies = cols
	} else {
		cols := []Colony{}
		for _, c := range ordered {
			cols = append(cols, Colony{ID: c.sys, Parent: c.parent, Arrived: c.arrived, Mature: c.mature,
				Generation: c.gen, Memes: memesOf(c), Genes: genesOf(c), Designs: designsOf(c), Normative: normativeOf(c)})
			if c.sys != origin && !c.designStalled && c.mature <= in.End {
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
