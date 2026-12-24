"""Independent SciPy HiGHS LP reference for JS engine; synthetic only.
Run: python test_reference.py (requires numpy, scipy, Node.js).
"""
import json, pathlib, subprocess, numpy as np
from scipy.optimize import linprog
ROOT=pathlib.Path(__file__).resolve().parent
d=json.loads((ROOT/"scenario.json").read_text())
def reference(data,mode):
    p=data["periods"]; sources=data["sources"]
    F=np.zeros((5,4)); costs=[]
    for j,s in enumerate(sources):
        r=s["rate"]/100; fee=s["fee"]/100
        F[p.index(s["draw"]),j]+=1-fee
        if s["maturity"] in p:
            F[p.index(s["maturity"]),j]-=1+r*(s["maturity"]-s["draw"])/12
        if j==2: F[p.index(12),j]-=r
        costs.append(fee+r*(min(12,s["maturity"])-s["draw"])/12)
    cf=np.array([data["opening"]+np.cumsum(np.array(s["inflows"])-s["outflows"]) for s in data["scenarios"]])
    C=F.cumsum(axis=0)
    rhs=(cf[0] if mode=="base" else cf.min(axis=0))-data["buffers"]
    return linprog(costs,A_ub=-C,b_ub=rhs,bounds=[(s["min"],s["max"]) for s in sources],method="highs"),cf,C
def js(data,mode):
    script="const {optimize}=require('./engine.js');const d=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(optimize(d,process.argv[1])));"
    return json.loads(subprocess.check_output(["node","-e",script,mode],input=json.dumps(data).encode(),cwd=ROOT))
def run():
    from copy import deepcopy
    rng=np.random.default_rng(12)
    cases=[d]
    tight=deepcopy(d);tight["sources"][2]["max"]=0;cases.append(tight)
    zero=deepcopy(d);zero["sources"][0]["fee"]=0;cases.append(zero)
    lower=deepcopy(d);lower["sources"][1]["min"]=80;cases.append(lower)
    for _ in range(18):
        z=deepcopy(d)
        for s in z["sources"]:
            s["fee"]=float(rng.uniform(0,0.5));s["rate"]=float(rng.uniform(1,5));s["max"]=float(rng.uniform(100,850))
        z["scenarios"][2]["outflows"][3]=float(rng.uniform(0,250))
        z["buffers"]=rng.uniform(50,150,5).tolist()
        cases.append(z)
    n=0
    for z in cases:
        for mode in ("base","robust"):
            res,cf,C=reference(z,mode);actual=js(z,mode)
            if not res.success: assert res.status==2 and actual is None,(res.message,actual)
            else:
                assert actual and actual["feasible"]
                assert abs(actual["cost"]-res.fun)<1e-6,(actual,res.fun)
                assert np.allclose(actual["cash"],cf+C@np.array(actual["x"]),atol=1e-6)
                cash=np.array(actual["cash"])-(z["buffers"])
                assert (cash if mode=="robust" else cash[0]).min()>=-1e-6
            n+=1
    print(f"{n} JS vs SciPy cases passed (including infeasible cases)")
if __name__=="__main__": run()
