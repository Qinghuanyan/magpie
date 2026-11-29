package routes

import "testing"

// A seat whose day still has room goes before one that would only spend its
// credits, and of each band the fastest lately first: full-day (100ms) then
// half-day (500ms), then the rest by speed (unknown 300ms, credits 900ms).
func TestDailyFirstSpendsTheDayFirstThenSpeed(t *testing.T) {
	seats := []Seat{
		{Key: "credits-only", Known: true, DailyKnown: true, Daily: 0, TTFT: 900},
		{Key: "half-day", Known: true, DailyKnown: true, Daily: 40, TTFT: 500},
		{Key: "unknown", Known: true, TTFT: 300},
		{Key: "full-day", Known: true, DailyKnown: true, Daily: 90, TTFT: 100},
	}
	got := DailyFirst.Order("raccoon", seats)
	want := []int{3, 1, 2, 0}
	if len(got) != len(want) {
		t.Fatalf("order %v, want %v", got, want)
	}
	for i := range want {
		if got[i] != want[i] {
			t.Fatalf("order %v, want %v", got, want)
		}
	}
	// A seat resting from a failure is not spent again for its day's sake.
	seats[3].Spent = true
	got = DailyFirst.Order("raccoon", seats)
	if got[0] != 1 {
		t.Fatalf("spent seat went first: %v", got)
	}
}

// Every day spent: it is the credits, fastest first.
func TestDailyFirstAllDaysSpentGoesBySpeed(t *testing.T) {
	seats := []Seat{
		{Key: "slow", Known: true, DailyKnown: true, Daily: 0, TTFT: 900},
		{Key: "fast", Known: true, DailyKnown: true, Daily: 0, TTFT: 120},
	}
	got := DailyFirst.Order("raccoon", seats)
	if len(got) != 2 || got[0] != 1 || got[1] != 0 {
		t.Fatalf("order %v, want [1 0]", got)
	}
}

// A resting seat goes last.
func TestDailyFirstRestingLast(t *testing.T) {
	seats := []Seat{
		{Key: "day", Known: true, DailyKnown: true, Daily: 50, TTFT: 200},
		{Key: "credits-resting", Known: true, DailyKnown: true, Daily: 0, TTFT: 100, Resting: true},
	}
	got := DailyFirst.Order("raccoon", seats)
	if len(got) != 2 || got[0] != 0 || got[1] != 1 {
		t.Fatalf("order %v, want [0 1]", got)
	}
}