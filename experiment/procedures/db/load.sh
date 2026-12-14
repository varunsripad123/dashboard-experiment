#!/bin/bash
# Loads openSIS's own tables and procedures, then two made-up schools' data, into the local test database
# container (the one setup/start_db.sh starts). Run get_source.py first.
# Usage: db/load.sh
set -e
cd "$(dirname "$0")/.."
for book in a b; do
  B=$(echo $book | tr a-z A-Z)
  { echo "DROP DATABASE IF EXISTS opensis_$book; CREATE DATABASE opensis_$book; USE opensis_$book; SET sql_mode='NO_ENGINE_SUBSTITUTION';"
    cat tmp/OpensisSchemaMysqlInc.sql; cat tmp/routines.sql; python3 db/make_data.py $B; } \
    | docker exec -i fineract-exp mariadb -uroot -pexp
  docker exec fineract-exp mariadb -uroot -pexp -N -B opensis_$book -e "SELECT 'book $B', (SELECT COUNT(*) FROM schools) schools, (SELECT COUNT(*) FROM students) students, (SELECT COUNT(*) FROM student_enrollment) enrolments, (SELECT COUNT(*) FROM student_report_card_grades) grades, (SELECT COUNT(*) FROM course_periods) classes, (SELECT COUNT(*) FROM schedule) timetable_rows, (SELECT COUNT(*) FROM attendance_calendar) calendar_days, (SELECT COUNT(*) FROM attendance_completed) registers_taken, (SELECT COUNT(*) FROM attendance_period) attendance_marks, (SELECT COUNT(*) FROM missing_attendance) missing_rows_before"
done
