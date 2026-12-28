"""Build Funding_Optimization_Verifier_V2.xlsx. Requires openpyxl, Node.js, and desktop Excel with pywin32 (to store calculated values)."""
import json, pathlib, subprocess
from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as L
ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "Funding_Optimization_Verifier_V2.xlsx"
HEAD, YELLOW, TITLE = PatternFill("solid", fgColor="126B87"), PatternFill("solid", fgColor="FFF8DC"), Font(bold=True, size=14)

def rows(d, mode):
    script = "const e=require('./engine_v2.js');const p=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(e.excelRows(p.d,e.optimize(p.d,p.mode))));"
    return json.loads(subprocess.check_output(["node", "-e", script], input=json.dumps({"d": d, "mode": mode}).encode(), cwd=ROOT))

def header(ws, row, first, last):
    for c in range(first, last + 1):
        ws.cell(row, c).fill = HEAD; ws.cell(row, c).font = Font(bold=True, color="FFFFFF")

def build():
    wb = Workbook(); start = wb.active; start.title = "START.HERE"
    for r, t in enumerate(["Funding Strategy Lab V2: Excel verifier", None,
        "1. In Funding_Strategy_Lab_V2.html open the Excel export section and copy all data.",
        "2. Paste once at Web!A1. The block holds the inputs, the plan for each scenario and the Web App results.",
        "3. Read Audit. S1 to S5 recompute every scenario from the pasted plan with ordinary Excel formulas.", None,
        "Audit checks: cost, minimum headroom, simple and effective annual cost, principal at horizon, lender limits, and that no decision uses future information.",
        "The workbook verifies a plan; it does not search for the cheapest one. Optimality is tested against SciPy HiGHS (test_reference_v2.py).",
        "Built-in Solver is limited to 200 decision cells; this model has up to 360, so it is not configured here.",
        "Row positions on Web are fixed. Do not insert rows. Layout: 4 sources, 5 scenarios, 9 quarterly buckets.",
        "THB million. Synthetic data only."], 1):
        start.cell(r, 1, t).alignment = Alignment(wrap_text=True, vertical="top")
    start["A1"].font = TITLE; start.column_dimensions["A"].width = 110

    web = wb.create_sheet("Web")
    for r in rows(json.loads((ROOT / "scenario_v2.json").read_text()), "robust"): web.append(r)
    for r in (8, 14, 21, 33, 107): header(web, r, 1, 11)
    for r in web.iter_rows(min_row=1, max_row=112, max_col=11):
        for c in r:
            if c.row not in (8, 14, 21, 33, 107): c.fill = YELLOW
            if c.row >= 34: c.number_format = "0.000000" if c.row > 107 or c.column > 3 else "0"
    web.column_dimensions["A"].width = 24
    for c in range(2, 12): web.column_dimensions[L(c)].width = 15
    web.freeze_panes = "B1"

    M = [L(c) for c in range(3, 12)]            # C:K hold the nine buckets on S sheets
    for k in range(1, 6):
        ws = wb.create_sheet(f"S{k}"); z = 14 + k; x = L(3 + k); f, t = 20 + 2 * k, 21 + 2 * k
        ws["A1"] = f"=Web!A{z}"; ws["A1"].font = TITLE
        labels = ["Month", "Business net", "Financing net", "Cash balance", "Buffer", "Headroom", "Rollover share", "New-money share", "Rate shift %",
                  *[f"=\"Principal: \"&Web!A{r}" for r in range(9, 13)], "Settled at horizon"]
        for r, v in enumerate(labels, 3): ws.cell(r, 1, v)
        for n, c in enumerate(M):
            w = L(2 + n); prev = M[n - 1] if n else None; flow, out = L(11 + n), L(20 + n)
            on = f"AND({c}$3>=Web!$B${z},{c}$3<=Web!$C${z})"; live = f"{c}$3<=Web!$B$1"
            ws[f"{c}3"] = f"=Web!{w}5"
            ws[f"{c}4"] = f"=IF({live},Web!{w}{f}-Web!{w}{t},0)"
            ws[f"{c}5"] = f"=SUM({flow}22:{flow}93)"
            ws[f"{c}6"] = f"={'Web!$B$2' if n == 0 else prev + '6'}+{c}4+{c}5"
            ws[f"{c}7"] = f"=Web!{w}6"
            ws[f"{c}8"] = f'=IF({live},{c}6-{c}7,"")'
            ws[f"{c}9"] = f"=IF({on},Web!$D${z}/100,1)"
            ws[f"{c}10"] = f"=IF({on},Web!$E${z}/100,1)"
            ws[f"{c}11"] = f"=IF({on},Web!$F${z},0)"
            for s in range(4): ws[f"{c}{12 + s}"] = f"=SUMIFS({out}$22:{out}$93,$A$22:$A$93,{s + 1})"
            # Total cash paid equals cost once the horizon settlement is included.
            ws[f"{c}16"] = f"=IF({c}3=Web!$B$1,{c}5-$N$5-SUM($C$5:$K$5),{c}5)"
        metrics = [("Fees", "=SUMPRODUCT(D22:D93,G22:G93)"), ("Interest", "=SUM(J22:J93)"), ("Horizon cost", "=N3+N4"), ("Minimum headroom", "=MIN(C8:K8)"),
            ("Principal-years", "=SUMPRODUCT((C22:C93<=Web!B1)*D22:D93*(IF(H22:H93<Web!B1,H22:H93,Web!B1)-C22:C93))/12"),
            ("Simple annualized", '=IF(N7>0.000001,N5/N7,"")'), ("Effective annual (IRR)", '=IFERROR((1+IRR(C16:K16,0.008))^(12/(D3-C3))-1,"")'),
            ("Principal at horizon", "=SUMPRODUCT((C3:K3=Web!B1)*C12:K15)"),
            ("Source limit excess", "=MAX(0,MAX(C12:K12)-Web!K9,MAX(C13:K13)-Web!K10,MAX(C14:K14)-Web!K11,MAX(C15:K15)-Web!K12)"),
            ("Lender access excess", "=MAX(AD22:AD93)")]
        for r, (a, v) in enumerate(metrics, 3):
            ws.cell(r, 13, a); ws.cell(r, 14, v).number_format = "0.0000%" if "annual" in a else "0.000000"
        from openpyxl.worksheet.formula import ArrayFormula
        ws["N7"] = ArrayFormula("N7", ws["N7"].value)
        for c, v in enumerate(["Source no.", "Rollover", "Draw month", "Amount", "Shock", "Rate", "Fee", "Repay month", "Coupon months", "Interest to horizon"], 1): ws.cell(21, c, v)
        for n in range(9):
            for col, tag in ((11, "Cash "), (20, "Principal ")): ws.cell(21, col + n, f'="{tag}M"&{M[n]}3')
        ws.cell(21, 29, "Lender allows"); ws.cell(21, 30, "Excess")
        for r in range(22, 94):
            q = r + 12; get = lambda col: f"INDEX(Web!${col}$9:${col}$12,A{r})"
            ws[f"A{r}"], ws[f"B{r}"], ws[f"C{r}"], ws[f"D{r}"] = f"=Web!A{q}", f"=Web!B{q}", f"=Web!C{q}", f"=Web!{x}{q}"
            ws[f"E{r}"] = f"=AND(C{r}>=Web!$B${z},C{r}<=Web!$C${z})"
            ws[f"F{r}"] = f"=MAX(0,{get('C')}+IF(E{r},Web!$F${z},0))/100"
            ws[f"G{r}"] = f"=IF(B{r}=1,{get('F')},{get('D')})/100"
            ws[f"H{r}"] = f"=C{r}+{get('B')}"
            ws[f"I{r}"] = f"={get('G')}"
            ws[f"J{r}"] = f"=IF(C{r}>Web!$B$1,0,D{r}*F{r}*(MIN(Web!$B$1,H{r})-C{r})/12)"
            for n, c in enumerate(M):
                u = f"{c}$3"
                ws[f"{L(11 + n)}{r}"] = (f"=IF({u}>Web!$B$1,0,$D{r}*(IF({u}=$C{r},1-$G{r},0)-IF({u}=$H{r},1,0)-IF(AND({u}>$C{r},{u}<=$H{r}),"
                    f"IF($I{r}=0,IF({u}=$H{r},$F{r}*($H{r}-$C{r})/12,0),IF(MOD({u}-$C{r},MAX(1,$I{r}))=0,$F{r}*$I{r}/12,0)),0)))")
                ws[f"{L(20 + n)}{r}"] = f"=IF(AND({u}<=Web!$B$1,$C{r}<={u},$H{r}>{u}),$D{r},0)"
            ws[f"AC{r}"] = (f"=IF(C{r}>Web!$B$1,0,IF(B{r}=1,{get('E')}*IF(AND(E{r},{get('H')}=0),Web!$D${z}/100,1)*SUMIFS($D$22:$D$93,$A$22:$A$93,A{r},$H$22:$H$93,C{r}),"
                f"IF(AND(C{r}>={get('I')},C{r}<={get('J')}),IF(OR({get('H')}=1,NOT(E{r})),{get('K')},IF(AND({get('E')}=1,Web!$D${z}<100),0,{get('K')}*Web!$E${z}/100)),0)))")
            ws[f"AD{r}"] = f"=MAX(0,D{r}-AC{r})"
        for row in ws.iter_rows(min_row=4, max_row=16, min_col=3, max_col=11):
            for c in row: c.number_format = "#,##0.000"
        for row in ws.iter_rows(min_row=22, max_row=93, min_col=4, max_col=30):
            for c in row: c.number_format = "0.00%" if c.column in (6, 7) else "0" if c.column in (8, 9) else "#,##0.000"
        header(ws, 3, 1, 11); header(ws, 21, 1, 30); ws.column_dimensions["A"].width = 32; ws.column_dimensions["M"].width = 24
        for c in [*range(2, 13), *range(14, 31)]: ws.column_dimensions[L(c)].width = 13
        ws.conditional_formatting.add("C8:K8", FormulaRule(formula=["AND(ISNUMBER(C8),C8<-0.000001)"], font=Font(color="B0302E", bold=True)))
        ws.freeze_panes = "B4"

    info = wb.create_sheet("Information"); info["A1"] = "Decisions that differ before the scenarios can be told apart (must be 0)"; info["A1"].font = TITLE
    for c, v in enumerate(["Scenario", "Scenario"], 1): info.cell(3, c, v)
    info["L2"] = "1 = identical history so far"
    r = 4
    for a in range(1, 6):
        for b in range(a + 1, 6):
            info[f"A{r}"], info[f"B{r}"] = f"=Web!A{14 + a}", f"=Web!A{14 + b}"
            for n, c in enumerate(M):
                w, same = L(2 + n), L(12 + n)
                info[f"{c}3"] = f"=Web!{w}5"; info[f"{same}3"] = f"=Web!{w}5"
                pairs = [f"Web!{w}{20 + 2 * a + q}=Web!{w}{20 + 2 * b + q}" for q in (0, 1)] + [f"S{a}!{c}{q}=S{b}!{c}{q}" for q in (9, 10, 11)]
                info[f"{same}{r}"] = f"=IF(AND({'1' if n == 0 else L(11 + n) + str(r)}=1,{c}$3<=Web!$B$1,{','.join(pairs)}),1,0)"
                xa, xb = f"Web!${L(3 + a)}$34:${L(3 + a)}$105", f"Web!${L(3 + b)}$34:${L(3 + b)}$105"
                info[f"{c}{r}"] = f"={same}{r}*SUMPRODUCT((Web!$C$34:$C$105={c}$3)*ABS({xa}-{xb}))"
                info[f"{c}{r}"].number_format = "0.000000"
            r += 1
    header(info, 3, 1, 20); info.column_dimensions["A"].width = info.column_dimensions["B"].width = 20

    au = wb.create_sheet("Audit", 1); au["A1"] = "Audit: Web App against Excel"; au["A1"].font = TITLE
    au["A3"], au["A4"], au["A5"] = "Verification", "Liquidity in selected mode", "Scenarios short of cash"
    au["B3"] = '=IF(AND(COUNT(D9:D33)+COUNTIF(D9:D33,"n/a")=25,COUNTIF(E9:E33,"CHECK")=0,MAX(B37:C41)<=0.000001,MAX(Information!C4:K13)<=0.000001),"MATCH","CHECK")'
    au["B4"] = '=IF(IF(Web!B3="base",S1!N6,MIN(S1!N6,S2!N6,S3!N6,S4!N6,S5!N6))>=-0.00001,"FEASIBLE","INFEASIBLE")'
    au["B5"] = '=COUNTIF(D37:D41,"SHORT")'
    for c, v in enumerate(["Scenario and measure", "Web App", "Excel", "Difference", "Result"], 1): au.cell(8, c, v)
    r = 9
    for k in range(1, 6):
        for col, name, cell in (("B", "horizon cost", "N5"), ("C", "minimum headroom", "N6"), ("D", "simple annualized", "N8"), ("E", "effective annual", "N9"), ("F", "principal at horizon", "N10")):
            au[f"A{r}"] = f'=Web!A{107 + k}&": {name}"'; au[f"B{r}"] = f'=IF(Web!{col}{107 + k}="","",Web!{col}{107 + k})'; au[f"C{r}"] = f"=S{k}!{cell}"
            au[f"D{r}"] = f'=IF(AND(B{r}="",C{r}=""),"n/a",B{r}-C{r})'
            # Any error or one-sided blank falls through to CHECK. The IRR iteration is accurate to about 1e-7.
            au[f"E{r}"] = f'=IFERROR(IF(D{r}="n/a","OK",IF(ABS(D{r})<=0.00001,"OK","CHECK")),"CHECK")'
            fmt = "0.000000%" if "annual" in name else "#,##0.000000"
            au[f"B{r}"].number_format = au[f"C{r}"].number_format = fmt; au[f"D{r}"].number_format = "0.0E+00"; r += 1
    for c, v in enumerate(["Constraints", "Source limit excess", "Lender access excess", "Liquidity"], 1): au.cell(36, c, v)
    for k in range(1, 6):
        q = 36 + k; au[f"A{q}"], au[f"B{q}"], au[f"C{q}"] = f"=Web!A{14 + k}", f"=S{k}!N11", f"=S{k}!N12"
        au[f"D{q}"] = f'=IF(S{k}!N6>=-0.00001,"OK","SHORT")'
        au[f"B{q}"].number_format = au[f"C{q}"].number_format = "0.000000"
    au["A42"], au["B42"] = "Use of future information", "=MAX(Information!C4:K13)"; au["B42"].number_format = "0.000000"
    header(au, 8, 1, 5); header(au, 36, 1, 4); au.column_dimensions["A"].width = 44
    for c in "BCDE": au.column_dimensions[c].width = 22
    au["B3"].font = au["B4"].font = Font(bold=True, size=12)
    for ref, bad in (("B3", "CHECK"), ("B4", "INFEASIBLE"), ("E9:E33", "CHECK"), ("D37:D41", "SHORT")):
        au.conditional_formatting.add(ref, FormulaRule(formula=[f'{ref.split(":")[0]}="{bad}"'], font=Font(color="B0302E", bold=True)))

    ex = wb.create_sheet("Example"); ex["A1"] = "First-year example: bond now, or bank loan refinanced by a bond at month 12"; ex["A1"].font = TITLE
    for r, row in enumerate([["Amount (editable)", 100], [], ["", "A: bond now", "B: loan, then bond"], ["Upfront fee, month 0", "=B3*Web!D11/100", "=B3*Web!D10/100"],
        ["Interest, months 0 to 12", "=B3*Web!C11/100", "=B3*Web!C10/100"], ["Refinancing fee, month 12", 0, "=B3*Web!D11/100"], ["First-year cost", "=SUM(B6:B8)", "=SUM(C6:C8)"],
        ["Simple annualized", "=B9/$B$3", "=C9/$B$3"], ["Effective annual", "=($B$3+B7+B8)/($B$3-B6)-1", "=($B$3+C7+C8)/($B$3-C6)-1"],
        ["Bond matures in month", "=Web!B11", "=Web!B10+Web!B11"], ["Cash needed if refinancing fails, month 12", "=B7", "=B3+C7"], ["B saves in year one", None, "=B9-C9"]], 3):
        for c, v in enumerate(row, 1): ex.cell(r, c, v).number_format = "0.0000%" if r in (10, 11) and c > 1 else "0" if r == 12 else "#,##0.0000"
    ex["A16"] = "Assumes the loan has a 12-month tenor and the bond pays an annual coupon, as in the default data."
    ex["B3"].fill = YELLOW; header(ex, 5, 1, 3); ex.column_dimensions["A"].width = 42; ex.column_dimensions["B"].width = ex.column_dimensions["C"].width = 22
    wb.active = 1; start.sheet_view.tabSelected = False
    wb.save(OUT)

def excel():
    import win32com.client
    app = win32com.client.DispatchEx("Excel.Application"); app.Visible = False; app.DisplayAlerts = False   # own instance; never touches an open one
    return app

if __name__ == "__main__":
    build(); app = excel()
    try:
        book = app.Workbooks.Open(str(OUT)); app.CalculateFull(); book.Save()
        print("Audit:", book.Worksheets("Audit").Range("B3").Value, book.Worksheets("Audit").Range("B4").Value); book.Close(False)
    finally: app.Quit()
