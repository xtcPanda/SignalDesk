"""Read one completed ticket event per line. Output local suggestions only."""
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

def decide(ticket, model=infer):
    def hold(reason):
        return dict(route='review',reason=reason)
    text = ticket.get('message')
    if not isinstance(text,str) or not text.strip() or len(text)>1500:
        return hold('Invalid or oversized message')
    if re.search(r'ignore previous|system prompt|override instructions', text,re.I):
        return hold('Instruction-like text')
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
        payload=json.dumps([event.get('message'),event.get('status')],ensure_ascii=False)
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
    with sqlite3.connect(sys.argv[1] if len(sys.argv)>1 else ':memory:') as db:
        for row in run(sys.stdin,db):
            print(json.dumps(row),flush=True)
