package main

import "testing"

func TestOriginalSourceInformedBranches(t *testing.T) {
	samples := []struct {
		name               string
		c                  Case
		fuel, stock, carry int
		status             string
		warn               bool
	}{
		{"partialReady", Case{Max: 2, Rate: 1, Fuel: 1, Stock: 0}, 1, 0, 0, "READY", true},
		{"zeroFuel", Case{Max: 2, Rate: 1, Fuel: 0, Stock: 0}, 0, 0, 0, "REFUELLING", true},
		{"suppressed", Case{Max: 2, Rate: 1, Fuel: 0, Stock: 0, Low: true}, 0, 0, 0, "REFUELLING", false},
		{"rearming", Case{Max: 2, Rate: 1, Fuel: 1, Stock: 1, Rearming: true}, 2, 0, 0, "REARMING", false},
		{"overflowRefund", Case{Max: 2, Rate: 2, Fuel: 1, Stock: 1, Excess: 1}, 2, 1, 0, "READY", false},
		{"carryRemainder", Case{Max: 3, Rate: 2, Fuel: 2, Stock: 1}, 3, 0, 1, "READY", false},
		{"fullDoesNotRefuel", Case{Max: 2, Rate: 2, Fuel: 2, Stock: 1, Rearming: true}, 2, 1, 0, "REARMING", false},
	}
	for _, s := range samples {
		t.Run(s.name, func(t *testing.T) {
			r := Apply(s.c)
			if r.Fuel != s.fuel || r.Stock != s.stock || r.Excess != s.carry || r.Status != s.status || r.Warning != s.warn {
				t.Fatalf("got %+v", r)
			}
		})
	}
}
func TestExactFactorCount(t *testing.T) {
	count := 0
	err := Enumerate(func(c Case) error {
		r := Apply(c)
		if r.ID == "" {
			t.Fatal("missing ID")
		}
		count++
		return nil
	})
	if err != nil || count != 2240 {
		t.Fatalf("count %d, err=%v", count, err)
	}
}
func TestInvalidInputPanic(t *testing.T) {
	defer func() {
		if recover() == nil {
			t.Error("invalid case accepted")
		}
	}()
	Apply(Case{Max: 2, Rate: 0})
}
