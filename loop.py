"""Read one completed ticket event per line. Output local suggestions only."""
from contextlib import closing
import json, re, sqlite3, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIGNALS = {
    401: ('access', r'key|token|credential|unauthorized', 'Check credential rotation and environment. Never request the secret.'),
    429: ('capacity', r'rate limit|too many requests|quota', 'Compare burst size with the quota and check Retry-After.'),
    402: ('billing', r'invoice|charged|payment', 'Compare the invoice against the payment ledger before responding.'),
    503: ('outage', r'unavailable|server|outage', 'Check service health and link any matching incident.'),
}

def infer(lines):
    prompt = '\n'.join(f'{i}. {s}' for i,s in enumerate(lines,1))
    out = subprocess.run([str(HERE/'classify')],input=prompt,text=True,
                         capture_output=True,check=True,timeout=25)
    return json.loads(out.stdout)

def compare_replay(replay, status):
    """Compare two parser outputs supplied by a trusted replay harness."""
    def hold(reason):
        return dict(route='review', reason=reason)
    if type(status) is not int or status != 200 or not isinstance(replay, dict):
        return hold('Need a successful replay')
    before, after = replay.get('before'), replay.get('after')
    if not all(isinstance(x, dict) for x in (before, after)):
        return hold('Malformed replay')
    capture = before.get('capture')
    if not isinstance(capture, str) or not capture.strip() or capture != after.get('capture'):
        return hold('Different or unidentified source captures')
    def count(output):
        rows = output.get('organic_results')
        if not isinstance(rows, list) or any(not isinstance(r,dict) for r in rows):
            return None
        return sum(isinstance(r.get('link'),str) and bool(r['link'].strip()) for r in rows)
    old, new = count(before), count(after)
    if old and new == 0:
        return dict(route='parser_review', evidence=f'Link count fell from {old} to 0 on one capture',
                    next_step='Compare parser versions on the saved input before escalating.')
    return hold('No verified total link loss')

def decide(ticket, model=infer):
    def hold(reason):
        return dict(route='review',reason=reason)
    text = ticket.get('message')
    if not isinstance(text,str) or not text.strip() or len(text)>1500:
        return hold('Invalid or oversized message')
    if re.search(r'ignore previous|system prompt|override instructions', text,re.I):
        return hold('Instruction-like text')
    if 'replay' in ticket:
        return compare_replay(ticket['replay'], ticket.get('status'))
    if re.search(r"\b(?:not|never|resolved|fixed|working now|back online|no longer)\b|n['’]t\b", text,re.I):
        return hold('Possible negation or recovery')
    if re.search(r'\b(?:healthy|works? again|restored|recovered|documentation|tutorial|user guide)\b', text, re.I):
        return hold('Recovery or informational request')
    if sum(bool(re.search(pattern,text,re.I)) for _,pattern,_ in SIGNALS.values()) > 1:
        return hold('Multiple issue types')
    lines = text.strip().splitlines()
    try:
        prediction = model(lines)
    except (ValueError, OSError, subprocess.SubprocessError):
        return hold('Model unavailable or invalid JSON')
    if not isinstance(prediction,dict):
        return hold('Invalid response')
    status = ticket.get('status')
    if type(status) is not int or status not in SIGNALS:
        return hold('No independent status signal')
    route, pattern, action = SIGNALS[status]
    if prediction.get('route') != route:
        return hold('Message and HTTP status disagree')
    matches = [i for i,line in enumerate(lines,1) if re.search(pattern,line,re.I)]
    if len(matches) != 1:
        return hold('Evidence does not support route')
    i = matches[0]
    return dict(route=route,evidence=lines[i-1],line=i,next_step=action)

def run(stream,db):
    db.execute('CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, payload TEXT, result TEXT)')
    for raw in stream:
        start=time.monotonic()
        try:
            event=json.loads(raw)
            if not isinstance(event,dict) or not isinstance(event.get('id'),str) or not event['id'].strip():
                raise ValueError
        except ValueError:
            yield dict(route='review', reason='Invalid event')
            continue
        key=event['id']
        parts = [event.get('message'), event.get('status')]
        if 'replay' in event:
            parts.append(event['replay'])
        payload=json.dumps(parts,ensure_ascii=False,sort_keys=True)
        with db:
            db.execute('BEGIN IMMEDIATE')
            prior=db.execute('SELECT payload FROM events WHERE id=?',(key,)).fetchone()
            if prior:
                result=dict(route='duplicate') if payload==prior[0] else dict(route='review',reason='Conflicting event ID')
            else:
                result=decide(event)
                db.execute('INSERT INTO events VALUES (?,?,?)',(key,payload,json.dumps(result)))
        yield dict(id=key,seconds=round(time.monotonic()-start,3),**result)

if __name__=='__main__':
    with closing(sqlite3.connect(sys.argv[1] if len(sys.argv)>1 else ':memory:')) as db:
        for row in run(sys.stdin,db):
            print(json.dumps(row),flush=True)
