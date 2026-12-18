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
}
type shipT struct {
	arrive, depart   float64
	from, to, origin string
	tech             map[string]bool
	settle           bool
}
type transferT struct {
	arrive   float64
	from, to string
	node     string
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
}

func fptr(x float64) *float64 { return &x }

func (s *sim) newColony(body, parent, originID string, arrived float64, tech map[string]bool) *colony {
	c := &colony{body: body, parent: parent, originID: originID, arrived: arrived,
		tech: tech, latent: map[string]bool{}, tLast: arrived, next: arrived}
	s.colonies[body] = c
	s.colonyList = append(s.colonyList, c)
	return c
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
	for _, want := range s.in.Priority {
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
	return s.researchRate * s.pay.Mult * site
}
func (s *sim) emit(ev map[string]interface{}) { s.events = append(s.events, ev) }

func (s *sim) sendDiffusion(c *colony, node string, t float64) {
	if !s.diffusion || s.techMode == "off" {
		return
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
		oc := s.colonies[other]
		if oc == nil || oc.expired || oc.tech[node] {
			continue
		}
		lagY := math.Abs(s.fx.lagMin(c.body)-s.fx.lagMin(other)) / (60 * 24 * s.fx.DPY)
		s.transfers = append(s.transfers, transferT{arrive: t + lagY, from: c.body, to: other, node: node})
		s.emit(map[string]interface{}{"type": "TECH_SEND", "from": c.body, "to": other,
			"node": node, "at": rnd(t), "arrive": rnd(t + lagY)})
	}
}
func (s *sim) gain(c *colony, node, cause string, t float64) {
	c.tech[node] = true
	delete(c.latent, node)
	s.emit(map[string]interface{}{"type": "TECH_UNLOCK", "colony": c.body, "node": node,
		"cause": cause, "at": rnd(t)})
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
			cand := &launchCand{from: c.body, to: dest, prof: prof, dep: dep, arr: arr, tt: tt, col: c}
			if best == nil || dep < best.dep || (dep == best.dep && (arr < best.arr ||
				(arr == best.arr && (c.body < best.from || (c.body == best.from && dest < best.to))))) {
				best = cand
			}
		}
	}
	return best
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
	s.schedPending = append(s.schedPending, in.Scheduled...)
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
	s.now = s.start

	sortedBodies := func() []string {
		var ks []string
		for k := range s.colonies {
			ks = append(ks, k)
		}
		sort.Strings(ks)
		return ks
	}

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
			s.everSettled[sh.to] = true
			e := [2]string{sh.from, sh.to}
			if e[0] > e[1] {
				e[0], e[1] = e[1], e[0]
			}
			s.routes[e] = true
			ev := map[string]interface{}{"type": "SETTLE", "from": sh.from, "to": sh.to,
				"origin": sh.origin, "depart": rnd(sh.depart), "arrive": rnd(sh.arrive)}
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
			if s.techMode != "off" {
				var nodes []string
				for n := range nc.tech {
					nodes = append(nodes, n)
				}
				sort.Strings(nodes)
				for _, n := range nodes {
					s.emit(map[string]interface{}{"type": "TECH_UNLOCK", "colony": sh.to,
						"node": n, "cause": "inheritance", "at": rnd(sh.arrive)})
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
			return dueTr[i].node < dueTr[j].node
		})
		for _, tr := range dueTr {
			rc := s.colonies[tr.to]
			if rc == nil || rc.expired || rc.tech[tr.node] {
				continue
			}
			s.emit(map[string]interface{}{"type": "TECH_RECEIVE", "from": tr.from, "to": tr.to,
				"node": tr.node, "at": rnd(t)})
			rc.latent[tr.node] = true
		}
		// step (1) latent activations (fixpoint within step 1)
		for changed := true; changed; {
			changed = false
			for _, body := range sortedBodies() {
				c := s.colonies[body]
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
					inGate := false
					for _, g := range fx.matGate(body) {
						if g == node {
							inGate = true
						}
					}
					if c.mature != nil || inGate {
						s.gain(c, node, "transfer", t)
						changed = true
					}
				}
			}
		}
		// step (1) maturations due
		for _, body := range sortedBodies() {
			c := s.colonies[body]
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
			for _, body := range sortedBodies() {
				c := s.colonies[body]
				if c != nil && !c.expired && math.Abs(c.arrived+*in.Ts-t) < 1e-9 {
					c.expired = true
					delete(s.colonies, body)
					s.emit(map[string]interface{}{"type": "EXPIRE", "colony": body, "at": rnd(t)})
				}
			}
		}
		// step (3) accrual + emergent unlocks
		s.advanceAccrual(t)
		if s.techMode == "emergent" || s.techMode == "both" {
			for _, body := range sortedBodies() {
				c := s.colonies[body]
				if c == nil || c.expired || !c.hasTarget {
					continue
				}
				if c.accrued >= s.effCost(c, c.target) {
					node := c.target
					c.accrued = 0
					s.gain(c, node, "emergent", t)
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
					if oc := s.colonies[fx.Origin]; oc != nil && !oc.expired {
						targets = []*colony{oc}
					}
				case scope == "all-mature":
					for _, b := range sortedBodies() {
						c := s.colonies[b]
						if c != nil && c.mature != nil && !c.expired {
							targets = append(targets, c)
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
						s.gain(c, node, "scheduled", t)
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
			c.next = bl.dep + s.interval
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
			s.ships = append(s.ships, shipT{arrive: bl.arr, depart: bl.dep, from: c.body,
				to: bl.to, origin: c.body, tech: techCopy, settle: outcomeSettle})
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
		return cols[i].arrived < cols[j].arrived
	})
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
		outCols = append(outCols, map[string]interface{}{
			"id": c.body, "parent": c.parent, "origin_id": c.originID,
			"arrived": rnd(c.arrived), "mature": mature, "is_origin": c.isOrigin,
			"origin_since": osince, "tech_unlocked": techList})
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
	sort.Slice(originCols, func(i, j int) bool { return originCols[i].body < originCols[j].body })
	outOrigins := []interface{}{}
	for _, c := range originCols {
		outOrigins = append(outOrigins, map[string]interface{}{
			"origin_id": c.body, "body": c.body, "became_origin_at": rnd(*c.originSince)})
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
	return map[string]interface{}{
		"schema":     "public.world-systems.expansion.r24.v1",
		"start_year": s.start, "end_year": s.end, "payload": s.payload,
		"settled": settled, "matured": len(maturedSet),
		"colonies": outCols, "origins": outOrigins,
		"events": evOut, "warnings": s.warnings,
	}, nil
}

func main() {
	if len(os.Args) != 4 {
		fmt.Fprintln(os.Stderr, "usage: sol scenario.json sol.json model.json")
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
