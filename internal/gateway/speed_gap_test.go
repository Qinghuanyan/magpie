package gateway

import (
	"testing"
	"time"

	"github.com/yetone/magpie/internal/provider"
)

// The operator's rule (2026-12-04): a conversation keeps its seat until
// another is clearly faster — 12 tokens a second more, or its first token ten
// seconds sooner — and only a seat no other conversation is on (heldOn).
func TestClearerSeatGaps(t *testing.T) {
	for _, c := range []struct {
		name                       string
		curTTFT, curTPS, ttft, tps float64
		want                       bool
	}{
		{"11 tokens a second more", 3000, 170, 3000, 181, false},
		{"13 tokens a second more", 3000, 170, 3000, 183, true},
		{"as fast, 9s sooner", 20000, 170, 11000, 170, false},
		{"as fast, 11s sooner", 20000, 170, 9000, 170, true},
		{"candidate not measured", 3000, 170, 0, 0, false},
		{"this seat not measured", 0, 0, 9000, 250, false},
	} {
		if got := clearerSeat(c.curTTFT, c.curTPS, c.ttft, c.tps); got != c.want {
			t.Errorf("%s: clearerSeat = %v, want %v", c.name, got, c.want)
		}
	}
}

func TestRecentSpeedIsMedianOfRecentSamples(t *testing.T) {
	forgetSpeeds()
	t.Cleanup(forgetSpeeds)
	c := candidate{p: provider.Provider{ID: "r"}, rest: "r", model: "m"}
	now := time.Date(2026, 12, 4, 16, 0, 0, 0, time.UTC)
	for _, tps := range []int{100, 450, 110} {
		noteSpeed(c, 3000, tps, 1000, now)
		now = now.Add(time.Second)
	}
	ttft, tps, ok := recentOf(c, now)
	if !ok || ttft != 3000 || tps != 110 {
		t.Fatalf("recentOf = %v %v %v, want 3000 110 true", ttft, tps, ok)
	}
	if _, _, ok := recentOf(c, now.Add(speedSpan+time.Second)); ok {
		t.Fatal("samples past the span still measured")
	}
}

func TestHeldOnCountsOtherConversations(t *testing.T) {
	sticks.Lock()
	sticks.m["p/m|a"] = stick{who: "p@x", model: "m", at: time.Now()}
	sticks.m["p/m|b"] = stick{who: "p@y", model: "m", at: time.Now()}
	sticks.Unlock()
	t.Cleanup(func() {
		sticks.Lock()
		delete(sticks.m, "p/m|a")
		delete(sticks.m, "p/m|b")
		sticks.Unlock()
	})
	if n := heldOn("p/m", "p/m|c", "p@x"); n != 1 {
		t.Errorf("heldOn(x) = %d, want 1", n)
	}
	if n := heldOn("p/m", "p/m|a", "p@x"); n != 0 {
		t.Errorf("its own conversation counted: %d", n)
	}
}
