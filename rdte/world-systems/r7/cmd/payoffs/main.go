// Original synthetic strategic-payoff oracle. No Mesa, game, or OXCE source is copied.
package main

import (
	"encoding/json"
	"fmt"
	"os"
)

type Row struct {
	Bonus           int    `json:"bonus_100"`
	PlayerA         string `json:"player_a"`
	PlayerB         string `json:"player_b"`
	PayoffA         int    `json:"payoff_a_100"`
	PayoffB         int    `json:"payoff_b_100"`
	PureNash        bool   `json:"pure_nash"`
	ParetoDominated bool   `json:"pareto_dominated"`
}
type Output struct {
	Schema        string `json:"schema"`
	Status        string `json:"status"`
	Rows          []Row  `json:"rows"`
	Total         int    `json:"total"`
	NashRows      int    `json:"nash_rows"`
	DominatedRows int    `json:"pareto_dominated_rows"`
}

func payoff(a, b string, bonus int) int {
	if a == "C" && b == "C" {
		return 100
	}
	if a == "D" && b == "C" {
		return bonus
	}
	return 0
}
func flip(a string) string {
	if a == "C" {
		return "D"
	}
	return "C"
}
func enumerate(bonuses []int) Output {
	out := Output{Schema: "oxce.synthetic.game-payoff.r7.v1", Status: "PASS", Rows: []Row{}}
	for _, b := range bonuses {
		if b <= 100 || b > 10000 {
			panic("bonus must exceed cooperative reward and be bounded")
		}
		for _, a := range []string{"C", "D"} {
			for _, other := range []string{"C", "D"} {
				pa, pb := payoff(a, other, b), payoff(other, a, b)
				nash := payoff(flip(a), other, b) <= pa && payoff(flip(other), a, b) <= pb
				dominated := false
				for _, altA := range []string{"C", "D"} {
					for _, altB := range []string{"C", "D"} {
						a2, b2 := payoff(altA, altB, b), payoff(altB, altA, b)
						if a2 >= pa && b2 >= pb && (a2 > pa || b2 > pb) {
							dominated = true
						}
					}
				}
				out.Rows = append(out.Rows, Row{Bonus: b, PlayerA: a, PlayerB: other, PayoffA: pa, PayoffB: pb, PureNash: nash, ParetoDominated: dominated})
				if nash {
					out.NashRows++
				}
				if dominated {
					out.DominatedRows++
				}
			}
		}
	}
	out.Total = len(out.Rows)
	return out
}
func main() {
	o := enumerate([]int{120, 160, 200})
	if o.Total != 12 || o.NashRows != 9 || o.DominatedRows != 3 {
		fmt.Fprintln(os.Stderr, "FAIL: payoff reference invariants")
		os.Exit(1)
	}
	if err := json.NewEncoder(os.Stdout).Encode(o); err != nil {
		panic(err)
	}
}
