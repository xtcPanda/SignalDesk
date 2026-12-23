"""Paired wall-clock replay. Both paths use the same classifier and checks."""
from contextlib import closing
import json
import sqlite3
import statistics
import time
from pathlib import Path
from loop import run

def replay(events, cached):
    start = time.perf_counter()
    with closing(sqlite3.connect(':memory:')) as db:
        if cached:
            rows = list(run(events, db))
        else:
            rows = []
            for event in events:
                if rows:
                    db.execute('DELETE FROM events')
                    db.commit()
                rows.extend(run([event], db))
    return time.perf_counter() - start, rows

def main():
    events = Path('sample.jsonl').read_text().splitlines()
    # Synthetic retry load. Each delivery is replayed once.
    batch = events[:-1] * 2
    assert len({json.loads(e)['id'] for e in batch}) == 8
    pairs = []
    for i in range(3):
        result = {}
        for cached in ([False, True] if i%2 == 0 else [True, False]):
            elapsed, rows = replay(batch, cached)
            assert len(rows) == 16
            assert sum(r['route'] == 'duplicate' for r in rows) == (8 if cached else 0)
            result['deduplicated' if cached else 'baseline'] = round(elapsed, 3)
            result['first_pass_' + str(cached)] = [r['route'] for r in rows[:8]]
        print(result,flush=True)
        pairs.append(result)
    base, opt = (statistics.median(x[k] for x in pairs) for k in ['baseline','deduplicated'])
    Path('timing.json').write_text(json.dumps(dict(pairs=pairs,baseline_median=base,
        optimized_median=opt,seconds_saved=round(base-opt,3),
        percent_saved=round(100*(1-opt/base),1)),indent=2)+'\n')
if __name__ == '__main__':
    main()
