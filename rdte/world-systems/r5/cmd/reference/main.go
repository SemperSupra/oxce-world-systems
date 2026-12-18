// R5 independent original reference system. No OXCE source or assets.
package main

import (
	"encoding/json"
	"fmt"
	"os"
)

type Scenario struct {
	Phase    string
	Stock    [2]int
	Demand   [2]int
	Shared   bool
	Schedule string
	Order    string
}

type Result struct {
	ID        string   `json:"id"`
	Phase     string   `json:"phase"`
	StockA    int      `json:"stock_a"`
	StockB    int      `json:"stock_b"`
	DemandA   int      `json:"demand_a"`
	DemandB   int      `json:"demand_b"`
	Shared    bool     `json:"shared"`
	Schedule  string   `json:"schedule"`
	Order     string   `json:"order"`
	ServedA   int      `json:"served_a"`
	ServedB   int      `json:"served_b"`
	Remaining int      `json:"remaining_total"`
	Unmet     int      `json:"unmet_total"`
	Trace     []string `json:"trace"`
}

func min(a, b int) int {
	if a < b {
		return a
	}
	return b
}
func execute(s Scenario) Result {
	r := Result{ID: fmt.Sprintf("%s/%d%d%d%d/%t/%s/%s", s.Phase, s.Stock[0], s.Stock[1], s.Demand[0], s.Demand[1], s.Shared, s.Schedule, s.Order),
		Phase: s.Phase, StockA: s.Stock[0], StockB: s.Stock[1], DemandA: s.Demand[0], DemandB: s.Demand[1], Shared: s.Shared, Schedule: s.Schedule, Order: s.Order, Trace: []string{}}
	available := s.Stock
	pool := available[0] + available[1]
	served := [2]int{}
	if s.Schedule == "sequential" {
		order := [2]int{0, 1}
		if s.Order == "BA" {
			order = [2]int{1, 0}
		}
		for _, id := range order {
			grant := 0
			if s.Shared {
				grant = min(s.Demand[id], pool)
				pool -= grant
			} else {
				grant = min(s.Demand[id], available[id])
				available[id] -= grant
			}
			served[id] = grant
			r.Trace = append(r.Trace, fmt.Sprintf("%c:%d", rune('A'+id), grant))
		}
	} else if s.Schedule == "staged" {
		// Independent proposal phase; allocation uses stable actor IDs, never activation order.
		r.Trace = append(r.Trace, "propose:A", "propose:B")
		if s.Shared {
			for pool > 0 && (served[0] < s.Demand[0] || served[1] < s.Demand[1]) {
				for id := 0; id < 2; id++ {
					if pool > 0 && served[id] < s.Demand[id] {
						served[id]++
						pool--
					}
				}
			}
		} else {
			for id := 0; id < 2; id++ {
				served[id] = min(s.Demand[id], available[id])
				available[id] -= served[id]
			}
		}
		r.Trace = append(r.Trace, fmt.Sprintf("grant:A:%d", served[0]), fmt.Sprintf("grant:B:%d", served[1]))
	} else {
		panic("unknown scheduling mode")
	}
	r.ServedA, r.ServedB = served[0], served[1]
	if s.Shared {
		r.Remaining = pool
	} else {
		r.Remaining = available[0] + available[1]
	}
	r.Unmet = s.Demand[0] + s.Demand[1] - served[0] - served[1]
	if r.Remaining+served[0]+served[1] != s.Stock[0]+s.Stock[1] {
		panic("resource conservation")
	}
	if r.Unmet < 0 || r.ServedA > s.Demand[0] || r.ServedB > s.Demand[1] {
		panic("illegal service")
	}
	return r
}
func run() error {
	enc := json.NewEncoder(os.Stdout)
	// Explicit phase ordering avoids runtime map iteration nondeterminism.
	for _, p := range []struct {
		name  string
		limit int
	}{{"explore", 3}, {"stress", 4}} {
		for s0 := 0; s0 <= p.limit; s0++ {
			for s1 := 0; s1 <= p.limit; s1++ {
				for d0 := 0; d0 <= p.limit; d0++ {
					for d1 := 0; d1 <= p.limit; d1++ {
						for _, shared := range []bool{false, true} {
							for _, schedule := range []string{"sequential", "staged"} {
								for _, order := range []string{"AB", "BA"} {
									s := Scenario{Phase: p.name, Stock: [2]int{s0, s1}, Demand: [2]int{d0, d1}, Shared: shared, Schedule: schedule, Order: order}
									if err := enc.Encode(execute(s)); err != nil {
										return err
									}
								}
							}
						}
					}
				}
			}
		}
	}
	return nil
}
func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
