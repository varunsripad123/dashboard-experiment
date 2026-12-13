#!/usr/bin/env python3
"""Made-up data for the legacy tables (database `citibuy`). Every row is invented.
Random but repeatable (fixed seed), plus hand-placed rows for edge cases. All dates are relative to "today".
Usage: python3 make_data.py [YYYY-MM-DD]   (default 2026-12-01)   -> prints SQL"""
import random, sys
TODAY = sys.argv[1] if len(sys.argv) > 1 else "2026-12-01"
r = random.Random(20261213)

def q(v): return "NULL" if v is None else str(v) if isinstance(v, (int, float)) else "'" + str(v).replace("'", "''") + "'"
def when(days, time="00:00:00"):
    return None if days is None else ("DT", days, time)
def sqlv(v):
    if isinstance(v, tuple) and v and v[0] == "DT": return f"TIMESTAMP('{TODAY} {v[2]}') - INTERVAL {v[1]} DAY"
    return q(v)
def ins(table, cols, rows):
    print(f"INSERT INTO {table} ({', '.join(cols)}) VALUES\n" + ",\n".join("(" + ", ".join(sqlv(v) for v in row) + ")" for row in rows) + ";")
def rdate(lo, hi): return when(r.randint(lo, hi), f"{r.randint(0,23):02d}:{r.randint(0,59):02d}:00")
def amt(): return None if r.random() < 0.04 else round(r.uniform(50, 90000), 2)

print("DROP DATABASE IF EXISTS citibuy; CREATE DATABASE citibuy; USE citibuy;")
print(open(__file__.replace("make_data.py", "citibuy_schema.sql")).read())

vendors = [(f"V{i:03d}", f"Vendor {i}", f"Contact {i}", f"contact{i}@example.com", f"(555) 010-{i:04d}") for i in range(1, 41)]
ins("VENDOR", ["VENDOR_NBR", "NAME", "EMA_CONTACT_NAME", "EMA_EMAIL", "EMA_PHONE"], vendors)
locs = [("DGSBM", "DGS - BUILDING MAINTENANCE"), ("DGSFM", "DGS - FLEET MANAGEMENT"), ("DGSFS", "DGS - FISCAL SECTION"), ("DPW01", "DPW - SOLID WASTE"), ("MP", "MAJOR PROJECTS")]
ins("LOCATION", ["LOCATION_NBR", "DESC_TEXT"], locs)

PO_ST = ["3PRS", "3PS", "3PRT", "3PRA", "3PPR", "3PI", "3PCR", "3PCO", "3PCA", "3PXX"]
pos, contracts = [], []
for i in range(1, 121):
    po = f"P{i:05d}"
    agency = r.choices(["DGS", "DPW", "DOT", None], [70, 15, 10, 5])[0]
    for rel in ([0] if r.random() < 0.6 else [0, 1] if r.random() < 0.7 else [0, 1, 2]):
        pos.append((po, rel, agency, r.choice(PO_ST), rdate(0, 900), amt(), f"PO {i}", f"buyer{r.randint(1,5)}", r.choice(locs)[0], r.choice(vendors)[0]))
    k = r.random()
    if k < 0.35: pass                                                     # no contract: open market
    elif k < 0.70: contracts.append((po, 0, "DGS", rdate(400, 900), rdate(-400, 300), amt(), amt()))
    elif k < 0.80: contracts.append((po, 0, "DPW", rdate(400, 900), rdate(-400, 300), amt(), amt()))       # another agency's contract only
    elif k < 0.88: contracts.append((po, 0, "DGS", rdate(400, 900), None, amt(), amt()))                   # DGS contract with no end date
    elif k < 0.95:                                                                                       # DGS and another agency on the same PO
        contracts += [(po, 0, "DGS", rdate(400, 900), rdate(-400, 300), amt(), amt()), (po, 0, "AGY", rdate(400, 900), rdate(-400, 300), amt(), amt())]
    else:                                                                                                # two DGS contract rows for one PO number
        contracts += [(po, 0, "DGS", rdate(400, 900), rdate(-400, 300), amt(), amt()), (po, 1, "DGS", rdate(400, 900), rdate(-400, 300), amt(), amt())]
ins("PO_HEADER", ["PO_NBR", "RELEASE_NBR", "DEPT_NBR_PREFIX_REF", "CURRENT_HDR_STATUS", "PO_DATE", "ACTUAL_COST", "SHORT_DESC", "PURCHASER", "LOC_ID", "VEND_ID"], pos)
ins("BLANKET_CONTROL", ["PO_NBR", "RELEASE_NBR", "DEPT_NBR_PRFX", "BLANKET_BEG_DATE", "BLANKET_END_DATE", "BLANKET_DOLLAR_LIMIT", "BLANKET_DOLLAR_TODATE"], contracts)

INV_ST = ["4II", "4IR", "4IA", "4IP", "4IC", "4IRT"]
EDGE_DAYS = [(0, "00:00:00"), (0, "09:30:00"), (1, "00:00:00"), (1, "23:59:00"), (30, "00:00:00"), (30, "00:00:01"), (31, "12:00:00"),
             (90, "00:00:00"), (90, "08:00:00"), (91, "23:59:59"), (365, "00:00:00"), (365, "10:00:00"), (366, "10:00:00")]
invs = []
for i in range(1, 321):
    po, rel = r.choice(pos)[:2]
    st = r.choices(INV_ST + ["4IX", None, "4ip"], [10, 12, 12, 40, 14, 6, 3, 2, 1])[0]
    mod = when(*r.choice(EDGE_DAYS)) if r.random() < 0.45 else rdate(0, 800) if r.random() < 0.95 else None
    vend = r.choice(vendors)[0] if r.random() < 0.97 else "V999"                 # V999 does not exist
    if r.random() < 0.03: po = "P99999"                                           # purchase order does not exist
    if r.random() < 0.03: rel = 7                                                 # release does not exist for that PO
    invs.append((f"I{i:05d}", po, rel, f"INV-{i:05d}", rdate(0, 900), st, amt(), mod, vend))
invs.append(("I90001", pos[0][0], pos[0][1], "4IA", when(10), "4II", 100.0, when(5), vendors[0][0]))   # invoice NUMBER that looks like a status code
invs.append(("I90002", pos[0][0], pos[0][1], "INV-90002", None, "4IR", None, None, vendors[0][0]))    # blanks everywhere they are allowed
ins("INVOICE_HDR", ["ID", "PO_NBR", "RELEASE_NBR", "INVOICE_NBR", "INVOICE_DATE", "INVOICE_STATUS", "INVOICE_AMT", "UPDATED_DATE", "VENDOR_NBR"], invs)

REC_ST = ["5CA", "5CR", "5CRT", "5CI"]
recs, routes = [], []
for i in range(1, 221):
    po, rel = r.choice(pos)[:2]
    st = r.choices(REC_ST + ["5CX", None], [50, 20, 10, 14, 4, 2])[0]
    mod = when(*r.choice(EDGE_DAYS)) if r.random() < 0.45 else rdate(0, 800) if r.random() < 0.95 else None
    loc = r.choice(locs)[0] if r.random() < 0.94 else r.choice(["NOLOC", None])   # location missing
    agency = r.choices(["DGS", "DPW", None], [75, 20, 5])[0]
    rid = f"R{i:05d}"
    recs.append((rid, po, rel, st, f"owner{r.randint(1,8)}", loc, f"Receipt {i}", agency, rdate(0, 900), rdate(0, 900), mod))
    k = r.random()
    n = 0 if k < 0.08 else 1 if k < 0.45 else 2 if k < 0.80 else 3                # some receipts have no approver at all
    for step in range(1, n + 1):
        routes.append((rid, r.choice(["U", "G"]), f"approver{r.randint(1,9)}", step, None if r.random() < 0.7 else f"proxy{r.randint(1,4)}",
                       rdate(0, 900), None if r.random() < 0.5 else rdate(0, 900)))
    if n and r.random() < 0.12:                                                    # two approvers share the last step
        routes.append((rid, "U", "approver_tie", n, None, rdate(0, 900), None))
recs.append(("R90001", pos[0][0], pos[0][1], "5CR", "owner1", "DGSBM", "5CA", "DGS", when(10), when(10), when(5)))   # description that looks like a status code
routes.append(("R90001", "U", "approver1", 1, None, when(9), None))
ins("RECEIPT_HEADER", ["RECEIPT_ID", "PO_NBR", "RELEASE_NBR", "CURRENT_HDR_STATUS", "RECEIPT_OWNER_ID", "LOCATION_NBR", "SHORT_DESC", "DEPT_NBR_PREFIX", "RECEIPT_DATE", "DATE_CREATED", "DATE_LAST_UPDATED"], recs)
ins("RECEIPT_ROUTING", ["RECEIPT_ID", "RECEIPT_APPROVER_TYPE", "RECEIPT_APPROVER", "ORDER_SEQUENCE", "PROXY_USER_ID", "RECEIPT_REQ_APP_DATE", "APPROVAL_DATE"], routes)
