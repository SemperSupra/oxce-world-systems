// Two reactive agents feed a bounded service queue. Artificial synthetic mechanism.
package main

import (
	"encoding/json"
	"fmt"
	"os"
)

type Outcome struct {
	BacklogArea          int   `json:"backlog_area"`
	Offered              int   `json:"offered"`
	Completed            int   `json:"completed"`
	Overflow             int   `json:"overflow"`
	IdleSteps            int   `json:"idle_steps"`
	ConservationFailures int   `json:"conservation_failures"`
	History              []int `json:"queue_history"`
}
type Block struct {
	Initial       int     `json:"initial"`
	Threshold     int     `json:"threshold"`
	OpenFast      Outcome `json:"fixed_current"`
	OpenDelayed   Outcome `json:"fixed_delayed"`
	ClosedFast    Outcome `json:"adaptive_current"`
	ClosedDelayed Outcome `json:"adaptive_delayed"`
	Interaction   int     `json:"delay_by_adaptation_interaction"`
}
type Summary struct {
	Blocks               int `json:"blocks"`
	NonzeroInteractions  int `json:"nonzero_interactions"`
	InteractionSum       int `json:"interaction_sum"`
	NullControlFailures  int `json:"null_control_failures"`
	ConservationFailures int `json:"conservation_failures"`
}
type Output struct {
	Schema     string  `json:"schema"`
	Hypothesis string  `json:"hypothesis"`
	Explore    Summary `json:"explore"`
	Holdout    Summary `json:"holdout"`
	Examples   []Block `json:"examples"`
}

func simulate(init, threshold int, adapt bool, delay int) Outcome {
	const cap = 6
	const horizon = 20
	const serviceLimit = 2
	q := init
	h := []int{q}
	o := Outcome{}
	for t := 0; t < horizon; t++ {
		seenIdx := t - delay
		if seenIdx < 0 {
			seenIdx = 0
		}
		seen := h[seenIdx]
		offered := 4
		if adapt && seen >= threshold {
			offered = 0
		}
		o.Offered += offered
		ready := q + offered
		served := ready
		if served > serviceLimit {
			served = serviceLimit
		}
		after := ready - served
		overflow := 0
		if after > cap {
			overflow = after - cap
			after = cap
		}
		if after != q+offered-served-overflow {
			o.ConservationFailures++
		}
		o.Completed += served
		o.Overflow += overflow
		if served < serviceLimit {
			o.IdleSteps++
		}
		q = after
		h = append(h, q)
		if t >= 4 {
			o.BacklogArea += q
		}
	}
	o.History = h
	if init+o.Offered != o.Completed+o.Overflow+q {
		o.ConservationFailures++
	}
	return o
}
func blocks(threshold int) (Summary, []Block) {
	var s Summary
	var all []Block
	for init := 0; init <= 3; init++ {
		a := Block{Initial: init, Threshold: threshold, OpenFast: simulate(init, threshold, false, 0), OpenDelayed: simulate(init, threshold, false, 2), ClosedFast: simulate(init, threshold, true, 0), ClosedDelayed: simulate(init, threshold, true, 2)}
		a.Interaction = (a.ClosedDelayed.BacklogArea - a.ClosedFast.BacklogArea) - (a.OpenDelayed.BacklogArea - a.OpenFast.BacklogArea)
		s.Blocks++
		s.InteractionSum += a.Interaction
		if a.Interaction != 0 {
			s.NonzeroInteractions++
		}
		if a.OpenFast.BacklogArea != a.OpenDelayed.BacklogArea || a.OpenFast.Completed != a.OpenDelayed.Completed || a.OpenFast.Overflow != a.OpenDelayed.Overflow {
			s.NullControlFailures++
		}
		for _, v := range []Outcome{a.OpenFast, a.OpenDelayed, a.ClosedFast, a.ClosedDelayed} {
			s.ConservationFailures += v.ConservationFailures
		}
		all = append(all, a)
	}
	return s, all
}
func main() {
	e, examples := blocks(2)
	h, _ := blocks(3)
	if e.NullControlFailures != 0 || h.NullControlFailures != 0 || e.ConservationFailures != 0 || h.ConservationFailures != 0 || e.NonzeroInteractions == 0 || h.NonzeroInteractions == 0 {
		fmt.Fprintln(os.Stderr, "FAIL: feedback oracle/control")
		os.Exit(1)
	}
	out := Output{Schema: "oxce.synthetic.feedback.v1", Hypothesis: "Delayed observation changes endogenous adaptive queue trajectories but cannot affect fixed policies.", Explore: e, Holdout: h, Examples: examples}
	if err := json.NewEncoder(os.Stdout).Encode(out); err != nil {
		panic(err)
	}
}
