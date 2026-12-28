"""Paste Web App results into the V2 workbook in desktop Excel and read its Audit. The file itself is not changed.
Run: python test_excel_v2.py (requires desktop Excel, pywin32, openpyxl, Node.js).
"""
import json
from copy import deepcopy
from build_excel_v2 import ROOT, OUT, excel, rows
D = json.loads((ROOT / "scenario_v2.json").read_text())
def cases():
    for h in (6, 12, 24):
        for m in ("base", "robust"): yield f"default {h}M {m}", dict(D, horizon=h), m, "FEASIBLE"
    z = deepcopy(D); z["sources"][3]["max"] = 0; z["sources"][2]["max"] = 300; yield "no committed line", z, "robust", "INFEASIBLE"
    z = deepcopy(D); z["sources"][1].update(tenor=6, coupon=3); z["sources"][3].update(rollover=True, tenor=18, coupon=6); z["sources"][2].update(tenor=12, coupon=6)
    z["scenarios"][3].update(rateShift=-1, to=12); yield "other tenors and coupons", z, "robust", "FEASIBLE"
    z = deepcopy(D); z["opening"] = 5000; yield "no borrowing", z, "robust", "FEASIBLE"
def run():
    app = excel(); n = 0
    try:
        book = app.Workbooks.Open(str(OUT), 0, True); web, audit = book.Worksheets("Web"), book.Worksheets("Audit")
        def paste(block):
            web.Range("A1:K112").ClearContents()
            web.Range("A1:K112").Value = [[(r[c] if c < len(r) and r[c] != "" else None) for c in range(11)] for r in block + [[]] * (112 - len(block))]
            app.Calculate(); return audit.Range("B3").Value, audit.Range("B4").Value
        for name, d, mode, expected in cases():
            got = paste(rows(d, mode)); n += 1
            assert got == ("MATCH", expected), (name, got, audit.Range("A9:E42").Value)
        ex = book.Worksheets("Example"); paste(rows(D, "robust"))
        assert abs(ex.Range("B9").Value - 3.30) < 1e-9 and abs(ex.Range("C9").Value - 3.10) < 1e-9
        # The audit must notice a wrong result, an oversized draw, and a decision that uses future information.
        bad = rows(D, "robust"); bad[107][1] += .01; assert paste(bad)[0] == "CHECK"
        bad = rows(D, "robust"); bad[33][3] += 400; assert paste(bad)[0] == "CHECK" and audit.Range("B37").Value > 0
        bad = rows(D, "robust"); bad[33][5] += 5; assert paste(bad)[0] == "CHECK" and audit.Range("B42").Value > 4
        book.Close(False)
    finally: app.Quit()
    print(f"{n} plans verified in desktop Excel; 3 corrupted plans rejected")
if __name__ == "__main__": run()
