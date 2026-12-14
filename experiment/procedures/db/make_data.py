#!/usr/bin/env python3
"""Prints made-up school data as SQL for openSIS's own tables. Nothing here comes from a real school.
Book A: two working schools and one closed one. Book B: the two working schools only, other random draws,
and the second school has no "last checked" setting. "Today" is 2026-12-01 (a Tuesday).
Written before any extraction run; the runs never saw this file.
Usage: python3 make_data.py A|B"""
import datetime as dt, random, sys

BOOK = sys.argv[1]
rnd = random.Random(20261214 + (BOOK == "B"))
D = dt.date
TODAY = D(2026, 12, 1)
ATT_START = D(2026, 10, 5)          # attendance records exist from here on
LAST_CHECK = {1: D(2026, 11, 20) if BOOK == "A" else D(2026, 11, 23), 2: D(2026, 11, 27)}
rows = {}


def add(table, **r):
    rows.setdefault(table, []).append(r)


def days(a, b):
    while a <= b:
        yield a
        a += dt.timedelta(days=1)


# ---- schools, years, terms -------------------------------------------------------------------------------
add("schools", id=1, syear=2026, title="Northfield High", reporting_gp_scale=4)
add("schools", id=2, syear=2026, title="Lakeside Middle", reporting_gp_scale=4)
if BOOK == "A":
    add("schools", id=3, syear=2025, title="Old Annex (closed)", reporting_gp_scale=4)
    add("school_years", marking_period_id=30, syear=2025, school_id=3, title="Full Year", short_name="FY", start_date=D(2025, 8, 18), end_date=D(2026, 6, 12))
YEARS = {10: (2026, 1, D(2026, 8, 17), D(2027, 6, 11)), 20: (2026, 2, D(2026, 8, 24), D(2027, 6, 4)), 40: (2025, 1, D(2025, 8, 18), D(2026, 6, 12))}
SEMS = {11: (10, D(2026, 8, 17), D(2026, 12, 18)), 12: (10, D(2027, 1, 11), D(2027, 6, 11)),
        21: (20, D(2026, 8, 24), D(2026, 12, 18)), 22: (20, D(2027, 1, 11), D(2027, 6, 4)),
        41: (40, D(2025, 8, 18), D(2025, 12, 19)), 42: (40, D(2026, 1, 12), D(2026, 6, 12))}
QTRS = {13: (11, D(2026, 8, 17), D(2026, 10, 9)), 14: (11, D(2026, 10, 19), D(2026, 12, 18)),   # 10-18 Oct is a break between quarters
        15: (12, D(2027, 1, 11), D(2027, 3, 19)), 16: (12, D(2027, 3, 29), D(2027, 6, 11)),
        43: (41, D(2025, 8, 18), D(2025, 10, 10)), 44: (41, D(2025, 10, 20), D(2025, 12, 19)),
        45: (42, D(2026, 1, 12), D(2026, 3, 20)), 46: (42, D(2026, 3, 30), D(2026, 6, 12))}
for i, (sy, sch, a, b) in YEARS.items():
    add("school_years", marking_period_id=i, syear=sy, school_id=sch, title="Full Year", short_name="FY", start_date=a, end_date=b)
for i, (y, a, b) in SEMS.items():
    add("school_semesters", marking_period_id=i, syear=YEARS[y][0], school_id=YEARS[y][1], year_id=y, title=f"Semester {i % 10}", short_name=f"S{i % 10}", start_date=a, end_date=b)
for i, (s, a, b) in QTRS.items():
    y = SEMS[s][0]
    add("school_quarters", marking_period_id=i, syear=YEARS[y][0], school_id=YEARS[y][1], semester_id=s, title=f"Quarter {i % 10 - 2}", short_name=f"Q{i % 10 - 2}", start_date=a, end_date=b)
add("history_marking_periods", parent_id=-1, mp_type="year", name="2024 history", post_end_date=D(2025, 6, 13), school_id=1, syear=2024, marking_period_id=90)
MP_RANGE = {**{i: (a, b) for i, (_, _, a, b) in YEARS.items()}, **{i: (a, b) for i, (_, a, b) in SEMS.items()}, **{i: (a, b) for i, (_, a, b) in QTRS.items()}}

for i, (sch, name) in enumerate([(1, "9"), (1, "10"), (1, "11"), (1, "12"), (2, "6"), (2, "7")], 1):
    add("school_gradelevels", id=i, school_id=sch, short_name=name, title=f"Grade {name}", sort_order=i)
for i in range(1, 15):
    add("staff", staff_id=i, current_school_id=1 if i <= 10 else 2, first_name=f"Teacher{i}", last_name=f"Staff{i}", profile="teacher")
for p in range(1, 9):
    add("school_periods", period_id=p, syear=2026, school_id=1, sort_order=p, title=f"Period {p}", short_name=f"P{p}",
        block={7: "A", 8: "B"}.get(p), start_time=f"{7 + p:02d}:00:00", end_time=f"{7 + p:02d}:50:00", attendance="Y")
for p in range(11, 15):
    add("school_periods", period_id=p, syear=2026, school_id=2, sort_order=p, title=f"Period {p - 10}", short_name=f"P{p - 10}", start_time=f"{p - 3:02d}:00:00", end_time=f"{p - 3:02d}:50:00", attendance="Y")
add("report_card_grade_scales", id=1, syear=2026, school_id=1, title="Standard", gp_scale=4, gpa_cal="Y")
add("report_card_grade_scales", id=2, syear=2026, school_id=1, title="Pass/Fail", gp_scale=0, gpa_cal="N")
add("report_card_grade_scales", id=3, syear=2026, school_id=2, title="Standard", gp_scale=4, gpa_cal="Y")
add("report_card_grade_scales", id=4, syear=2025, school_id=1, title="Standard", gp_scale=4, gpa_cal="Y")

# ---- classes ("course periods") and when they meet ----------------------------------------------------------
CP = {}


def cp(i, mp, mpid, teacher, meets, school=1, syear=2026, scale=1, sec=None, cal=1, begin=None, end=None, credits=1.0, kind="FIXED"):
    CP[i] = dict(mp=mpid, teacher=teacher, meets=meets, school=school, cal=cal, begin=begin, end=end, credits=credits, sec=sec, syear=syear)
    add("course_periods", syear=syear, school_id=school, course_period_id=i, course_id=i, title=f"Class {i}", short_name=f"C{i}", mp=mp,
        marking_period_id=mpid, begin_date=begin, end_date=end, teacher_id=teacher, secondary_teacher_id=sec, total_seats=30, filled_seats=0,
        calendar_id=cal, grade_scale_id=scale, credits=credits, schedule_type=kind, modified_by=1)
    for m in meets:
        add("course_period_var", course_period_id=i, days=m[0], period_id=m[1], does_attendance=m[2], course_period_date=m[3] if len(m) > 3 else None, room_id=1)


Y = "Y"
cp(101, "FY", 10, 1, [("MTWHF", 1, Y)])
cp(102, "FY", 10, 2, [("MTWHF", 2, Y)], sec=6)
cp(103, "FY", 10, 3, [("MWF", 3, Y)], credits=0.5)
cp(104, "FY", 10, 4, [("TH", 3, Y)], credits=0.5)
cp(105, "FY", 10, 5, [("MW", 2, Y), ("TH", 3, Y)], kind="VARIABLE")                       # different period on different days
cp(106, "FY", 10, 6, [("MTWHF", 4, Y), ("MTWHF", 5, Y)], kind="VARIABLE")                 # double period, every day
cp(107, "FY", 10, 7, [("MTWHF", 6, Y)], scale=2)                                          # pass/fail scale, not counted in GPA
cp(108, "FY", 10, 8, [("MTWHF", 6, Y)], scale=None)                                       # no grade scale set
cp(109, "SEM", 11, 1, [("MTWHF", 2, "N")])                                                # attendance not taken
cp(110, "SEM", 11, 2, [(None, 7, Y)], kind="BLOCKED")                                     # meets on block-A days
cp(111, "SEM", 11, 3, [(None, 6, Y, d) for d in (D(2026, 10, 12), D(2026, 11, 9), D(2026, 11, 23), D(2026, 11, 30), D(2026, 12, 1), D(2026, 12, 8))], kind="BLOCKED")   # meets on listed dates
cp(112, "SEM", 11, 4, [("MTWHFS", 5, Y)])                                                 # includes Saturdays
cp(113, "SEM", 11, 5, [("MWF", 1, Y)], cal=2)                                             # on the school's second calendar
cp(114, "SEM", 11, 7, [("MTWHF", 1, Y)])                                                  # teacher 3 until 26 Oct, then 7
cp(115, "SEM", 11, 9, [("MTWHF", 4, Y)])                                                  # teacher 4, then 8 from 26 Oct, then 9 from 16 Nov
cp(116, "FY", 10, 5, [("MTWHF", 5, Y)])                                                   # teacher change planned for 10 Dec
cp(117, "QTR", 13, 6, [("MTWHF", 3, Y)], credits=0.5)
cp(118, "QTR", 14, 8, [("MTWHF", 4, Y)], credits=0.5)
cp(119, "FY", 10, 2, [("MTWHF", 1, Y)])                                                   # same teacher and period as 120
cp(120, "FY", 10, 2, [("MTWHF", 1, Y)])
cp(121, None, None, 1, [("MTWHF", 5, Y)], begin=D(2026, 10, 19), end=D(2026, 11, 20), credits=0.5)   # own dates, no marking period
cp(122, None, None, 4, [("MTWHF", 6, Y)], begin=D(2026, 11, 23), end=D(2027, 1, 29), credits=0.5)
cp(123, "FY", 10, 3, [("MTWHF", 5, Y)])                                                   # nobody ever scheduled
cp(124, "FY", 10, 8, [("MTWHF", 3, Y)])                                                   # everybody dropped by 30 Oct
cp(125, "FY", 10, 6, [("MTWHF", 6, Y)])                                                   # only student left the school but is still on the register
for i, (mp, mpid, t, p) in enumerate([("FY", 20, 11, 11), ("FY", 20, 12, 12), ("FY", 20, 13, 13), ("SEM", 21, 14, 14), ("SEM", 21, 11, 12), ("SEM", 21, 12, 11)], 201):
    cp(i, mp, mpid, t, [("MTWHF", p, Y)], school=2, scale=3, cal=3)
for i, (mp, mpid, scale) in enumerate([("FY", 40, 4), ("FY", 40, 4), ("FY", 40, 4), ("SEM", 42, 4), ("QTR", 46, 4), ("FY", 40, None)], 301):
    cp(i, mp, mpid, 1 + i % 8, [], syear=2025, scale=scale, cal=9)

REASSIGN = {114: [(D(2026, 10, 26), 3, 7)], 115: [(D(2026, 10, 26), 4, 8), (D(2026, 11, 16), 8, 9)], 116: [(D(2026, 12, 10), 5, 10)]}
for c, changes in REASSIGN.items():
    for when, old, new in changes:
        add("teacher_reassignment", course_period_id=c, teacher_id=new, assign_date=when, modified_date=when - dt.timedelta(days=7), pre_teacher_id=old, modified_by=1, updated="Y" if when <= TODAY else "N")


def teacher_on(c, d):
    t = CP[c]["teacher"]
    for when, old, new in reversed(REASSIGN.get(c, [])):
        if d < when: t = old
    return t


# ---- students and enrolments -------------------------------------------------------------------------------------
S1, S2 = list(range(1, 121)), list(range(201, 241))
LEFT = {5: D(2026, 10, 23), 25: D(2026, 10, 23), 45: D(2026, 10, 23), 65: D(2026, 11, 6), 85: D(2026, 10, 23), 105: D(2026, 11, 13), 48: TODAY - dt.timedelta(days=1)}
FUTURE, NO_ENROL, DOUBLE, REJOINED, PROMOTED, ZERO_END = {12, 52}, {17, 57, 97}, {20, 60, 100, 110}, {30, 70}, {33, 73}, {40, 80}
NO_ENROL_2025, OPEN_2025 = {22, 62, 102}, {34}
for s in S1 + S2:
    add("students", student_id=s, last_name=f"Family{s}", first_name=f"Student{s}")


def enrol(s, grade, start, end=None, syear=2026, school=1, cal=1):
    add("student_enrollment", syear=syear, school_id=school, student_id=s, grade_id=grade, start_date=start, end_date=end, calendar_id=cal)


for s in S1:
    g = s % 4 + 1
    start = D(2026, 8, 17)
    if s in NO_ENROL: pass
    elif s in LEFT: enrol(s, g, start, LEFT[s])
    elif s in FUTURE: enrol(s, g, D(2026, 12, 7))
    elif s in DOUBLE: enrol(s, g, start); enrol(s, g, start)
    elif s in REJOINED: enrol(s, g, start, D(2026, 9, 30)); enrol(s, g, D(2026, 10, 19))
    elif s in PROMOTED: enrol(s, g, start, D(2026, 10, 9)); enrol(s, g + 1, D(2026, 10, 12))
    elif s in ZERO_END: enrol(s, g, start, "0000-00-00")
    elif s == 44: enrol(s, g, start, TODAY)
    elif s == 1: enrol(s, g, TODAY)
    else: enrol(s, g, start)
    if g > 1 and s not in NO_ENROL_2025:   # was at the school last year too
        enrol(s, g - 1, D(2025, 8, 18), None if s in OPEN_2025 else D(2026, 6, 12), syear=2025)
for s in S2:
    enrol(s, 5 + s % 2, D(2026, 8, 24), D(2026, 11, 6) if s == 205 else None, school=2, cal=3)

# ---- timetable ---------------------------------------------------------------------------------------------------
SCHED = {}   # class -> [(student, start, end)]


def sched(s, c, start, end=None):
    SCHED.setdefault(c, []).append((s, start, end))
    add("schedule", syear=CP[c]["syear"], school_id=CP[c]["school"], student_id=s, start_date=start, end_date=end, course_id=c, course_period_id=c,
        mp="FY", marking_period_id=CP[c]["mp"], dropped="Y" if end and end < TODAY else "N")


POOL = [101, 102, 103, 104, 105, 106, 107, 108, 110, 111, 112, 113, 114, 115, 116, 119, 120, 121, 122]


def pick(options, want, busy=()):
    """Classes for one student with no two in the same period (the application allows one attendance mark per student, date and period)."""
    got, busy = [], set(busy)
    for c in options:
        periods = {m[1] for m in CP[c]["meets"]}
        if len(got) < want and not periods & busy:
            got.append(c); busy |= periods
    return got


for s in S1:
    extra = ([117] if rnd.random() < .3 else []) + ([118] if rnd.random() < .3 else []) + ([109] if rnd.random() < .2 else []) + ([124] if s % 15 == 7 else [])
    for c in pick(extra + rnd.sample(POOL, len(POOL)), 5 + len(extra), busy={6} if s == 85 else ()):
        start = D(2026, 12, 7) if s in FUTURE else max(CP[c]["begin"] or D(2026, 8, 17), D(2026, 9, 14) if rnd.random() < .08 else D(2026, 8, 17))
        if c == 118: start = D(2026, 10, 19)
        end = LEFT.get(s) if s != 85 else None
        if c == 124: end = D(2026, 10, 30) - dt.timedelta(days=rnd.randrange(10))
        if end is None and s not in FUTURE and rnd.random() < .08: end = D(2026, 10, 20) + dt.timedelta(days=rnd.randrange(35))
        if end and end < start: end = None
        sched(s, c, start, end)
sched(85, 125, D(2026, 8, 17))
for s in S2:
    for c in pick(rnd.sample(range(201, 207), 6), 3):
        sched(s, c, D(2026, 8, 24), D(2026, 11, 6) if s == 205 else None)

# ---- calendars ---------------------------------------------------------------------------------------------------
CAL = {}   # (calendar, date) -> (minutes, block)
n = 0
for d in days(D(2026, 8, 17), D(2026, 12, 18)):
    off = D(2026, 10, 13) <= d <= D(2026, 10, 16) or d in (D(2026, 11, 26), D(2026, 11, 27))
    if (d.weekday() < 5 and not off) or d == D(2026, 11, 14):          # 14 Nov is a Saturday make-up day; 12 Oct is a day inside the break
        n += 1
        minutes = {D(2026, 11, 11): 0, D(2026, 11, 25): None, D(2026, 11, 24): 180, D(2026, 11, 14): 240}.get(d, 360)
        CAL[1, d] = (minutes, None if d.weekday() == 4 else "AB"[n % 2])
        if d.weekday() in (0, 2, 4): CAL[2, d] = (300, None)
    if d.weekday() < 5 and d >= D(2026, 8, 24) and d not in (D(2026, 11, 26), D(2026, 11, 27)):
        CAL[3, d] = (330, None)
for (cal, d), (minutes, block) in CAL.items():
    add("attendance_calendar", syear=2026, school_id=2 if cal == 3 else 1, school_date=d, minutes=minutes, block=block, calendar_id=cal)

# ---- attendance taken, and the "missing attendance" list as an earlier nightly run left it ------------------------------
PERIOD_BLOCK = {7: "A", 8: "B"}
FORCE = {(119, D(2026, 11, 5)): "marks", (120, D(2026, 11, 5)): "nothing", (101, D(2026, 11, 4)): "extra"}
seen_missing = []


def missing(c, d, period, syear="2026", school=None):
    r = dict(school_id=school or CP[c]["school"], syear=syear, school_date=d, course_period_id=c, period_id=period, teacher_id=teacher_on(c, d), secondary_teacher_id=CP[c]["sec"])
    add("missing_attendance", **r)
    return r


for (cal, d), (minutes, block) in sorted(CAL.items()):
    if d < ATT_START or d > TODAY or not minutes: continue
    for c, k in CP.items():
        if k["cal"] != cal: continue
        a, b = MP_RANGE[k["mp"]] if k["mp"] else (k["begin"], k["end"])
        if not a <= d <= b or d == D(2026, 10, 12): continue           # nobody teaches on the day inside the break
        for m in k["meets"]:
            dayspec, period, takes = m[0], m[1], m[2]
            on = (m[3] == d) if len(m) > 3 else (dayspec is not None and "UMTWHFS"[(d.weekday() + 1) % 7] in dayspec) or (dayspec is None and PERIOD_BLOCK.get(period) == block and block is not None)
            if not on or takes != Y: continue
            here = [s for s, a2, b2 in SCHED.get(c, []) if a2 <= d and (b2 is None or b2 >= d)]
            x = rnd.random()
            what = FORCE.get((c, d)) or ("nothing" if d == TODAY and x < .6 else "done" if x < .86 else "marks" if x < .90 else "some" if x < .93 else "substitute" if x < .95 else "nothing")
            if what in ("done", "substitute"):
                add("attendance_completed", staff_id=teacher_on(c, d) if what == "done" else 10, school_date=d, period_id=period, course_period_id=c)
            marked = here if what in ("done", "marks", "substitute", "extra") else rnd.sample(here, len(here) // 2) if what == "some" else []
            if what == "extra":                                                             # one mark for a student who is not on the register
                marked = marked + [x for x in S1 if not any(period in {m2[1] for m2 in CP[c2]["meets"]} for c2, lst in SCHED.items() for y, _, _ in lst if y == x)][:1]
            for s in marked:
                add("attendance_period", student_id=s, school_date=d, period_id=period, attendance_code=1, course_period_id=c, marking_period_id=k["mp"])
            if what not in ("done", "substitute") and d <= LAST_CHECK[k["school"]]:
                seen_missing.append(missing(c, d, period))
add("missing_attendance", **seen_missing[len(seen_missing) // 2])                             # the same row twice
missing(124, D(2026, 11, 10), 3)                                                              # class with nobody left in it and no marks
missing(301, D(2026, 5, 12), 1, syear="2025")                                                 # last year's leftovers
r = missing(302, D(2026, 11, 5), 1, syear="2025"); r["teacher_id"] = 2                        # last year's row, same teacher, date and period as a row that gets cleared
if BOOK == "A":
    add("missing_attendance", school_id=3, syear="2025", school_date=D(2026, 6, 1), course_period_id=399, period_id=1, teacher_id=13, secondary_teacher_id=None)

add("program_config", syear=2026, school_id=1, program="MissingAttendance", title="LAST_UPDATE", value=str(LAST_CHECK[1] - dt.timedelta(days=7)))
add("program_config", syear=2026, school_id=1, program="MissingAttendance", title="LAST_UPDATE", value=str(LAST_CHECK[1]))
if BOOK == "A":
    add("program_config", syear=2026, school_id=2, program="MissingAttendance", title="LAST_UPDATE", value=str(LAST_CHECK[2]))
add("program_config", syear=2026, school_id=1, program="Gradebook", title="ROUNDING", value="NORMAL")

# ---- report card grades ---------------------------------------------------------------------------------------------
POINTS = [4.0, 3.7, 3.3, 3.0, 2.7, 2.3, 2.0, 1.7, 1.0, 0.0]


def grade(s, c, mp, style, n, syear=2026, school=1, zero_credit=False):
    u = rnd.choice(POINTS)
    w = None
    if style in (11, 12): u, w = None, u + 1.0
    elif style in (13, 14, 15): w = u + 0.5
    elif style in (16, 17) and n % 2: u, w = None, u + 1.0
    elif style == 18 and n == 0: u = None
    scale = 0 if style == 19 and n == 0 else None if style == 19 and n == 1 else 4
    credits = 0 if zero_credit else (CP[c]["credits"] if c else 1.0)
    passed = (u if u is not None else w if w is not None else 0) > 0
    add("student_report_card_grades", syear=syear, school_id=school, student_id=s, course_period_id=c, marking_period_id=str(mp), grade_letter="-",
        weighted_gp=w, unweighted_gp=u, gp_scale=scale, credit_attempted=credits, credit_earned=credits if passed else 0, course_title=f"Class {c}" if c else "Transfer credit")


for s in S1:
    style = s % 20
    mine = [c for c, lst in sorted(SCHED.items()) if CP[c]["mp"] in (10, 11, 13) and any(x == s for x, _, _ in lst)]
    for n, c in enumerate(mine):
        grade(s, c, 13, style, n, zero_credit=s in (14, 74))
    if mine and rnd.random() < .15: grade(s, mine[0], "E13", style, 0)                         # an exam grade, kept under an "E" marking period
    if rnd.random() < .10: grade(s, None, 13, 0, 0)                                           # credit brought from another school, no class
    if s % 4:                                                                                 # last year's grades
        for n, c in enumerate(rnd.sample([301, 302, 303, 306], 3)): grade(s, c, 40, style, n, syear=2025)
        for n, c in enumerate([304, 301]): grade(s, c, 42, style, n, syear=2025)
        for n, c in enumerate([305, 302]): grade(s, c, 46, style, n, syear=2025)
for s in S2[:20]:
    for n, c in enumerate(c for c, lst in sorted(SCHED.items()) if c > 200 and any(x == s for x, _, _ in lst)):
        grade(s, c, 21, s % 20, n, school=2)

# ---- print ---------------------------------------------------------------------------------------------------------------


def lit(v):
    if v is None: return "NULL"
    if isinstance(v, (int, float)): return repr(v)
    return "'" + str(v).replace("'", "''") + "'"


for table, rs in rows.items():
    cols = sorted({k for r in rs for k in r})
    for i in range(0, len(rs), 500):
        print(f"INSERT INTO {table} ({', '.join(cols)}) VALUES\n" + ",\n".join("(" + ", ".join(lit(r.get(c)) for c in cols) + ")" for r in rs[i:i + 500]) + ";")
