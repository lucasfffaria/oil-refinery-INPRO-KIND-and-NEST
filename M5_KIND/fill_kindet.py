# -*- coding: utf-8 -*-
"""
fill_kindet.py -- fills a copy of the official KIND-ET spreadsheet (IAEA) by editing the XML of the
input cells, without opening and re-saving the file with openpyxl (which would delete the charts).

Only touches the cells that the template reserves for the user: titles, scores, MIN/MAX, weights,
shape and domain of the value functions, titles and formulas of the scores by objective and by area
(the template asks "please, enter titles & specify formulas") and the sensitivity cases.
The file is saved with fullCalcOnLoad: Excel recalculates everything on opening.
"""
import os
import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

SHEETS = {"perf": "xl/worksheets/sheet1.xml", "wf": "xl/worksheets/sheet2.xml",
          "vf": "xl/worksheets/sheet3.xml", "rank": "xl/worksheets/sheet4.xml",
          "ws": "xl/worksheets/sheet5.xml", "vfs": "xl/worksheets/sheet6.xml"}
ALT_COLS = ["G", "H", "I", "J", "K"]          # NES-1..NES-5 in the performance table
VF_COLS = ["J", "K", "L", "M", "N"]           # values of each NES in the value-function sheet
RANK_COLS = ["B", "C", "D", "E", "F"]
FIRST, LAST = 2, 16                            # indicator rows in the template (15)


def find_template(root):
    """Empty KIND-ET spreadsheet (IAEA; not redistributed with this material). Search order: variable
    KINDET_TEMPLATE, a copy in this folder (KIND-ET_limpa.xlsx or template.xlsx) and the original in
    ../../Ferramentas_IAEA/KIND-ET."""
    root = Path(root).resolve()
    env = os.environ.get("KINDET_TEMPLATE")
    cands = [Path(env)] if env else []
    cands += [root / "KIND-ET_limpa.xlsx", root / "template.xlsx",
              root.parents[1] / "Ferramentas_IAEA" / "KIND-ET" / "KIND-ET_(edited).xlsx"]
    for p in cands:
        if p.exists():
            return p
    raise FileNotFoundError("empty KIND-ET spreadsheet not found (set KINDET_TEMPLATE or copy it "
                            "as M5_KIND/KIND-ET_limpa.xlsx)")


class Book:
    def __init__(self, path):
        with zipfile.ZipFile(path) as z:
            self.names = z.namelist()
            self.data = {n: z.read(n) for n in self.names}
        sst = self.data["xl/sharedStrings.xml"].decode("utf-8")
        self.sst_head = sst[:sst.index("<si>")]
        self.strings = [re.sub(r"<[^>]+>", "", m) for m in re.findall(r"<si>(.*?)</si>", sst, re.S)]
        self.raw_si = re.findall(r"<si>.*?</si>", sst, re.S)
        self.xml = {k: self.data[v].decode("utf-8") for k, v in SHEETS.items()}

    def sidx(self, text):
        for i, s in enumerate(self.strings):
            if s == escape(text):
                return i
        self.strings.append(escape(text))
        self.raw_si.append(f'<si><t xml:space="preserve">{escape(text)}</t></si>')
        return len(self.strings) - 1

    # ------------------------------------------------ cells
    @staticmethod
    def _col_num(ref):
        col = re.match(r"[A-Z]+", ref).group(0)
        n = 0
        for ch in col:
            n = n * 26 + ord(ch) - 64
        return n

    def _set(self, sheet, ref, inner, t=None):
        s = self.xml[sheet]
        pat = re.compile(r'<c r="%s"(?P<attrs>[^>]*?)(?:/>|>(?P<body>.*?)</c>)' % ref, re.S)
        m = pat.search(s)
        if m:
            sm = re.search(r'\ss="(\d+)"', m.group("attrs"))
            style = f' s="{sm.group(1)}"' if sm else ""
            tt = f' t="{t}"' if t else ""
            new = f'<c r="{ref}"{style}{tt}/>' if inner is None else f'<c r="{ref}"{style}{tt}>{inner}</c>'
            self.xml[sheet] = s[:m.start()] + new + s[m.end():]
            return
        # missing cell: insert it in the row, in column order
        row = int(re.search(r"\d+", ref).group(0))
        rm = re.search(r'<row r="%d"[^>]*>(.*?)</row>' % row, s, re.S)
        if not rm:
            raise KeyError(f"row {row} missing in {sheet}")
        tt = f' t="{t}"' if t else ""
        new = f'<c r="{ref}"{tt}/>' if inner is None else f'<c r="{ref}"{tt}>{inner}</c>'
        cells = list(re.finditer(r'<c r="([A-Z]+\d+)"', rm.group(0)))
        pos = rm.end(1)
        for c in cells:
            if self._col_num(c.group(1)) > self._col_num(ref):
                pos = rm.start() + c.start()
                break
        self.xml[sheet] = s[:pos] + new + s[pos:]

    def text(self, sheet, ref, value):
        self._set(sheet, ref, f"<v>{self.sidx(value)}</v>", t="s")

    def num(self, sheet, ref, value):
        self._set(sheet, ref, f"<v>{repr(float(value))}</v>")

    def formula(self, sheet, ref, f):
        self._set(sheet, ref, f"<f>{escape(f)}</f><v>0</v>")

    def clear(self, sheet, ref):
        self._set(sheet, ref, None)

    # ------------------------------------------------ saving
    def save(self, out):
        refs = sum(len(re.findall(r'<c r="[A-Z]+\d+"[^>]*\st="s"', x)) for x in self.xml.values())
        other = [n for n in self.names if n.startswith("xl/worksheets/sheet") and n not in SHEETS.values()]
        refs += sum(len(re.findall(r'<c r="[A-Z]+\d+"[^>]*\st="s"', self.data[n].decode("utf-8"))) for n in other)
        head = re.sub(r'count="\d+"', f'count="{refs}"', self.sst_head)
        head = re.sub(r'uniqueCount="\d+"', f'uniqueCount="{len(self.raw_si)}"', head)
        self.data["xl/sharedStrings.xml"] = (head + "".join(self.raw_si) + "</sst>").encode("utf-8")
        for k, v in SHEETS.items():
            self.data[v] = self.xml[k].encode("utf-8")
        wb = self.data["xl/workbook.xml"].decode("utf-8")
        if "fullCalcOnLoad" not in wb:
            wb = re.sub(r"<calcPr([^>]*)/>", r'<calcPr\1 fullCalcOnLoad="1"/>', wb)
        self.data["xl/workbook.xml"] = wb.encode("utf-8")
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for n in self.names:
                z.writestr(n, self.data[n])


def fill(root, ind, alts, w_base, w_mod, vf_exp_power=-2.0, out_name="KIND-ET_SMR_refinery.xlsx"):
    root = Path(root)
    b = Book(find_template(root))
    n = len(ind)
    assert n <= LAST - FIRST + 1
    for a, col in enumerate(ALT_COLS):
        b.text("perf", f"{col}1", alts[a])
    for k in range(LAST - FIRST + 1):
        r = FIRST + k
        if k < n:
            i = ind[k]
            b.text("perf", f"A{r}", i["obj"])
            b.text("perf", f"B{r}", i["area"])
            b.text("perf", f"C{r}", i["title"])
            b.text("perf", f"D{r}", i["abbr"])
            if i["dom"] == "global":
                b.num("perf", f"E{r}", i["lo"])
                b.num("perf", f"F{r}", i["hi"])
            else:
                b.clear("perf", f"E{r}")
                b.clear("perf", f"F{r}")
            for a, col in enumerate(ALT_COLS):
                b.num("perf", f"{col}{r}", i["vals"][a])
            bb, dd, ff = w_base[k]
            b.num("wf", f"B{r}", bb)
            b.num("wf", f"D{r}", dd)
            b.num("wf", f"F{r}", ff)
            bb, dd, ff = w_mod[k]
            b.num("ws", f"B{r}", bb)
            b.num("ws", f"D{r}", dd)
            b.num("ws", f"F{r}", ff)
            b.text("vf", f"D{r}", i["goal"])
            b.text("vf", f"E{r}", "lin")
            b.num("vf", f"F{r}", 1)
            b.text("vf", f"G{r}", i["dom"])
            b.text("vfs", f"C{r}", "exp")
            b.num("vfs", f"D{r}", vf_exp_power)
        else:
            for col in "ABCD":
                b.text("perf", f"{col}{r}", "–")     # unused row
    # scores by objective (rows 4-6) and by area (rows 8-13) in the results sheet
    objs, areas = [], []
    for i in ind:
        if i["obj"] not in objs:
            objs.append(i["obj"])
        if i["area"] not in areas:
            areas.append(i["area"])
    assert len(objs) <= 3 and len(areas) <= 6

    def score_formula(rows, vcol):
        return "+".join(f"'Weighting factors'!$G${r}*'Single-attr. value functions'!{vcol}{r}" for r in rows)
    for gi, (names, key, first_row, nmax) in enumerate(((objs, "obj", 4, 3), (areas, "area", 8, 6))):
        for j in range(nmax):
            r = first_row + j
            if j < len(names):
                rows = [FIRST + k for k, i in enumerate(ind) if i[key] == names[j]]
                b.text("rank", f"A{r}", names[j])
                for c, vc in zip(RANK_COLS, VF_COLS):
                    b.formula("rank", f"{c}{r}", score_formula(rows, vc))
            else:
                b.clear("rank", f"A{r}")
                for c in RANK_COLS:
                    b.clear("rank", f"{c}{r}")
    # alternative names on two lines in the results sheets (only column width and row height)
    r4 = b.xml["rank"]
    r4 = r4.replace('<col min="2" max="16384" width="9.140625" style="7"/>',
                    '<col min="2" max="6" width="12.7109375" style="7" customWidth="1"/>'
                    '<col min="7" max="16384" width="9.140625" style="7"/>')
    r4 = re.sub(r'(<row r="1" [^>]*?)ht="[^"]*"', r'\1ht="31.5"', r4, count=1)
    b.xml["rank"] = r4
    r6 = b.xml["vfs"]
    r6 = r6.replace('<col min="2" max="2" width="10.85546875" customWidth="1"/><col min="4" max="4" width="11.7109375" customWidth="1"/>',
                    '<col min="2" max="6" width="18.7109375" customWidth="1"/>')
    b.xml["vfs"] = r6
    out = root / out_name
    b.save(out)
    return out
