package main

import "testing"

func TestHiddenDemandChangesPrivilegedAction(t *testing.T) {
	a := World{2, 0, 2}
	b := World{0, 2, 2}
	if key(a) != key(b) {
		t.Fatal("not aliased")
	}
	va, xa := best(a)
	vb, xb := best(b)
	if va != 2 || vb != 2 || xa == xb {
		t.Fatalf("oracle not using hidden demand: %d %d %d %d", va, vb, xa, xb)
	}
}
func TestFiniteBounds(t *testing.T) {
	for _, max := range []int{3, 4} {
		r := record(max)
		if r.PublicLeaks != 0 || r.PrivilegedGap <= 0 || r.ClassBestService < r.BalancedService || r.ServiceBoundsFailures != 0 || r.ZeroSupplyFailures != 0 {
			t.Fatalf("failed controls max %d: %+v", max, r)
		}
	}
}
