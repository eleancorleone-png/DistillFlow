"""F03 disposable memory world; no external packages; run python simulation.py."""
import copy, hashlib, json, random, time, platform
from pathlib import Path

SEEDS = (17, 29, 43)
NAMES = ("岑", "禾", "阮", "石", "澄", "樟", "柳", "砚")
KINDS = ("craft", "care", "kin", "witness")
POLICIES = ("market", "mutual", "archive")
FORK = 4
END = 12
def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",",":"))
def digest(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()
def init(seed):
    rng = random.Random(seed)
    people = []
    for i in range(8):
        people.append(dict(name=NAMES[i], town=i//4, grain=rng.randint(1,7),
                           altruism=rng.randint(0,4), attachment=rng.randint(1,4),
                           trust=2, hardship=0, memory=[]))
    kinds = {}
    for j in range(24):
        k = KINDS[j%4]
        kinds[j] = k
        # The two towns specialize differently; individuals unequal.
        target = rng.choice((0,0,1,2,4,5) if k=="craft" else
                            (0,1,2,3,4,5,6,7))
        people[target]["memory"].append(j)
    return dict(people=people, policy="market", vault=[], kinds=kinds)
def count(p,k,kinds):
    return sum(kinds[x]==k for x in p["memory"])
def check(s):
    all_ids = s["vault"] + [m for p in s["people"] for m in p["memory"]]
    assert sorted(all_ids)==list(range(24))
    assert all(p["grain"]>=0 and 0<=p["trust"]<=5 for p in s["people"])
def step(s, seed, year, imposed=None):
    p, kinds = s["people"], s["kinds"]
    rng = random.Random(seed*10007+year)
    shock = [rng.choice((0,0,1,2,3)) for _ in range(2)]
    if imposed: s["policy"]=imposed
    policy = s["policy"]
    events=[]
    need=[]
    for i,a in enumerate(p):
        a["grain"] += 1+count(a,"craft",kinds)
        cost = max(1,3+shock[a["town"]]-count(a,"care",kinds))
        need.append(cost)
    # One decision per person in fixed seeded order. Offers accepted by a buyer
    # only if they can afford and value a memory; mutual aid uses donor willingness.
    order=list(range(8)); rng.shuffle(order)
    for i in order:
        a=p[i]
        shortage=max(0,need[i]-a["grain"])
        kin=count(a,"kin",kinds)
        if policy=="market" and shortage and a["memory"]:
            # Higher attachment protects kin until hardship forces a sale.
            m=min(a["memory"],key=lambda m:( (a["attachment"]+2 if kinds[m]=="kin" else 2 if kinds[m]=="craft" else 1),m))
            buyers=[j for j,b in enumerate(p) if i!=j and b["grain"]>=need[j]+2
                    and count(b,kinds[m],kinds)<2]
            if buyers:
                j=max(buyers,key=lambda j:(p[j]["grain"]-need[j],-j))
                p[j]["grain"]-=2; a["grain"]+=2
                a["memory"].remove(m); p[j]["memory"].append(m)
                a["trust"]=max(0,a["trust"]-1)
                events.append([i,"sell",j,m,2])
            else: events.append([i,"no_buyer"])
        elif policy=="mutual" and a["grain"]-need[i]>=2 and a["altruism"]+a["trust"]>=4:
            recipients=[j for j in range(8) if j!=i and p[j]["grain"]<need[j]]
            if recipients:
                j=max(recipients,key=lambda j:(need[j]-p[j]["grain"],-j))
                a["grain"]-=2; p[j]["grain"]+=2
                p[j]["trust"]=min(5,p[j]["trust"]+1)
                events.append([i,"give_grain",j,2])
            else: events.append([i,"no_recipient"])
        elif policy=="archive" and count(a,"witness",kinds) and not s["vault"]==list(range(24)):
            m=next(m for m in a["memory"] if kinds[m]=="witness")
            a["memory"].remove(m); s["vault"].append(m)
            a["trust"]=max(0,a["trust"]-1)
            events.append([i,"levy",-1,m])
        else: events.append([i,"keep"])
    # Public administration distributes food already produced by residents.
    if policy=="archive" and len(s["vault"])>=2:
        j=min(range(8),key=lambda j:(p[j]["grain"]-need[j],j))
        donors=[i for i in range(8) if i!=j and p[i]["grain"]>need[i]+2]
        if donors and p[j]["grain"]<need[j]:
            i=max(donors,key=lambda i:(p[i]["grain"]-need[i],-i))
            p[i]["grain"]-=1; p[j]["grain"]+=1
            events.append([i,"tax_grain",j,1])
    votes=[]
    for i,a in enumerate(p):
        shortage=max(0,need[i]-a["grain"])
        a["grain"]=max(0,a["grain"]-need[i])
        a["hardship"]+=shortage
        # Experience affects later votes, not only static personality.
        if shortage: a["trust"]=max(0,a["trust"]-1)
        preference = {
            "market": min(a["grain"],6)+count(a,"craft",kinds)-shortage*2,
            "mutual": a["altruism"]+a["trust"]+shortage*2,
            "archive": 2+len(s["vault"])+count(a,"witness",kinds)-a["attachment"]-(2 if a["trust"]==0 else 0)}
        votes.append(max(POLICIES,key=lambda k:preference[k]))
    winner=max(POLICIES,key=lambda k:(votes.count(k),k==policy))
    s["policy"]=winner
    check(s)
    return dict(year=year,shock=shock,policy=policy,next=winner,votes=votes,need=need,events=events,
                state=[[a["grain"],a["trust"],a["hardship"],sorted(a["memory"])] for a in p],
                vault=sorted(s["vault"]))
def run():
    output={"seeds":SEEDS,"fork_after":FORK,"end_year":END,"state_columns":["grain","trust","cumulative_hardship","memory_ids"],"runs":[]}
    for seed in SEEDS:
        s=init(seed); check(s)
        initial=copy.deepcopy(s)
        shared=[step(s,seed,t) for t in range(1,FORK+1)]
        branches={}
        for policy in POLICIES:
            b=copy.deepcopy(s)
            branches[policy]=[step(b,seed,t,policy if t==FORK+1 else None) for t in range(FORK+1,END+1)]
        output["runs"].append(dict(seed=seed,initial=initial,shared=shared,fork_sha256=digest(s),branches=branches))
    return output
if __name__=="__main__":
    t=time.perf_counter(); raw=run(); elapsed=time.perf_counter()-t
    t=time.perf_counter(); replay=run(); replay_s=time.perf_counter()-t
    assert canonical(raw)==canonical(replay)
    for r in raw["runs"]:
        for t in range(END-FORK):
            assert len({tuple(v[t]["shock"]) for v in r["branches"].values()})==1
    receipt=dict(python=platform.python_version(),dependencies="stdlib only",execution_seconds=elapsed,
                 replay_seconds=replay_s,raw_sha256=digest(raw),replay_equal=True,
                 memory_checks=len(SEEDS)*(1+FORK+len(POLICIES)*(END-FORK))*2,
                 common_shock_checks=len(SEEDS)*(END-FORK))
    Path("raw-results.json").write_text(canonical(raw)+"\n",encoding="utf-8")
    Path("run-receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps(receipt,indent=2))
