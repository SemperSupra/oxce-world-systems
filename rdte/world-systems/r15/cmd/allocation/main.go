// R15-A original synthetic service-policy comparison. No OXCE game assets or engine source.
package main

import (
	"encoding/json"
	"fmt"
	"os"
	"sort"
)

type Case struct {
	Demand  [3]int `json:"demand"`
	Arrival [3]int `json:"arrival"`
}
type Outcome struct {
	Served            [3]int   `json:"served"`
	RemainingStock    int      `json:"remaining_stock"`
	Total             int      `json:"total"`
	MinSatisfaction12 int      `json:"min_satisfaction_12"`
	Events            []string `json:"events"`
}
type Oracle struct {
	Served                [3]int `json:"served"`
	RemainingStock        int    `json:"remaining_stock"`
	Total                 int    `json:"total"`
	MinSatisfaction12     int    `json:"min_satisfaction_12"`
	ReachableFinalVectors int    `json:"reachable_final_vectors"`
}
type Row struct {
	ID       string             `json:"id"`
	Input    Case               `json:"input"`
	Policies map[string]Outcome `json:"policies"`
	Oracle   Oracle             `json:"offline_future_oracle"`
}

func id(c Case) string {
	return fmt.Sprintf("d%d%d%d/a%d%d%d", c.Demand[0], c.Demand[1], c.Demand[2], c.Arrival[0], c.Arrival[1], c.Arrival[2])
}
func sum(s [3]int) int { return s[0] + s[1] + s[2] }
func fairness(s [3]int, d [3]int) int {
	m := 999
	for i := 0; i < 3; i++ {
		v := 12 * s[i] / d[i]
		if v < m {
			m = v
		}
	}
	return m
}
func order(t int, d, s [3]int, policy string) []int {
	out := []int{0, 1, 2}
	switch policy {
	case "fixed":
	case "rotate":
		sort.SliceStable(out, func(a, b int) bool { return (out[a]-t+3)%3 < (out[b]-t+3)%3 })
	case "ratio":
		sort.SliceStable(out, func(a, b int) bool {
			i, j := out[a], out[b]
			activeI, activeJ := s[i] < d[i], s[j] < d[j]
			if activeI != activeJ {
				return activeI
			}
			if activeI {
				left, right := s[i]*d[j], s[j]*d[i]
				if left != right {
					return left < right
				}
			}
			return (i-t+3)%3 < (j-t+3)%3
		})
	case "slack":
		sort.SliceStable(out, func(a, b int) bool {
			i, j := out[a], out[b]
			activeI, activeJ := s[i] < d[i], s[j] < d[j]
			if activeI != activeJ {
				return activeI
			}
			if activeI {
				slackI, slackJ := d[i]-s[i], d[j]-s[j]
				if slackI != slackJ {
					return slackI > slackJ
				}
				left, right := s[i]*d[j], s[j]*d[i]
				if left != right {
					return left < right
				}
			}
			return (i-t+3)%3 < (j-t+3)%3
		})
	default:
		panic("unknown policy")
	}
	return out
}
func simulate(c Case, policy string) Outcome {
	var served [3]int
	stock := 0
	events := []string{}
	for t := 0; t < 3; t++ {
		stock += c.Arrival[t]
		for _, i := range order(t, c.Demand, served, policy) {
			if stock > 0 && served[i] < c.Demand[i] {
				stock--
				served[i]++
				events = append(events, fmt.Sprintf("t%d:a%d", t, i))
			}
		}
	}
	if stock < 0 || stock+sum(served) != sum(c.Arrival) {
		panic("conservation")
	}
	return Outcome{Served: served, RemainingStock: stock, Total: sum(served), MinSatisfaction12: fairness(served, c.Demand), Events: events}
}
func oracle(c Case) Oracle {
	frontier := map[[3]int]struct{}{{0, 0, 0}: {}}
	for t := 0; t < 3; t++ {
		next := map[[3]int]struct{}{}
		for served := range frontier {
			available := sum(c.Arrival) - sum(served)
			// Only the arrivals up to the current tick are available.
			available = 0
			for k := 0; k <= t; k++ {
				available += c.Arrival[k]
			}
			available -= sum(served)
			for subset := 0; subset < 8; subset++ {
				n := 0
				valid := true
				candidate := served
				for i := 0; i < 3; i++ {
					if subset&(1<<i) != 0 {
						n++
						if served[i] >= c.Demand[i] {
							valid = false
						} else {
							candidate[i]++
						}
					}
				}
				if valid && n <= available {
					next[candidate] = struct{}{}
				}
			}
		}
		frontier = next
	}
	var best [3]int
	first := true
	for candidate := range frontier {
		if first || sum(candidate) > sum(best) || (sum(candidate) == sum(best) && fairness(candidate, c.Demand) > fairness(best, c.Demand)) || (sum(candidate) == sum(best) && fairness(candidate, c.Demand) == fairness(best, c.Demand) && lexLess(candidate, best)) {
			best = candidate
			first = false
		}
	}
	if first {
		panic("no oracle state")
	}
	return Oracle{Served: best, RemainingStock: sum(c.Arrival) - sum(best), Total: sum(best), MinSatisfaction12: fairness(best, c.Demand), ReachableFinalVectors: len(frontier)}
}
func lexLess(a, b [3]int) bool {
	for i := 0; i < 3; i++ {
		if a[i] != b[i] {
			return a[i] < b[i]
		}
	}
	return false
}
func evaluate(c Case) Row {
	o := oracle(c)
	policies := map[string]Outcome{}
	for _, name := range []string{"fixed", "rotate", "ratio", "slack"} {
		p := simulate(c, name)
		if p.Total > o.Total || (p.Total == o.Total && p.MinSatisfaction12 > o.MinSatisfaction12) {
			panic("oracle exceeded")
		}
		policies[name] = p
	}
	return Row{ID: id(c), Input: c, Policies: policies, Oracle: o}
}
func main() {
	e := json.NewEncoder(os.Stdout)
	for a := 1; a <= 3; a++ {
		for b := 1; b <= 3; b++ {
			for c := 1; c <= 3; c++ {
				for x := 0; x <= 3; x++ {
					for y := 0; y <= 3; y++ {
						for z := 0; z <= 3; z++ {
							r := evaluate(Case{Demand: [3]int{a, b, c}, Arrival: [3]int{x, y, z}})
							if err := e.Encode(r); err != nil {
								fmt.Fprintln(os.Stderr, err)
								os.Exit(1)
							}
						}
					}
				}
			}
		}
	}
}
