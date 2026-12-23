import json, statistics
from html import escape
from pathlib import Path

def read(name):
    return [json.loads(s) for s in Path(name+'.jsonl').read_text().splitlines()]

sample, results = read('sample'), read('results')
assert len(sample)==len(results)
seen=set()
cards=[]
scores=[]
for ticket,r in zip(sample,results):
    key=ticket['id']
    assert key==r['id']
    expected='duplicate' if key in seen else ticket['expected']
    route=r['route']
    kind=route if route in ('duplicate','review') else 'suggested'
    if key not in seen:
        scores.append(route==expected)
    seen.add(key)
    note=r.get('reason') or r.get('next_step') or 'Event already processed. No second action.'
    evidence=r.get('evidence','')
    assert not evidence or evidence in ticket['message'].splitlines()
    cards.append(f"""<details class="{kind}"><summary><code>{escape(key)} · HTTP {ticket['status']}</code><strong>{escape(ticket['message'])}</strong><b>{escape(route)}</b></summary>
    <p>{escape(note)}</p><small>Expected {escape(expected)} · {r['seconds']}s {escape(evidence)}</small></details>""")
lat=statistics.median(r['seconds'] for r in results if r['route']!='duplicate')
Path('demo.html').write_text('''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>SignalDesk · Triage replay</title>
<style>body{margin:5vh auto;padding:0 5%;max-width:1000px;background:#f5f5ef;color:#142d2d;font:16px/1.5 system-ui}header{border-bottom:1px solid #a4b7ae;padding-bottom:16px;letter-spacing:2px;font: bold 14px monospace}h1{font-size:clamp(34px,6vw,61px);letter-spacing:-.055em;margin:24px 0 0}article{display:flex;gap:5%;background:#113c39;color:white;padding:20px;border-radius:16px;margin:24px 0}em{display:block;font: bold 30px monospace;color:#aff5b3}button,b{border:none;border-radius:30px;padding:7px 14px;font-weight:600;color:#164c43;background:#d3efdc;cursor:pointer}button{margin:0 4px 10px 0;background:#e1e7e2}button[aria-pressed=true]{background:#113c39;color:white}details{background:white;margin:6px 0;padding:15px;border-radius:10px}summary{display:grid;grid-template-columns:155px 1fr auto;gap:12px;align-items:center;cursor:pointer}code,small{color:#53726c}strong{font-weight:500}.review b{background:#ffebc9;color:#824614}.duplicate b{background:#ebeaf7;color:#494679}p{margin:8px 0}footer{padding:20px 0;color:#46645b}@media(max-width:650px){summary{grid-template-columns:1fr auto}strong{grid-row:2;grid-column:1/-1}article{font-size:12px}em{font-size:22px}}</style>
<header>◈ SIGNALDESK &nbsp; / &nbsp; SUPPORT OPS &nbsp; + &nbsp; MOAAZ AKRAM</header>
<h1>Where should this ticket go?</h1><p>Open a ticket to inspect the decision. This is a recorded on-device run with synthetic data.</p>''' +
f'<article><div><em>{len(seen)}</em>Unique tickets</div><div><em>{sum(scores)}/{len(scores)}</em>Expected decisions</div><div><em>{lat:.2f}s</em>Median per ticket</div><div><em>$0</em>API fees</div></article>'+
''.join(f'<button aria-pressed="{str(k=="all").lower()}" onclick="show(this, &quot;{k}&quot;)">{k.title()}</button>' for k in ['all','suggested','review','duplicate'])+
''.join(cards)+'''<footer>Apple Foundation Models · Python + SQLite · No responses sent</footer>
<script>function show(b,k){document.querySelectorAll("details").forEach(d=>d.hidden=k!=="all"&&!d.classList.contains(k));document.querySelectorAll("button").forEach(t=>t.setAttribute("aria-pressed",t===b))}</script></html>''')
print(sum(scores),len(scores),lat)
