# PB-09

import re
from datetime import datetime
import pytest
from pb-09 import (
    Course, MeetingTime, OfficeHourSlot, StaffMember,
    get_course_staff_schedule, render_schedule,
)

NOW = datetime(2026, 12, 1, 12, 0)
CS101 = Course(1, "CS101", "Intro to CS")
CS201 = Course(2, "CS201", "Data Structures")
PROF = StaffMember(10, "Dr. Ada", "Instructor", "ada@uni.edu")
TA = StaffMember(11, "Tim TA", "TA", "tim@uni.edu")
OTHER = StaffMember(20, "Dr. Other", "Instructor", "other@uni.edu")


class User:
    def __init__(self, enrolled=(), staff_of=(), logged_in=True):
        self.is_logged_in, self._e, self._s = logged_in, set(enrolled), set(staff_of)

    def is_enrolled(self, cid): return cid in self._e
    def is_staff(self, cid): return cid in self._s


class Db:
    def __init__(self, courses, meetings, staff, hours):
        self.courses = {c.id: c for c in courses}
        self.meetings, self.staff, self.hours = meetings, staff, hours

    def get_course_by_id(self, cid): return self.courses.get(cid)
    def get_meeting_times_by_course(self, cid): return self.meetings.get(cid, [])
    def get_staff_by_course(self, cid): return self.staff.get(cid, [])
    def get_office_hours_by_staff_and_course(self, sid, cid): return self.hours.get((sid, cid), [])


def at(day, h1, h2, **kw):
    return OfficeHourSlot(datetime(2026, 12, day, h1), datetime(2026, 12, day, h2), **kw)


def given_a_course_with_scheduled_office_hours():
    return Db(
        courses=[CS101, CS201],
        meetings={1: [MeetingTime("Mon", "10:00", "11:00", "Room 1")]},
        staff={1: [PROF, TA], 2: [OTHER]},
        hours={
            (10, 1): [at(2, 10, 11), at(3, 10, 11, cancelled=True), at(1, 8, 9)],
            (11, 1): [at(4, 14, 15, location="Lab")],
            (20, 2): [at(5, 9, 10)],
        },
    )


def when_user_views_course_office_hours(user, db, course_id=1):
    screen = []
    render_schedule(get_course_staff_schedule(user, course_id, db, NOW), screen.append)
    return screen


def slot_lines(screen):
    return [l for l in screen if l.startswith("Office hours:")]


class TestViewCourseOfficeHours:
    def test_enrolled_student_sees_staff_and_office_hour_times(self):
        db = given_a_course_with_scheduled_office_hours()
        screen = when_user_views_course_office_hours(User(enrolled={1}), db)

        assert "CS101 - Intro to CS" in screen
        assert "Staff: Dr. Ada (Instructor) - ada@uni.edu" in screen
        assert "Staff: Tim TA (TA) - tim@uni.edu" in screen
        assert "Office hours: Dec 02, 2026 10:00 AM - 11:00 AM [Available]" in screen
        assert "Office hours: Dec 04, 2026 02:00 PM - 03:00 PM @ Lab [Available]" in screen

    def test_course_meeting_times_are_displayed(self):
        screen = when_user_views_course_office_hours(
            User(enrolled={1}), given_a_course_with_scheduled_office_hours())
        assert "Meeting times:" in screen
        assert "Mon 10:00-11:00 @ Room 1" in screen

    def test_every_slot_shows_a_readable_time_range(self):
        screen = when_user_views_course_office_hours(
            User(enrolled={1}), given_a_course_with_scheduled_office_hours())
        pattern = re.compile(r"^Office hours: [A-Z][a-z]{2} \d{2}, \d{4} \d{2}:\d{2} [AP]M - \d{2}:\d{2} [AP]M")
        assert slot_lines(screen), "expected office hour lines on screen"
        assert all(pattern.match(l) for l in slot_lines(screen))

    def test_available_and_unavailable_slots_are_distinguishable(self):
        screen = when_user_views_course_office_hours(
            User(enrolled={1}), given_a_course_with_scheduled_office_hours())
        lines = slot_lines(screen)

        available = [l for l in lines if l.endswith("[Available]")]
        unavailable = [l for l in lines if l.endswith("[Unavailable]")]

        assert len(available) == 2 # Dec 2 and Dec 4 (future, not cancelled)
        assert len(unavailable) == 2 # Dec 3 cancelled, Dec 1 already over
        assert len(available) + len(unavailable) == len(lines) # every slot is labelled one way
        assert not set(available) & set(unavailable)

    def test_cancelled_and_past_slots_are_marked_unavailable(self):
        screen = when_user_views_course_office_hours(
            User(enrolled={1}), given_a_course_with_scheduled_office_hours())
        assert "Office hours: Dec 03, 2026 10:00 AM - 11:00 AM [Unavailable]" in screen # cancelled
        assert "Office hours: Dec 01, 2026 08:00 AM - 09:00 AM [Unavailable]" in screen # past

    def test_only_staff_for_this_course_are_shown(self):
        screen = when_user_views_course_office_hours(
            User(enrolled={1}), given_a_course_with_scheduled_office_hours())
        text = "\n".join(screen)
        assert "Dr. Other" not in text and "other@uni.edu" not in text
        assert "Dec 05, 2026" not in text # other course's slot

    def test_course_staff_member_can_view_the_schedule(self):
        screen = when_user_views_course_office_hours(
            User(staff_of={1}), given_a_course_with_scheduled_office_hours())
        assert "Staff: Dr. Ada (Instructor) - ada@uni.edu" in screen

    def test_user_not_associated_with_course_is_refused_and_sees_no_staff_data(self):
        screen = when_user_views_course_office_hours(
            User(enrolled={2}), given_a_course_with_scheduled_office_hours())
        assert screen == ["not associated with this course"]

    def test_logged_out_user_is_refused(self):
        screen = when_user_views_course_office_hours(
            User(enrolled={1}, logged_in=False), given_a_course_with_scheduled_office_hours())
        assert screen == ["must be logged in"]

    def test_staff_without_scheduled_office_hours_shows_a_message(self):
        db = Db([CS101], {}, {1: [PROF]}, {})
        screen = when_user_views_course_office_hours(User(enrolled={1}), db)
        assert screen == [
            "CS101 - Intro to CS",
            "no meeting times scheduled",
            "Staff: Dr. Ada (Instructor) - ada@uni.edu",
            "no office hours scheduled",
        ]

    def test_course_with_nothing_scheduled_shows_a_message(self):
        screen = when_user_views_course_office_hours(User(enrolled={1}), Db([CS101], {}, {}, {}))
        assert screen == ["no meeting times or office hours"]

    def test_unknown_course_is_reported(self):
        screen = when_user_views_course_office_hours(
            User(enrolled={1}), given_a_course_with_scheduled_office_hours(), course_id=999)
        assert screen == ["course not found"]




# PB-11

import sqlite3
from pb-11 import User, handle_view_upcoming_reservations

NOW = datetime(2026, 12, 1, 12, 0)

SCHEMA = """
CREATE TABLE Student     (ID INTEGER PRIMARY KEY, name TEXT, email TEXT);
CREATE TABLE Course      (ID INTEGER PRIMARY KEY, courseCode TEXT, courseName TEXT);
CREATE TABLE OfficeHours (ID INTEGER PRIMARY KEY, staffID INTEGER, courseID INTEGER);
CREATE TABLE Reservation (ID INTEGER PRIMARY KEY, officeHoursID INTEGER,
                          studentID INTEGER, dateTime TEXT, status TEXT);
"""

DR_ADA = User(100, "staff") # holds office hours for CS101 and CS201
DR_OTHER = User(200, "staff") # holds office hours for CS101 only
NO_HOURS_STAFF = User(300, "staff")
STUDENT = User(1, "student")


@pytest.fixture
def db():
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA)
    conn.executemany("INSERT INTO Student VALUES (?,?,?)", [
        (1, "Alice Adams", "alice@uni.edu"),
        (2, "Bob Brown", "bob@uni.edu"),
        (3, "Cara Chen", "cara@uni.edu"),
        (4, "Dan Diaz", "dan@uni.edu"),
    ])
    conn.executemany("INSERT INTO Course VALUES (?,?,?)",
                     [(10, "CS101", "Intro to CS"), (20, "CS201", "Data Structures")])
    conn.executemany("INSERT INTO OfficeHours VALUES (?,?,?)",
                     [(1, 100, 10), (2, 100, 20), (3, 200, 10)])
    conn.commit()
    yield conn
    conn.close()


def given_reservation(db, rid, office_hours_id, student_id, when, status="Confirmed"):
    db.execute("INSERT INTO Reservation VALUES (?,?,?,?,?)",
               (rid, office_hours_id, student_id, when, status))
    db.commit()


def when_user_views_upcoming_reservations(user, db):
    screen = []
    handle_view_upcoming_reservations(user, db, screen.append, now_fn=lambda: NOW)
    return screen


def students_on(screen):
    return [l.removeprefix("Student: ") for l in screen if l.startswith("Student:")]


class TestSeeUpcomingReservations:
    def test_staff_sees_time_student_email_and_course_for_a_reservation(self, db):
        given_reservation(db, 1, 1, 1, "2026-12-02 10:00:00")
        screen = when_user_views_upcoming_reservations(DR_ADA, db)
        assert screen == [
            "upcoming office hours reservations:",
            "Time: Dec 02, 2026 10:00 AM",
            "Student: Alice Adams",
            "Email: alice@uni.edu",
            "Course: CS101 - Intro to CS",
        ]

    def test_reservations_are_listed_soonest_first(self, db):
        given_reservation(db, 1, 1, 1, "2026-12-05 09:00:00")
        given_reservation(db, 2, 1, 2, "2026-12-02 09:00:00")
        given_reservation(db, 3, 1, 3, "2026-12-03 09:00:00")
        screen = when_user_views_upcoming_reservations(DR_ADA, db)
        assert students_on(screen) == ["Bob Brown", "Cara Chen", "Alice Adams"]

    def test_reservations_from_all_my_courses_are_shown(self, db):
        given_reservation(db, 1, 1, 1, "2026-12-02 10:00:00")   # CS101
        given_reservation(db, 2, 2, 2, "2026-12-03 10:00:00")   # CS201
        screen = when_user_views_upcoming_reservations(DR_ADA, db)
        assert "Course: CS101 - Intro to CS" in screen
        assert "Course: CS201 - Data Structures" in screen

    def test_only_my_reservations_are_shown(self, db):
        given_reservation(db, 1, 1, 1, "2026-12-02 10:00:00")   # Dr. Ada
        given_reservation(db, 2, 3, 2, "2026-12-02 11:00:00")   # Dr. Other
        text = "\n".join(when_user_views_upcoming_reservations(DR_ADA, db))
        assert "Alice Adams" in text
        assert "Bob Brown" not in text and "bob@uni.edu" not in text

    def test_cancelled_reservations_are_not_shown(self, db):
        given_reservation(db, 1, 1, 1, "2026-12-02 10:00:00", status="Cancelled")
        given_reservation(db, 2, 1, 2, "2026-12-02 11:00:00")
        assert students_on(when_user_views_upcoming_reservations(DR_ADA, db)) == ["Bob Brown"]

    def test_past_reservations_are_not_shown(self, db):
        given_reservation(db, 1, 1, 1, "2026-11-30 10:00:00")
        given_reservation(db, 2, 1, 2, "2026-12-02 10:00:00")
        assert students_on(when_user_views_upcoming_reservations(DR_ADA, db)) == ["Bob Brown"]

    def test_reservation_happening_right_now_is_still_shown(self, db):
        given_reservation(db, 1, 1, 1, "2026-12-01 12:00:00")
        assert students_on(when_user_views_upcoming_reservations(DR_ADA, db)) == ["Alice Adams"]

    def test_two_students_in_the_same_slot_both_appear(self, db):
        given_reservation(db, 1, 1, 1, "2026-12-02 10:00:00")
        given_reservation(db, 2, 1, 2, "2026-12-02 10:00:00")
        assert sorted(students_on(when_user_views_upcoming_reservations(DR_ADA, db))) == \
            ["Alice Adams", "Bob Brown"]

    def test_no_reservations_shows_empty_message(self, db):
        assert when_user_views_upcoming_reservations(DR_ADA, db) == \
            ["no upcoming office hours reservations"]

    def test_staff_with_no_office_hours_shows_empty_message(self, db):
        given_reservation(db, 1, 1, 1, "2026-12-02 10:00:00")
        assert when_user_views_upcoming_reservations(NO_HOURS_STAFF, db) == \
            ["no upcoming office hours reservations"]

    def test_only_past_and_cancelled_reservations_shows_empty_message(self, db):
        given_reservation(db, 1, 1, 1, "2026-11-29 10:00:00")
        given_reservation(db, 2, 1, 2, "2026-12-02 10:00:00", status="Cancelled")
        assert when_user_views_upcoming_reservations(DR_ADA, db) == \
            ["no upcoming office hours reservations"]

    @pytest.mark.parametrize("user", [STUDENT, User(5, "admin"), User(6, None), None])
    def test_non_staff_users_are_denied_and_see_no_student_data(self, db, user):
        given_reservation(db, 1, 1, 1, "2026-12-02 10:00:00")
        screen = when_user_views_upcoming_reservations(user, db)
        assert screen == ["access denied"]



