package main

import "testing"

func TestOrderSensitiveStatus(t *testing.T) {
	c := Case{Max: 2, Rate: 1, Stock: 1, Cargo: 0, Fuel: [2]int{0, 0}, Phase: "before", Order: "F"}
	forward := Apply(c)
	if forward.Fuel != [2]int{1, 0} || forward.Status != [2]string{"READY", "REFUELLING"} || forward.PartialReady != 1 || forward.Warnings != 2 {
		t.Fatalf("forward got %+v", forward)
	}
	c.Order = "R"
	reverse := Apply(c)
	if reverse.Fuel != [2]int{0, 1} || reverse.Status != [2]string{"REFUELLING", "READY"} {
		t.Fatalf("reverse got %+v", reverse)
	}
}
func TestArrivalPhaseChangesStatus(t *testing.T) {
	c := Case{Max: 2, Rate: 1, Stock: 0, Cargo: 2, Fuel: [2]int{0, 0}, Phase: "before", Order: "F"}
	before := Apply(c)
	c.Phase = "after"
	after := Apply(c)
	if before.Fuel != after.Fuel || before.Status == after.Status || before.Status != [2]string{"READY", "READY"} || after.Status != [2]string{"REFUELLING", "REFUELLING"} {
		t.Fatalf("before=%+v after=%+v", before, after)
	}
}
func TestNoArrivalControl(t *testing.T) {
	c := Case{Max: 2, Rate: 1, Stock: 1, Cargo: 0, Fuel: [2]int{0, 0}, Phase: "before", Order: "F"}
	before := Apply(c)
	c.Phase = "after"
	after := Apply(c)
	if before.Fuel != after.Fuel || before.Status != after.Status || len(before.Events) != len(after.Events) {
		t.Fatalf("unexpected no-arrival phase effect")
	}
}
func TestExactFactorCount(t *testing.T) {
	count := 0
	err := Enumerate(func(c Case) error {
		r := Apply(c)
		if r.ID == "" {
			t.Fatal("no ID")
		}
		count++
		return nil
	})
	if err != nil || count != 7200 {
		t.Fatalf("count %d err %v", count, err)
	}
}
func TestInvalidInputPanic(t *testing.T) {
	defer func() {
		if recover() == nil {
			t.Fatal("invalid accepted")
		}
	}()
	Apply(Case{Max: 2, Rate: 1, Stock: -1, Phase: "before", Order: "F"})
}
