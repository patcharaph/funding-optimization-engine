"""Independent SciPy HiGHS check of engine_v2.js; synthetic only.
Every scenario gets its own variables and non-anticipativity is imposed as explicit equality constraints
(the JS engine merges tree nodes instead), and all cash flows are replayed here from the raw draws.
Run: python test_reference_v2.py (requires numpy, scipy, Node.js).
"""
import json, pathlib, subprocess, numpy as np
from copy import deepcopy
from scipy.optimize import linprog, brentq
ROOT = pathlib.Path(__file__).resolve().parent
D = json.loads((ROOT / "scenario_v2.json").read_text())
V1 = json.loads((ROOT / "scenario.json").read_text())

def node(expr, payload):
    script = "const e=require('./engine_v2.js');const p=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(%s));" % expr
    r = subprocess.run(["node", "-e", script], input=json.dumps(payload).encode(), cwd=ROOT, capture_output=True)
    assert r.returncode == 0, r.stderr.decode()
    return json.loads(r.stdout)

def shock(z, t):
    on = z["from"] <= t <= z["to"]
    return (z["rollover"] / 100, z["availability"] / 100, z["rateShift"]) if on else (1.0, 1.0, 0.0)

def ledger(d, z, i, t, roll):
    """Per unit drawn: cash by bucket, principal outstanding by bucket, horizon cost, accrued unpaid interest."""
    s, H = d["sources"][i], d["horizon"]
    T = [u for u in d["periods"] if u <= H]
    r = max(0, s["rate"] + shock(z, t)[2]) / 100
    fee = (s["rolloverFee"] if roll else s["fee"]) / 100
    end = t + s["tenor"]
    dates = list(range(t + s["coupon"], end + 1, s["coupon"])) if s["coupon"] else [end]
    each = r * (s["coupon"] or s["tenor"]) / 12
    cash, paid = np.zeros(len(T)), 0.0
    cash[T.index(t)] += 1 - fee
    for u in dates:
        if u <= H: cash[T.index(u)] -= each; paid += each
    if end <= H: cash[T.index(end)] -= 1
    interest = r * (min(end, H) - t) / 12
    return cash, np.array([float(t <= u < end) for u in T]), fee + interest, interest - paid

def reference(d, ks):
    T = [u for u in d["periods"] if u <= d["horizon"]]; S = d["sources"]
    index = {(k, i, t, roll): n for n, (k, i, t, roll) in enumerate((k, i, t, roll) for k in ks for i in range(len(S)) for t in T for roll in (0, 1))}
    n = len(index) + 1; A, b, E, bounds = [], [], [], [(0, 0)] * (n - 1) + [(0, None)]
    cost = {k: np.zeros(n) for k in ks}
    for k in ks:
        z = d["scenarios"][k]; cashrow = np.zeros((len(T), n)); out = np.zeros((len(S), len(T), n))
        for i, s in enumerate(S):
            for t in T:
                roll_ok, avail, _ = shock(z, t)
                if s["committed"]: roll_ok, avail = 1.0, 1.0
                cap = s["max"] * avail if s["drawFrom"] <= t <= s["drawTo"] and not (s["rollover"] and roll_ok < 1) else 0
                bounds[index[k, i, t, 0]] = (0, cap)
                bounds[index[k, i, t, 1]] = (0, None if s["rollover"] else 0)
                row = np.zeros(n); row[index[k, i, t, 1]] = 1
                if t - s["tenor"] in T:
                    for q in (0, 1): row[index[k, i, t - s["tenor"], q]] -= roll_ok
                A.append(row); b.append(0)
                for q in (0, 1):
                    v = index[k, i, t, q]; c, o, total, _ = ledger(d, z, i, t, q)
                    cashrow[:, v] = c; out[i, :, v] = o; cost[k][v] = total
            for j in range(len(T)): A.append(out[i, j]); b.append(s["max"])
        business = d["opening"] + np.cumsum(np.array(z["inflows"]) - z["outflows"])
        C = cashrow.cumsum(axis=0)
        for j in range(len(T)): A.append(-C[j]); b.append(business[j] - d["buffers"][j])
        worst = cost[k].copy(); worst[-1] = -1; A.append(worst); b.append(0)
    for a, k in enumerate(ks):
        for l in ks[a + 1:]:
            p, q = d["scenarios"][k], d["scenarios"][l]
            for j, t in enumerate(T):
                if p["inflows"][j] != q["inflows"][j] or p["outflows"][j] != q["outflows"][j] or shock(p, t) != shock(q, t): break
                for i in range(len(S)):
                    for r in (0, 1):
                        e = np.zeros(n); e[index[k, i, t, r]] = 1; e[index[l, i, t, r]] = -1; E.append(e)
    eq = dict(A_eq=np.array(E), b_eq=np.zeros(len(E))) if E else {}
    first = np.zeros(n); first[-1] = 1
    r1 = linprog(first, A_ub=np.array(A), b_ub=b, bounds=bounds, method="highs", **eq)
    if not r1.success:
        assert r1.status == 2, r1.message
        return None
    cap = np.zeros(n); cap[-1] = 1
    r2 = linprog(sum(cost.values()) / len(ks), A_ub=np.array(A + [cap]), b_ub=b + [r1.fun + 1e-9], bounds=bounds, method="highs", **eq)
    return r1.fun, r2.fun if r2.success else None

def replay(d, plan, results):
    """Re-derive cash, limits, cost, effective rate and information discipline from the raw draws."""
    T = [u for u in d["periods"] if u <= d["horizon"]]
    for z, draws, res in zip(d["scenarios"], plan, results):
        fin, cost, liquidation = np.zeros(len(T)), 0.0, 0.0
        out = np.zeros((len(d["sources"]), len(T)))
        for v in draws:
            i, t, x, s = v["i"], v["t"], v["amount"], d["sources"][v["i"]]
            c, o, total, accrued = ledger(d, z, i, t, v["roll"])
            fin += x * c; out[i] += x * o; cost += x * total; liquidation += x * (accrued + o[-1])
            ro, av, _ = shock(z, t)
            if s["committed"]: ro = av = 1
            if v["roll"]:
                due = sum(q["amount"] for q in draws if q["i"] == i and q["t"] + s["tenor"] == t)
                assert s["rollover"] and x <= ro * due + 1e-6
            else:
                assert s["drawFrom"] <= t <= s["drawTo"] and x <= s["max"] * av + 1e-6 and not (s["rollover"] and ro < 1)
        assert (out <= np.array([[s["max"]] for s in d["sources"]]) + 1e-6).all()
        cash = d["opening"] + np.cumsum(np.array(z["inflows"][:len(T)]) - z["outflows"][:len(T)] + fin)
        assert np.allclose(cash, res["cash"], atol=1e-5) and abs(cost - res["cost"]) < 1e-6
        assert abs(max(0, -(cash - d["buffers"][:len(T)]).min()) - res["shortfall"]) < 1e-5
        assert abs(out[:, -1].sum() - res["remaining"]) < 1e-6
        assert abs(sum(o["principal"] for o in res["obligations"]) - res["remaining"]) < 1e-6
        if draws:
            fin[-1] -= liquidation
            f = lambda r: sum(a * (1 + r) ** (-t / 12) for a, t in zip(fin, T))
            # Undefined when all borrowing happens in the horizon bucket itself (only a fee, no time elapsed).
            if res["effective"] is None: assert not (fin > 1e-6).any() or f(-0.5) * f(9) > 0
            else: assert abs(brentq(f, -0.5, 9) - res["effective"]) < 1e-8
    for a in range(len(plan)):
        for c in range(a):
            for j, t in enumerate(T):
                p, q = d["scenarios"][a], d["scenarios"][c]
                if p["inflows"][j] != q["inflows"][j] or p["outflows"][j] != q["outflows"][j] or shock(p, t) != shock(q, t): break
                pick = lambda k: {(v["i"], v["roll"]): v["amount"] for v in plan[k] if v["t"] == t}
                x, y = pick(a), pick(c)
                assert all(abs(x.get(m, 0) - y.get(m, 0)) < 1e-6 for m in {*x, *y}), "plan uses future information"

def check(d, modes=("base", "robust")):
    status = []
    for mode in modes:
        r = node("e.optimize(p.d,p.mode)", {"d": d, "mode": mode})
        ks = [0] if mode == "base" else list(range(len(d["scenarios"])))
        ref = reference(d, ks)
        assert r["feasible"] == (ref is not None), (mode, ref, r["infeasible"])
        replay(d, r["plan"], r["scenarios"])
        if ref:
            costs = [r["scenarios"][k]["cost"] for k in ks]
            assert abs(max(costs) - ref[0]) < 1e-6, (mode, max(costs), ref)
            if ref[1] is not None: assert abs(np.mean(costs) - ref[1]) < 1e-5, (mode, np.mean(costs), ref)
        status.append(r["feasible"])
    return status

def v1_as_v2():
    """V1 instruments and data written in V2 terms: one draw date each, no rollover, committed access."""
    d = {k: deepcopy(V1[k]) for k in ("opening", "periods", "buffers")}; d["horizon"] = 12
    d["sources"] = [dict(name=s["name"], tenor=s["maturity"] - s["draw"], rate=s["rate"], fee=s["fee"], rollover=False, rolloverFee=0,
        coupon=12 if s["maturity"] == 36 else 0, committed=True, drawFrom=s["draw"], drawTo=s["draw"], max=s["max"]) for s in V1["sources"]]
    d["scenarios"] = [dict(z, **{"from": 0, "to": 0, "rollover": 100, "availability": 100, "rateShift": 0}) for z in deepcopy(V1["scenarios"])]
    return d

def run():
    # V1 benchmark reproduced by the V2 engine.
    for mode, cost in (("base", 23.287713392), ("robust", 24.313906377)):
        assert abs(node("e.optimize(p.d,p.mode)", {"d": v1_as_v2(), "mode": mode})["scenarios"][0]["cost"] - cost) < 1e-6
    print("V1 base and robust benchmarks reproduced by the V2 engine")

    # Issue example: 3-year bond now versus 1-year loan refinanced with a bond.
    for h, a, b in ((12, 3.30, 3.10), (24, 6.30, 6.10)):
        c = node("e.refinancingChoice(p,100,1,2)", dict(D, horizon=h))
        assert abs(c["A"][0]["cost"] - a) < 1e-9 and abs(c["B"][0]["cost"] - b) < 1e-9
    y = node("e.refinancingChoice(p,100,1,2)", dict(D, horizon=12))
    assert abs(y["A"][0]["simple"] - .033) < 1e-9 and abs(y["A"][0]["effective"] - (103 / 99.7 - 1)) < 1e-9
    assert abs(y["B"][0]["simple"] - .031) < 1e-9 and abs(y["B"][0]["effective"] - (103 / 99.9 - 1)) < 1e-9
    shut = deepcopy(D); shut["horizon"] = 12; shut["scenarios"][2].update({"from": 12, "to": 12, "availability": 0})
    c = node("e.refinancingChoice(p,100,1,2)", shut)
    assert c["A"][2]["missed"] == 0 and abs(c["B"][2]["missed"] - 100) < 1e-9
    print("THB 100m example: A 3.30, B 3.10 in year one; failed refinancing leaves B 100 short")

    # Default data, both horizons.
    for h in (12, 24): assert check(dict(D, horizon=h)) == [True, True]
    # Uncommitted markets shut from M3 and no committed line: robust must be reported infeasible, naming the scenario.
    bad = deepcopy(D); bad["sources"][3]["max"] = 0; bad["sources"][2]["max"] = 300
    r = node("e.optimize(p,'robust')", bad); assert not r["feasible"] and 2 in r["infeasible"] and reference(bad, range(5)) is None
    # Committed access survives the same shock that shuts an uncommitted line.
    one = deepcopy(D); one["scenarios"] = [dict(one["scenarios"][2], availability=0)]
    for s in one["sources"][:3]: s["drawFrom"] = 99
    one["sources"][3].update(drawFrom=0, max=2000); assert check(one, ("robust",)) == [True]
    one["sources"][3].update(committed=False, drawFrom=3); assert check(one, ("robust",)) == [False]

    rng = np.random.default_rng(12); tally = {True: 0, False: 0}
    for q in range(60):
        z = deepcopy(D); z["horizon"] = int(rng.choice([6, 12, 18, 24]))
        for s in z["sources"]:
            s["rate"], s["fee"], s["max"] = float(rng.uniform(1, 6)), float(rng.uniform(0, .6)), float(rng.uniform(100, 900))
            s["rolloverFee"] = float(rng.uniform(0, s["fee"])); s["rollover"] = bool(rng.random() < .6); s["committed"] = bool(rng.random() < .3)
            s["tenor"] = int(rng.choice([3, 6, 12, 18, 36])); s["coupon"] = int(rng.choice([0, 6])) if s["tenor"] % 6 == 0 else 0
            s["drawFrom"] = int(rng.choice([0, 0, 3, 6])); s["drawTo"] = int(rng.choice([6, 12, 24]))
        for s in z["scenarios"][1:]:
            s["from"] = int(rng.choice([3, 6, 9, 12])); s["to"] = int(rng.choice([12, 24]))
            s["rollover"], s["availability"] = int(rng.choice([0, 50, 100])), int(rng.choice([0, 25, 100])); s["rateShift"] = float(rng.choice([-1, 0, 2]))
            s["outflows"][int(rng.integers(1, 9))] = float(rng.uniform(0, 200))
        z["scenarios"][0]["outflows"][0] = float(rng.uniform(500, 1100))
        for s in z["scenarios"][1:]: s["outflows"][0] = z["scenarios"][0]["outflows"][0]
        for f in check(z): tally[f] += 1
    print(f"Random JS vs HiGHS cases passed: {tally[True]} feasible, {tally[False]} infeasible")
if __name__ == "__main__": run()
