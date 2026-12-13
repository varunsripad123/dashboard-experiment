"""Calls the original program's two methods on the made-up data and saves what they return, one CSV per window.
The original code is not changed. Two things are done around it:
- AgingReport's constructor also signs in to SharePoint, which is not available here, so the object is made
  without the constructor and given only its database client.
- The database is the MariaDB copy of the tables, not the SQL Server the program was written for.
- xlwings (drives Excel, used by another report in the same package) cannot load on Linux, so an empty
  stand-in is registered for it before the import. Neither method here touches it.
The clock is set from outside (faketime) so "today" is the same day the made-up data was built for."""
import os, sys, types
sys.modules["xlwings"] = types.ModuleType("xlwings")
from dgs_fiscal.etl.aging_report.main import AgingReport
from dgs_fiscal.systems.citibuy import CitiBuy

out = sys.argv[1]
report = AgingReport.__new__(AgingReport)
report.citibuy = CitiBuy(conn_url=os.environ["CITIBUY_URL"])
for window in ["0", "1", "2", "30", "31", "90", "91", "365", "366", "100000"]:
    for name, method in [("dgs-invoices", report.get_citibuy_data), ("dgs-receipt-queue", report.get_receipt_queue)]:
        df = method(int(window))
        df.to_csv(os.path.join(out, f"{name}.{window}.csv"), index=False, date_format="%Y-%m-%d %H:%M:%S")
        print(name, window, len(df), "rows")
