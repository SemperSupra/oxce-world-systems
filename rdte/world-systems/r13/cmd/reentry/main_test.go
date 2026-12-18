package main

import "testing"

func TestReentry(t *testing.T) {
	x := Apply(Case{"READY", 1, 2, false, "F"})
	if x.Status != "REFUELLING" {
		t.Fatal(x)
	}
	y := Apply(Case{"READY", 1, 0, false, "A"})
	if y.Status != "REARMING" || !y.WeaponRearming {
		t.Fatal(y)
	}
	z := Apply(Case{"REPAIRS", 1, 0, false, "FA"})
	if z.Status != "REPAIRS" || len(z.Transitions) != 0 {
		t.Fatal(z)
	}
	w := Apply(Case{"READY", 1, 0, true, "AF"})
	if w.Status != "REFUELLING" || w.WeaponRearming {
		t.Fatal(w)
	}
}
func TestBoundedEnumeration(t *testing.T) {
	n := 0
	err := Enumerate(func(c Case) error {
		r := Apply(c)
		n++
		if (c.Status == "OUT" || c.Status == "REPAIRS") && len(r.Transitions) != 0 {
			t.Fatal(r)
		}
		return nil
	})
	if err != nil || n != 540 {
		t.Fatalf("n=%d err=%v", n, err)
	}
}
