package main

import "testing"

func TestDelayInteractsWithFeedbackNotFixed(t *testing.T) {
	no := simulate(0, 2, false, 0)
	slow := simulate(0, 2, false, 2)
	adapt := simulate(0, 2, true, 0)
	adaptdelay := simulate(0, 2, true, 2)
	if no.BacklogArea != slow.BacklogArea || no.Completed != slow.Completed || adapt.BacklogArea == adaptdelay.BacklogArea || adapt.BacklogArea != 16 || adaptdelay.BacklogArea != 36 {
		t.Fatal("expected delayed-feedback counterexample not reproduced")
	}
	for _, v := range []Outcome{no, slow, adapt, adaptdelay} {
		if v.ConservationFailures != 0 {
			t.Fatal("conservation failed")
		}
	}
}
func TestHoldoutThreshold(t *testing.T) {
	a, _ := blocks(2)
	b, _ := blocks(3)
	if a.NonzeroInteractions == 0 || b.NonzeroInteractions == 0 || a.NullControlFailures+b.NullControlFailures+a.ConservationFailures+b.ConservationFailures != 0 {
		t.Fatal(a, b)
	}
}
