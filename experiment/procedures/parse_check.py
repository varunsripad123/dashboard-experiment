#!/usr/bin/env python3
"""What a SQL parser (sqlglot, MySQL dialect) makes of openSIS's stored procedures and functions.

For each routine: does the parser read the routine as a whole, and if its body is cut into single statements
by hand (a crude split on ";"), how many are data statements it can read (a SELECT, INSERT, UPDATE or DELETE,
possibly sitting inside an IF or WHILE), how many are control flow only (variables, IF, loops, cursors,
RETURN), and how many it cannot read. "tables" is what the parser reports those data statements touch.
Usage: python3 parse_check.py"""
import logging, os, re
import sqlglot
from sqlglot import exp

logging.getLogger("sqlglot").setLevel(logging.ERROR)
HERE = os.path.dirname(os.path.abspath(__file__))
TEST = {"CALC_GPA_MP", "SET_CLASS_RANK_MP", "ATTENDANCE_CALC_BY_DATE", "isDateInMarkingPeriodWorkingDates", "CALC_MISSING_ATTENDANCE"}
CONTROL = r"(DECLARE|IF|ELSEIF|ELSE|END IF|WHILE|END WHILE|OPEN|FETCH|CLOSE|RETURN|SET|BEGIN|END)\b"


def kind(tree):
    return "not understood" if tree is None or isinstance(tree, (exp.Command, exp.Alias)) else type(tree).__name__


def main():
    text = open(os.path.join(HERE, "tmp", "routines.sql")).read()
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = "\n".join(l for l in text.split("\n") if not l.strip().startswith("--"))
    print(f"{'routine':36} {'lines':>5}  {'whole routine':16} {'statements':>10} {'data, read':>10} {'control flow':>12} {'not read':>8}  in the test")
    tot = [0, 0, 0, 0]
    for block in re.findall(r"DELIMITER \$\$(.*?)\$\$", text, re.S):
        name = re.search(r"CREATE (?:PROCEDURE|FUNCTION)\s+`?(\w+)`?", block).group(1)
        try:
            whole = kind(sqlglot.parse_one(block, read="mysql"))
            if whole == "Create" and not sqlglot.parse_one(block, read="mysql").find(exp.Select): whole = "header only"
        except sqlglot.errors.SqlglotError:
            whole = "parse error"
        body = block[re.search(r"\bBEGIN\b", block).end():block.rindex("END")]
        stmts = [s.strip() for s in body.split(";") if s.strip()]
        data = control = unread = 0
        tables = set()
        for s in stmts:
            s2 = re.sub(r"^(THEN|DO|ELSE)\s+", "", s, flags=re.I)
            if re.match(CONTROL, s2, re.I) and not re.match(r"(IF|ELSEIF|WHILE)\b.*\b(THEN|DO)\s+(SELECT|INSERT|UPDATE|DELETE)", s2, re.I | re.S):
                control += 1; continue
            s2 = re.sub(r"^(IF|ELSEIF|WHILE)\b.*?\b(THEN|DO)\s+(?=SELECT|INSERT|UPDATE|DELETE|CREATE|DROP)", "", s2, flags=re.I | re.S)
            try:
                t = sqlglot.parse_one(s2, read="mysql")
                if kind(t) == "not understood": unread += 1
                else:
                    data += 1; tables |= {x.name.lower() for x in t.find_all(exp.Table)}
            except sqlglot.errors.SqlglotError:
                unread += 1
        for i, v in enumerate((len(stmts), data, control, unread)): tot[i] += v
        print(f"{name:36} {len(block.strip().splitlines()):>5}  {whole:16} {len(stmts):>10} {data:>10} {control:>12} {unread:>8}  {'yes' if name in TEST else ''}")
        if name in TEST: print(f"{'':36}        tables: {', '.join(sorted(tables))}")
    print(f"{'all 14 routines':36} {'':>5}  {'':16} {tot[0]:>10} {tot[1]:>10} {tot[2]:>12} {tot[3]:>8}")


if __name__ == "__main__":
    main()
