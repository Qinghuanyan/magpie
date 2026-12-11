package gateway

import (
	"math"
	"sort"
	"sync"
	"time"

	"github.com/yetone/magpie/internal/usage"
)

// Speed lately, for Speed first (routes.Fastest): of each account or key
// and model (restID), a decayed average of its streamed answers' time to
// first token and of how fast they wrote. Kept in memory, a few numbers
// each, written once as an answer ends (noteSpeed) and read with a map
// lookup per candidate as a pool routed by speed is weighed: the usage
// history is never read for it. A restart forgets them, and each is
// measured again as Fastest's probes give it a turn.

// speedHalfLife: a sample counts half after this, against those since.
// speedStale: this long after its last answer a seat counts as not
// measured lately, and Fastest gives it a turn now and then to be
// measured again, so one that was slow once isn't kept last for good.
const (
	speedHalfLife = 20 * time.Minute
	speedStale    = time.Hour
)

// speedSpan and speedSamples are how a seat's recent pace is read: the median
// of its latest samples within ten minutes, so one burst or one stall doesn't
// mark a seat fast or slow. speedGapTPS and speedGapTTFT are what makes
// another seat "clearly faster": 12 tokens a second more, or its first token
// ten seconds sooner (a local rule, 2026-12-04, at the operator's ask: 10-15
// tokens a second apart isn't worth moving a conversation for, ten seconds of
// waiting is).
const (
	speedSpan    = 10 * time.Minute
	speedSamples = 16
	speedGapTPS  = 12.0
	speedGapTTFT = 10 * time.Second
	// speedTrialEvery: one new conversation in this many takes a seat not
	// measured lately, so a seat never measured gets a turn to be measured.
	speedTrialEvery = 10
	// slowTPS and slowSamples: a seat whose median pace lately is under the
	// slower of 150 tokens a second and slowShare of the pool's own median,
	// over at least 20 samples, is put behind the others for new conversations
	// until it reads above again (demoted, not rested: it still answers its own
	// conversations and still takes trials). Pool-relative so an hour when the
	// whole pool reads 110 doesn't demote every seat and leave none ahead
	// (local rule, 2026-12-11).
	slowTPS     = 150.0
	slowShare   = 0.6
	slowSamples = 20
	// speedRecentMost bounds recentOf's ring, so a full window can be read.
	speedRecentMost = 64
)

// speedMost bounds the records: past it, those not measured lately go.
const speedMost = 4096

type speedRec struct {
	ttft, ttftW float64       // the average ms to the first token, and its samples' weight
	tps, tpsW   float64       // the average output tokens a second, and its samples' weight
	at, tpsAt   time.Time     // the last sample of each
	recent      []speedSample // the latest samples, for the median
}

// speedSample is one answer's timings, for the median a move is weighed by.
type speedSample struct {
	at   time.Time
	ttft float64 // ms to the first token
	tps  float64 // output tokens a second, 0 when the pace wasn't told
}

var speeds = struct {
	sync.Mutex
	m map[string]speedRec // candidate restID → its speed lately
}{m: map[string]speedRec{}}

func decayed(w float64, since time.Duration) float64 {
	if since <= 0 {
		return w
	}
	return w * math.Exp2(-since.Seconds()/speedHalfLife.Seconds())
}

// fold is avg of weight w, decayed by since, with x added at weight 1.
func fold(avg, w float64, since time.Duration, x float64) (float64, float64) {
	w = decayed(w, since)
	return (avg*w + x) / (w + 1), w + 1
}

// noteSpeed records an answer of c's: ttft ms from its try's start to its
// first content, and, when its pace was told, tokens written in w ms
// after it (usage.DecodeOf). A reply that wasn't streamed has no ttft and
// tells nothing.
func noteSpeed(c candidate, ttft int64, tokens int, w int64, now time.Time) {
	if ttft <= 0 {
		return
	}
	id := c.restID()
	speeds.Lock()
	defer speeds.Unlock()
	r := speeds.m[id]
	r.ttft, r.ttftW = fold(r.ttft, r.ttftW, now.Sub(r.at), float64(ttft))
	r.at = now
	if tokens > 0 && w > 0 {
		r.tps, r.tpsW = fold(r.tps, r.tpsW, now.Sub(r.tpsAt), float64(tokens)*1000/float64(w))
		r.tpsAt = now
	}
	sample := speedSample{at: now, ttft: float64(ttft)}
	if tokens > 0 && w > 0 {
		sample.tps = float64(tokens) * 1000 / float64(w)
	}
	r.recent = append(r.recent, sample)
	if len(r.recent) > speedRecentMost {
		r.recent = r.recent[len(r.recent)-speedRecentMost:]
	}
	if _, had := speeds.m[id]; !had && len(speeds.m) >= speedMost {
		for k, o := range speeds.m {
			if now.Sub(o.at) > speedStale {
				delete(speeds.m, k)
			}
		}
	}
	speeds.m[id] = r
}

// noteTrySpeed is noteSpeed of a try that answered, its pace as
// usage.DecodeOf counts it for the Requests and Usage pages.
func noteTrySpeed(c candidate, t Try, out, reasoning int, now time.Time) {
	tokens, w := 0, int64(0)
	if !t.ReasoningHidden || t.FirstText > 0 || t.FirstReasoning > 0 {
		tokens, w = usage.DecodeOf(out, reasoning, t.Millis, t.TTFT, t.FirstText, t.Flow, t.FirstReasoning)
	}
	noteSpeed(c, t.TTFT, tokens, w, now)
}

// speedOf is c's speed lately: its average ms to the first token and
// tokens a second, 0 for what wasn't measured lately.
func speedOf(c candidate, now time.Time) (ttft, tps float64) {
	speeds.Lock()
	r, ok := speeds.m[c.restID()]
	speeds.Unlock()
	if !ok {
		return 0, 0
	}
	if now.Sub(r.at) > speedStale {
		return 0, 0
	}
	if !r.tpsAt.IsZero() && now.Sub(r.tpsAt) <= speedStale {
		tps = r.tps
	}
	return r.ttft, tps
}

// recentOf is c's pace over its latest samples within speedSpan: the median
// ms to the first token, the median output tokens a second (0 when no pace was
// told), and whether any sample is that recent.
func recentOf(c candidate, now time.Time) (ttft, tps float64, ok bool) {
	speeds.Lock()
	r, had := speeds.m[c.restID()]
	speeds.Unlock()
	if !had {
		return 0, 0, false
	}
	var ttfts, tpss []float64
	for _, s := range r.recent {
		if now.Sub(s.at) > speedSpan {
			continue
		}
		ttfts = append(ttfts, s.ttft)
		if s.tps > 0 {
			tpss = append(tpss, s.tps)
		}
	}
	if len(ttfts) == 0 {
		return 0, 0, false
	}
	return medianOf(ttfts), medianOf(tpss), true
}

// slowSeat says c reads under slowTPS lately, over at least slowSamples
// replies since it was last matching, and how fast it reads now: a seat put
// behind the others for new conversations until its pace comes back. under
// is the pace to beat: 0 for slowTPS, with slowShare of a pool's own median
// set by demoteSlow so a slow hour doesn't demote every seat.
func slowSeat(c candidate, now time.Time, under float64) (bool, float64) {
	speeds.Lock()
	r, had := speeds.m[c.restID()]
	speeds.Unlock()
	if !had {
		return false, 0
	}
	var tpss []float64
	for _, s := range r.recent {
		if now.Sub(s.at) > speedSpan {
			continue
		}
		if s.tps > 0 {
			tpss = append(tpss, s.tps)
		}
	}
	if len(tpss) < slowSamples {
		return false, medianOf(tpss)
	}
	m := medianOf(tpss)
	if under <= 0 {
		under = slowTPS
	}
	return m > 0 && m < under, m
}

// poolSlowPace is the pace demoteSlow demotes under: the slower of slowTPS and
// slowShare of the median pace of the pool's measured seats. cs' n fastest are
// passed in as their paces.
func poolSlowPace(paces []float64) float64 {
	if len(paces) < 3 {
		return slowTPS
	}
	p := slowShare * medianOf(paces)
	if p <= 0 || p > slowTPS {
		return slowTPS
	}
	return p
}

// medianOf is xs' median; 0 for none.
func medianOf(xs []float64) float64 {
	if len(xs) == 0 {
		return 0
	}
	sort.Float64s(xs)
	if n := len(xs); n%2 == 0 {
		return (xs[n/2-1] + xs[n/2]) / 2
	}
	return xs[len(xs)/2]
}

// clearerSeat says whether a seat writing tps tokens a second with its first
// token at ttft ms is clearly faster than one at curTPS and curTTFT: speedGapTPS
// a second more, or its first token speedGapTTFT sooner.
func clearerSeat(curTTFT, curTPS, ttft, tps float64) bool {
	if tps > 0 && curTPS > 0 && tps-curTPS > speedGapTPS {
		return true
	}
	return ttft > 0 && curTTFT > 0 && curTTFT-ttft > float64(speedGapTTFT/time.Millisecond)
}

// forgetSpeeds drops every speed: a test starts anew.
func forgetSpeeds() {
	speeds.Lock()
	speeds.m = map[string]speedRec{}
	speeds.Unlock()
}
