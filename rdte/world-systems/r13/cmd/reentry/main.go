// Original synthetic re-entry model, informed by stock OXCE Craft::reuseItem source review.
// This does not execute or reproduce the full OXCE engine.
package main

import (
	"encoding/json"
	"fmt"
	"os"
)

type Case struct {
	Status   string `json:"status"`
	Fuel     int    `json:"fuel"`
	Ammo     int    `json:"ammo"`
	Disabled bool   `json:"disabled"`
	Sequence string `json:"sequence"`
}
type Result struct {
	ID             string   `json:"id"`
	Input          Case     `json:"input"`
	Status         string   `json:"status"`
	WeaponRearming bool     `json:"weapon_rearming"`
	Transitions    []string `json:"transitions"`
}

var statuses = []string{"READY", "REFUELLING", "REARMING", "REPAIRS", "OUT"}
var sequences = []string{"", "F", "A", "X", "FA", "AF"}

func Apply(c Case) Result {
	if c.Fuel < 0 || c.Fuel > 2 || c.Ammo < 0 || c.Ammo > 2 {
		panic("bad levels")
	}
	valid := false
	for _, s := range statuses {
		if s == c.Status {
			valid = true
		}
	}
	if !valid {
		panic("invalid start status")
	}
	valid = false
	for _, s := range sequences {
		if s == c.Sequence {
			valid = true
		}
	}
	if !valid {
		panic("invalid sequence")
	}
	id := fmt.Sprintf("%s/f%d/a%d/d%t/q%s", c.Status, c.Fuel, c.Ammo, c.Disabled, c.Sequence)
	r := Result{ID: id, Input: c, Status: c.Status, Transitions: []string{}}
	for _, code := range c.Sequence {
		kind := string(code)
		previous := r.Status
		if r.Status == "READY" || r.Status == "REFUELLING" {
			if kind == "A" && c.Ammo < 2 && !c.Disabled {
				r.Status = "REARMING"
				r.WeaponRearming = true
			}
			if kind == "F" && r.Status == "READY" && c.Fuel < 2 {
				r.Status = "REFUELLING"
			}
		}
		if previous != r.Status {
			r.Transitions = append(r.Transitions, fmt.Sprintf("%s:%s>%s", kind, previous, r.Status))
		}
	}
	return r
}
func Enumerate(yield func(Case) error) error {
	for _, status := range statuses {
		for fuel := 0; fuel < 3; fuel++ {
			for ammo := 0; ammo < 3; ammo++ {
				for _, disabled := range []bool{false, true} {
					for _, seq := range sequences {
						if err := yield(Case{Status: status, Fuel: fuel, Ammo: ammo, Disabled: disabled, Sequence: seq}); err != nil {
							return err
						}
					}
				}
			}
		}
	}
	return nil
}
func main() {
	e := json.NewEncoder(os.Stdout)
	if err := Enumerate(func(c Case) error { return e.Encode(Apply(c)) }); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
