package routes

// Backoff on a throttled seat: Fastest puts a seat whose pace reads in the
// throttle band behind every other awake one (a local rule, 2026-12-11: a
// raccoon account answering 429s read 47-50 a second and kept the turn).

import "testing"

func TestFastestPutsThrottledSeatsBehind(t *testing.T) {
	seats := []Seat{
		{TTFT: 2000, TPS: 50},  // throttled: flat in the band
		{TTFT: 4000, TPS: 240}, // fast
		{TTFT: 5000, TPS: 180}, // fast enough
		{TTFT: 3000},           // unmeasured
	}
	order := Fastest.Order("t", seats)
	if len(order) != len(seats) {
		t.Fatalf("order %v does not cover the seats", order)
	}
	// the unmeasured seat takes its probe turn first (ProbeEvery), so the
	// fastest of the measured goes right after it and the throttled last
	if order[0] != 3 || order[1] != 1 {
		t.Fatalf("fastest seat not first after the probe: %v", order)
	}
	if order[len(order)-1] != 0 {
		t.Fatalf("throttled seat not last: %v", order)
	}
	if !throttled(seats[0]) || throttled(seats[1]) || throttled(seats[3]) {
		t.Fatal("throttle band misjudges")
	}
}
