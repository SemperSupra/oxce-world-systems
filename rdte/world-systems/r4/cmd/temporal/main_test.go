package main

import "testing"

func TestCoarseCounterexample(t *testing.T) {
	seq := []int{1, 1, -1, -1}
	fine, up, down := replay(2, 1, seq)
	if fine != 0 || clip(1, 2) != 1 || up != 1 || down != 0 {
		t.Fatalf("boundary events lost: state=%d up=%d down=%d", fine, up, down)
	}
}
func TestKnownMonotoneAndConservation(t *testing.T) {
	for _, n := range []int{4, 6} {
		s := summarize(n)
		if s.JournalOracleFailures != 0 || s.MonotoneFailures != 0 || s.ConservationFailures != 0 || s.Mismatches == 0 || s.ReverseChanges == 0 {
			t.Fatalf("invalid controls length %d: %+v", n, s)
		}
	}
}
