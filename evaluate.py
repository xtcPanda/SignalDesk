"""Score the same recorded model responses against different routing policies."""
import json
from pathlib import Path
from loop import decide, infer

def fixture(name):
    link = {"title":"Example", "link":"https://example.org/"}
    left = [] if name == 'empty' else [link]
    right = left if name == 'intact' else [{"title":"Example"}]
    return {"before":{"capture":"a","organic_results":left},
            "after":{"capture":"b" if name == 'different' else "a","organic_results":right}}

def cases():
    for raw in Path('cases.jsonl').read_text().splitlines():
        ticket = json.loads(raw)
        expected = ticket.pop('expected')
        if 'fixture' in ticket:
            ticket['replay'] = fixture(ticket.pop('fixture'))
        yield ticket, expected

def score(rows):
    return dict(total=len(rows), matched=sum(r['actual']==r['expected'] for r in rows),
                wrong_suggestions=sum(r['actual'] not in ('review',r['expected']) for r in rows),
                missed_suggestions=sum(r['actual']=='review' and r['expected']!='review' for r in rows))

def grade(model):
    rows=[]
    for t,e in cases():
        r=decide(t,lambda lines:model(t['id'],lines))
        rows.append(dict(id=t['id'],expected=e,actual=r['route'],reason=r.get('reason','')))
    return dict(scores=score(rows),cases=rows)

if __name__=='__main__':
    import subprocess,sys
    def save(name, data):
        Path(name).write_text(json.dumps(data,indent=2)+'\n')
    cache={}
    def capture(key,lines):
        try:
            cache[key]=infer(lines)
        except (ValueError,OSError,subprocess.SubprocessError):
            cache[key]=None
        return cache[key]
    if '--record' in sys.argv:
        result=grade(capture)
        save('predictions.json',cache)
        save('baseline.json',result)
    else:
        cache=json.loads(Path('predictions.json').read_text())
        result=grade(lambda key,lines:cache[key])
        save('evaluation.json',result)
    print(result['scores'])
    for row in result['cases']:
        if row['expected']!=row['actual']: print(row)
