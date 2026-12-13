#!/usr/bin/env python3
"""Builds a second, larger synthetic data set (database fineract_exp2) that the descriptions were NOT written against.
Random but repeatable (fixed seed). Every row is made up. Prints SQL."""
import random
r = random.Random(20261212)
TODAY = "DATE '2026-12-01'"
print("DROP DATABASE IF EXISTS fineract_exp2; CREATE DATABASE fineract_exp2; USE fineract_exp2;")
schema = open(__file__.replace("make_data2.py", "schema.sql")).read().split("USE fineract_exp;")[1]
print(schema)
offices = [(1,'Head Office','.'),(2,'North','.2.'),(3,'South','.3.'),(4,'North City','.2.4.'),(5,'North Rural','.2.5.'),(6,'South Coast','.3.6.'),(25,'East','.25.')]
print("INSERT INTO m_office VALUES " + ",".join(f"({i},'{n}','{h}')" for i,n,h in offices) + ";")
# JPY is configured but has no loans; GBP and CHF have loans but are not configured.
print("INSERT INTO m_organisation_currency VALUES ('USD','US Dollar'),('EUR','Euro'),('KES','Kenyan Shilling'),('JPY','Japanese Yen');")
clients = [(c, r.choice(offices)[0]) for c in range(1, 81)]
print("INSERT INTO m_client VALUES " + ",".join(f"({c},{o})" for c,o in clients) + ";")
def amt(null_ok=True):
    return "NULL" if null_ok and r.random() < 0.04 else str(r.randrange(0, 50000, 250))
loans, arrears = [], []
for i in range(1, 301):
    cur = r.choices(['USD','EUR','KES','GBP','CHF'], [45,25,20,6,4])[0]
    status = r.choices([300,100,200,600,700], [70,6,4,15,5])[0]
    loans.append(f"({i},{r.choice(clients)[0]},'{cur}',{status},{amt()},{amt()},{amt()},{amt()})")
    k = r.random()
    if k < 0.30: continue                                  # no arrears row
    if k < 0.36:   d = "NULL"                              # blank date
    elif k < 0.41: d = f"{TODAY} + INTERVAL {r.randint(1,40)} DAY"   # future date
    elif k < 0.70: d = f"{TODAY} - INTERVAL {r.choice([0,1,29,30,31,59,60,61,89,90,91,179,180,181,359,360,361,362])} DAY"
    else:          d = f"{TODAY} - INTERVAL {r.randint(0,900)} DAY"
    arrears.append(f"({i},{amt()},{amt()},{d})")
print("INSERT INTO m_loan VALUES\n" + ",\n".join(loans) + ";")
print("INSERT INTO m_loan_arrears_aging VALUES\n" + ",\n".join(arrears) + ";")
