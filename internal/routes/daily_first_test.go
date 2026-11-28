package routes

import "testing"

// A seat whose day still has room goes before one that would only spend its
// credits, and of those with room the most left first.
func TestDailyFirstSpendsTheDayFirst(t *testing.T) {
	seats := []Seat{
		{Key: "credits-only", Known: true, DailyKnown: true, Daily: 0},
		{Key: "half-day", Known: true, DailyKnown: true, Daily: 40},
		{Key: "unknown", Known: true},
		{Key: "full-day", Known: true, DailyKnown: true, Daily: 90},
	}
	got := DailyFirst.Order("raccoon", seats)
	want := []int{3, 1, 0, 2} // the day's room first, most left first; then as Smart orders them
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
	// Two conversations opened alike must not land on one account: of those
	// whose day is equally full, the pool turns.
	twin := []Seat{
		{Key: "a", Known: true, DailyKnown: true, Daily: 100},
		{Key: "b", Known: true, DailyKnown: true, Daily: 100},
	}
	first := DailyFirst.Order("pool-turn", twin)[0]
	second := DailyFirst.Order("pool-turn", twin)[0]
	if first == second {
		t.Fatalf("both conversations went to seat %d", first)
	}
}
