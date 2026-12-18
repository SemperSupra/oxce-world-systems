// A synthetic bounded-stock event journal. It does not import any OXCE source.
package main

import (
	"encoding/json"
	"fmt"
	"os"
)

type Stats struct {
	Cases                 int `json:"cases"`
	Mismatches            int `json:"coarse_mismatches"`
	MonotoneCases         int `json:"monotone_cases"`
	MonotoneFailures      int `json:"monotone_failures"`
	MaxAbsError           int `json:"max_absolute_error"`
	JournalOracleFailures int `json:"independent_oracle_failures"`
	ConservationFailures  int `json:"conservation_failures"`
	ReverseChanges        int `json:"reverse_order_changes"`
}
type Output struct {
	Schema     string `json:"schema"`
	Hypothesis string `json:"hypothesis"`
	Explore    Stats  `json:"explore"`
	Holdout    Stats  `json:"holdout"`
}

func clip(x, cap int) int {
	if x < 0 {
		return 0
	}
	if x > cap {
		return cap
	}
	return x
}
func replay(cap, start int, events []int) (state, refusedUp, refusedDown int) {
	state = start
	for _, e := range events {
		raw := state + e
		if raw > cap {
			refusedUp += raw - cap
		}
		if raw < 0 {
			refusedDown += -raw
		}
		state = clip(raw, cap)
	}
	return
}

// Deliberately independent implementation of a one-item event step.
func oracle(cap, start int, events []int) int {
	s := start
	for _, e := range events {
		switch e {
		case 1:
			if s < cap {
				s++
			}
		case -1:
			if s > 0 {
				s--
			}
		}
	}
	return s
}
func summarize(length int) Stats {
	var result Stats
	maxCode := 1
	for i := 0; i < length; i++ {
		maxCode *= 3
	}
	for cap := 1; cap <= 4; cap++ {
		for start := 0; start <= cap; start++ {
			for id := 0; id < maxCode; id++ {
				events := make([]int, length)
				code := id
				sum := 0
				allNonnegative := true
				allNonpositive := true
				for i := 0; i < length; i++ {
					events[i] = code%3 - 1
					code /= 3
					sum += events[i]
					if events[i] < 0 {
						allNonnegative = false
					}
					if events[i] > 0 {
						allNonpositive = false
					}
				}
				fine, ru, rd := replay(cap, start, events)
				naive := clip(start+sum, cap)
				result.Cases++
				if fine != naive {
					result.Mismatches++
				}
				err := fine - naive
				if err < 0 {
					err = -err
				}
				if err > result.MaxAbsError {
					result.MaxAbsError = err
				}
				if fine != oracle(cap, start, events) {
					result.JournalOracleFailures++
				}
				if fine != start+sum-ru+rd {
					result.ConservationFailures++
				}
				if allNonnegative || allNonpositive {
					result.MonotoneCases++
					if fine != naive {
						result.MonotoneFailures++
					}
				}
				reversed := make([]int, length)
				for i := range events {
					reversed[i] = events[length-i-1]
				}
				reverseFine, _, _ := replay(cap, start, reversed)
				if reverseFine != fine {
					result.ReverseChanges++
				}
			}
		}
	}
	return result
}
func main() {
	o := Output{Schema: "oxce.synthetic.temporal.v1", Hypothesis: "Net-aggregate event batching may lose boundary clipping and event order.", Explore: summarize(4), Holdout: summarize(6)}
	if o.Explore.Mismatches == 0 || o.Holdout.Mismatches == 0 || o.Explore.MonotoneFailures != 0 || o.Holdout.MonotoneFailures != 0 || o.Explore.JournalOracleFailures != 0 || o.Holdout.JournalOracleFailures != 0 || o.Explore.ConservationFailures != 0 || o.Holdout.ConservationFailures != 0 {
		fmt.Fprintln(os.Stderr, "FAIL: temporal oracle/control")
		os.Exit(1)
	}
	if err := json.NewEncoder(os.Stdout).Encode(o); err != nil {
		panic(err)
	}
}
