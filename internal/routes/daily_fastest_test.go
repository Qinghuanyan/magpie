package routes

import "testing"

// A day with room goes before the credits, and within each band the fastest
// lately first: day-fast (100ms) before day-slow (900ms), then credits-fast
// (100ms) before credits-slow (800ms).
func TestDailyFastestSpendsTheDayFirstThenSpeed(t *testing.T) {
	seats := []Seat{
		{Key: "credits-slow", Known: true, DailyKnown: true, Daily: 0, TTFT: 800},
		{Key: "day-slow", Known: true, DailyKnown: true, Daily: 40, TTFT: 900},
		{Key: "day-fast", Known: true, DailyKnown: true, Daily: 10, TTFT: 100},
		{Key: "credits-fast", Known: true, DailyKnown: true, Daily: 0, TTFT: 100},
	}
	got := DailyFastest.Order("raccoon", seats)
	want := []int{2, 1, 3, 0}
	if len(got) != len(want) {
		t.Fatalf("order %v, want %v", got, want)
	}
	for i := range want {
		if got[i] != want[i] {
			t.Fatalf("order %v, want %v", got, want)
		}
	}
}

// Every day spent: it is the credits, fastest first.
func TestDailyFastestAllDaysSpentGoesBySpeed(t *testing.T) {
	seats := []Seat{
		{Key: "slow", Known: true, DailyKnown: true, Daily: 0, TTFT: 900},
		{Key: "fast", Known: true, DailyKnown: true, Daily: 0, TTFT: 120},
	}
	got := DailyFastest.Order("raccoon", seats)
	if len(got) != 2 || got[0] != 1 || got[1] != 0 {
		t.Fatalf("order %v, want [1 0]", got)
	}
}

// A day left over but not measured yet stays behind the measured ones of its
// band, and a resting seat goes last.
func TestDailyFastestUnmeasuredAndResting(t *testing.T) {
	seats := []Seat{
		{Key: "day-unmeasured", Known: true, DailyKnown: true, Daily: 50},
		{Key: "day-measured", Known: true, DailyKnown: true, Daily: 50, TTFT: 200},
		{Key: "credits-resting", Known: true, DailyKnown: true, Daily: 0, TTFT: 100, Resting: true},
	}
	got := DailyFastest.Order("raccoon", seats)
	if len(got) != 3 || got[0] != 1 {
		t.Fatalf("order %v, want measured first", got)
	}
	if got[2] != 2 {
		t.Fatalf("order %v, want the resting seat last", got)
	}
}
