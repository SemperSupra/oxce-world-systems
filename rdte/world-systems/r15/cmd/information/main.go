// R15-B original synthetic actor information provenance audit. No game assets.
package main

import (
	"encoding/json"
	"fmt"
	"os"
	"sort"
)

type Case struct {
	Demand [3]int `json:"demand"`
	Served [3]int `json:"served"`
	Time   int    `json:"time"`
	Stock  int    `json:"stock"`
}
type Observation struct {
	Served [3]int  `json:"served"`
	Active [3]bool `json:"active"`
	Time   int     `json:"time"`
	Stock  int     `json:"stock"`
}
type Row struct {
	ID     string           `json:"id"`
	Input  Case             `json:"input"`
	Public Observation      `json:"public_observation"`
	Orders map[string][]int `json:"orders"`
}

func id(c Case) string {
	return fmt.Sprintf("d%d%d%d/s%d%d%d/t%d/k%d", c.Demand[0], c.Demand[1], c.Demand[2], c.Served[0], c.Served[1], c.Served[2], c.Time, c.Stock)
}
func observe(c Case) Observation {
	out := Observation{Served: c.Served, Time: c.Time, Stock: c.Stock}
	for i := 0; i < 3; i++ {
		out.Active[i] = c.Served[i] < c.Demand[i]
	}
	return out
}
func choose(c Case, policy string) []int {
	out := []int{0, 1, 2}
	active := observe(c).Active
	sort.SliceStable(out, func(a, b int) bool {
		i, j := out[a], out[b]
		if active[i] != active[j] {
			return active[i]
		}
		if active[i] {
			switch policy {
			case "ratio":
				x, y := c.Served[i]*c.Demand[j], c.Served[j]*c.Demand[i]
				if x != y {
					return x < y
				}
			case "slack":
				x, y := c.Demand[i]-c.Served[i], c.Demand[j]-c.Served[j]
				if x != y {
					return x > y
				}
				p, q := c.Served[i]*c.Demand[j], c.Served[j]*c.Demand[i]
				if p != q {
					return p < q
				}
			case "absolute":
				if c.Served[i] != c.Served[j] {
					return c.Served[i] < c.Served[j]
				}
			case "fixed", "rotate":
			default:
				panic("unknown policy")
			}
		}
		if policy == "fixed" {
			return i < j
		}
		return (i-c.Time+3)%3 < (j-c.Time+3)%3
	})
	return out
}
func evaluate(c Case) Row {
	orders := map[string][]int{}
	for _, p := range []string{"fixed", "rotate", "absolute", "ratio", "slack"} {
		orders[p] = choose(c, p)
	}
	return Row{ID: id(c), Input: c, Public: observe(c), Orders: orders}
}
func main() {
	e := json.NewEncoder(os.Stdout)
	for a := 1; a <= 3; a++ {
		for b := 1; b <= 3; b++ {
			for c := 1; c <= 3; c++ {
				demand := [3]int{a, b, c}
				for s0 := 0; s0 <= a; s0++ {
					for s1 := 0; s1 <= b; s1++ {
						for s2 := 0; s2 <= c; s2++ {
							for t := 0; t < 3; t++ {
								for stock := 0; stock < 4; stock++ {
									x := evaluate(Case{Demand: demand, Served: [3]int{s0, s1, s2}, Time: t, Stock: stock})
									if err := e.Encode(x); err != nil {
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
	}
}
