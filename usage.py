# Sum Claude Code transcript token usage per session file.
# usage: python3 -I usage.py <~/.claude/projects/<project-dir>> <ISO local datetime: only files modified after this>
import json, sys, os, glob, datetime
rows=[]
for p in sorted(glob.glob(sys.argv[1]+'/*.jsonl'), key=os.path.getmtime):
    if os.path.getmtime(p) < datetime.datetime.fromisoformat(sys.argv[2]).timestamp(): continue
    seen={}; first=None; last=None; models=set(); firstuser=None
    with open(p) as f:
        for line in f:
            try: o=json.loads(line)
            except: continue
            ts=o.get('timestamp')
            if ts:
                first=first or ts; last=ts
            if o.get('type')=='user' and firstuser is None:
                c=o.get('message',{}).get('content')
                if isinstance(c,str): firstuser=c[:90]
                elif isinstance(c,list):
                    for b in c:
                        if isinstance(b,dict) and b.get('type')=='text': firstuser=b['text'][:90]; break
            if o.get('type')=='assistant':
                m=o.get('message',{}); u=m.get('usage'); 
                if u: seen[m.get('id')]=u; models.add(m.get('model'))
    inp=sum(u.get('input_tokens',0) for u in seen.values())
    cc=sum(u.get('cache_creation_input_tokens',0) for u in seen.values())
    cr=sum(u.get('cache_read_input_tokens',0) for u in seen.values())
    out=sum(u.get('output_tokens',0) for u in seen.values())
    rows.append((first,last,os.path.basename(p)[:8],','.join(sorted(x or '?' for x in models)),len(seen),inp,cc,cr,out,(firstuser or '').replace('\n',' ')))
print("first_utc            last_utc             file     model                      msgs   input  cache_w   cache_r   output  first_user_msg")
for r in rows: print(f"{(r[0] or '')[11:19]:>8}  {(r[1] or '')[11:19]:>8}  {r[2]}  {r[3]:<26} {r[4]:>4} {r[5]:>8} {r[6]:>8} {r[7]:>9} {r[8]:>8}  {r[9]}")
