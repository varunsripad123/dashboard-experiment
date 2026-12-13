"""Runs one method of the original program for one window and saves the result as CSV. See run_original.py for
what is done around the original code. The original crashes when its query returns no rows (it reads the first
row to get the column names); that crash is recorded here as an empty file."""
import os, sys, types
sys.modules["xlwings"] = types.ModuleType("xlwings")
from dgs_fiscal.etl.aging_report.main import AgingReport
from dgs_fiscal.systems.citibuy import CitiBuy

name, window, out = sys.argv[1:4]
report = AgingReport.__new__(AgingReport)
report.citibuy = CitiBuy(conn_url=os.environ["CITIBUY_URL"])
try:
    df = {"dgs-invoices": report.get_citibuy_data, "dgs-receipt-queue": report.get_receipt_queue}[name](int(window))
    df.to_csv(out, index=False, date_format="%Y-%m-%d %H:%M:%S")
except IndexError:
    open(out, "w").write("")
