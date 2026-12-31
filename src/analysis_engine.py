"""Aggregate, explainable star anomaly indicators. No individual judgments."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from statistics import median

def date(value):
    try:
        d = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return d.astimezone(timezone.utc) if d.tzinfo else None
    except (ValueError, AttributeError, TypeError, OverflowError):
        return None

def analyze(repo, rows, total, source, warnings=None):
    seen, valid = set(), []
    for row in rows:
        t = date(row.get("starred_at"))
        uid = row.get("id")
        if t is None or uid is None or uid in seen:
            continue
        seen.add(uid)
        age = date(row.get("created_at"))
        valid.append((t, age, row.get("public_repos")))
    valid.sort(key=lambda x:x[0])
    n = len(valid)
    daily = Counter(t.date().isoformat() for t, _, _ in valid)
    peak_day, peak = max(daily.items(), key=lambda x:x[1]) if daily else (None, 0)
    # Include zero days when establishing the typical activity level.
    span = (valid[-1][0].date()-valid[0][0].date()).days+1 if n else 0
    baseline = median(list(daily.values()) + [0]*min(max(span-len(daily),0),len(daily)+1)) if n else 0
    # Compare peak against active-day median as well to avoid inflating sparse histories.
    active_baseline = median(daily.values()) if daily else 0
    peak_share = peak/n if n else 0
    profiles = [(t,a,r) for t,a,r in valid if a and a<=t]
    known_repos = [r for _,_,r in profiles if type(r) is int and r>=0]
    fresh = sum((t-a).total_seconds() <= 30*86400 for t,a,_ in profiles)
    empty = sum(r==0 for r in known_repos)
    fresh_rate = fresh/len(profiles) if profiles else None
    empty_rate = empty/len(known_repos) if known_repos else None
    signals = []
    def add(label, description, points, available, maximum):
        signals.append(dict(label=label, description=description, points=points if available else None, maximum=maximum))
    enough = n>=20 and span>=2
    add("Daily concentration", f"{peak} stars on peak day ({peak_share:.1%} of observed stars).",
        min(40, round(max(0,peak_share-.15)/.55*40)), enough, 40)
    ratio = peak/max(1,active_baseline)
    add("Peak vs typical active day", f"{ratio:.1f}× the median of days with stars.",
        min(25,round(max(0,ratio-2)/8*25)), enough and len(daily)>=5,25)
    add("Recently created accounts", f"{fresh}/{len(profiles)} enriched accounts were ≤30 days old when starring.",
        min(25,round(max(0,(fresh_rate or 0)-.15)/.65*25)),len(profiles)>=10,25)
    add("No public repositories", f"{empty}/{len(known_repos)} enriched accounts currently have no public repos.",
        min(10,round(max(0,(empty_rate or 0)-.25)/.65*10)),len(known_repos)>=10,10)
    available = sum(s["maximum"] for s in signals if s["points"] is not None)
    # Missing evidence is not treated as either positive or negative. No rescaling.
    score = sum(s["points"] or 0 for s in signals) if available else None
    notes = list(warnings or [])
    if n < total: notes.append("Partial API sample; results cannot be extrapolated to all stars.")
    if available < 100: notes.append("Some indicators are unavailable; score is a lower-bound observed signal, not a probability.")
    notes.append("Organic events, launches and publicity can produce the same signals. No account is classified as fake.")
    return dict(repository=repo, source=source, total_stars=total, observed=n, enriched=len(profiles),
                coverage=round(n/total*100,1) if total else None, score=score, available_points=available,
                peak_day=peak_day, peak_count=peak, peak_share=round(peak_share*100,1), daily=dict(sorted(daily.items())),
                active_median=active_baseline, calendar_median=baseline, signals=signals,
                profile_recent=round(fresh_rate*100,1) if fresh_rate is not None else None,
                profile_empty=round(empty_rate*100,1) if empty_rate is not None else None,
                warnings=notes, generated_at=datetime.now(timezone.utc).isoformat())

def demo():
    start=datetime(2026,1,1,tzinfo=timezone.utc)
    rows=[]
    for day in range(35):
        count=48 if day==23 else 2+(day%4)
        for i in range(count):
            t=start+timedelta(days=day,minutes=i*13)
            uid=len(rows)
            rows.append(dict(id=uid,starred_at=t.isoformat(),created_at=(t-timedelta(days=12 if uid%3==0 else 700)).isoformat() if uid%4==0 else None,public_repos=0 if uid%5==0 else 3))
    return analyze("demo/synthetic-repository",rows,len(rows),"Synthetic demo — not real GitHub data")
