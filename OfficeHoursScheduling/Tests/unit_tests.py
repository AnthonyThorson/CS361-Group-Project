# PB-09

from datetime import datetime
import pytest
from pb-09 import (
    ERR_COURSE_NOT_FOUND, ERR_NOT_ASSOCIATED, ERR_NOT_LOGGED_IN, MSG_NOTHING_TO_SHOW,
    MSG_NO_MEETING_TIMES, MSG_NO_OFFICE_HOURS,
    Course, MeetingTime, OfficeHourSlot, ScheduleResult, StaffMember,
    get_course_staff_schedule, is_slot_available, render_schedule,
)

NOW = datetime(2026, 12, 1, 12, 0)
CS101 = Course(1, "CS101", "Intro to CS")
CS201 = Course(2, "CS201", "Data Structures")
PROF = StaffMember(10, "Dr. Ada", "Instructor", "ada@uni.edu")
TA = StaffMember(11, "Tim TA", "TA", "tim@uni.edu")
OTHER_STAFF = StaffMember(20, "Dr. Other", "Instructor", "other@uni.edu")


def slot(day, h1, h2, **kw):
    return OfficeHourSlot(datetime(2026, 12, day, h1), datetime(2026, 12, day, h2), **kw)


class FakeUser:
    def __init__(self, logged_in=True, enrolled=(), staff_of=()):
        self.is_logged_in = logged_in
        self._enrolled, self._staff_of = set(enrolled), set(staff_of)

    def is_enrolled(self, cid):
        return cid in self._enrolled

    def is_staff(self, cid):
        return cid in self._staff_of


class FakeDB:
    def __init__(self, courses=(), meetings=None, staff=None, hours=None):
        self.courses = {c.id: c for c in courses}
        self.meetings = meetings or {}
        self.staff = staff or {}
        self.hours = hours or {}  # (staff_id, course_id) -> [slots]
        self.calls = []

    def get_course_by_id(self, cid):
        self.calls.append(("course", cid))
        return self.courses.get(cid)

    def get_meeting_times_by_course(self, cid):
        self.calls.append(("meetings", cid))
        return self.meetings.get(cid, [])

    def get_staff_by_course(self, cid):
        self.calls.append(("staff", cid))
        return self.staff.get(cid, [])

    def get_office_hours_by_staff_and_course(self, sid, cid):
        self.calls.append(("hours", sid, cid))
        return self.hours.get((sid, cid), [])


@pytest.fixture
def db():
    return FakeDB(
        courses=[CS101, CS201],
        meetings={1: [MeetingTime("Mon", "10:00", "11:00", "Room 1")],
                  2: [MeetingTime("Tue", "09:00", "10:00")]},
        staff={1: [PROF, TA], 2: [OTHER_STAFF]},
        hours={(10, 1): [slot(2, 10, 11)], (11, 1): [slot(3, 14, 15, location="Lab")],
               (20, 2): [slot(4, 9, 10)], (10, 2): [slot(5, 9, 10)]},
    )


student = lambda: FakeUser(enrolled={1})

class TestIsSlotAvailable:
    def test_future_slot_available(self):
        assert is_slot_available(slot(2, 10, 11), NOW) is True

    def test_past_slot_unavailable(self):
        assert is_slot_available(slot(1, 8, 9), NOW) is False

    def test_in_progress_slot_available(self):
        assert is_slot_available(slot(1, 11, 13), NOW) is True

    def test_slot_ending_exactly_now_unavailable(self):
        assert is_slot_available(slot(1, 11, 12), NOW) is False

    def test_slot_starting_exactly_now_available(self):
        assert is_slot_available(slot(1, 12, 13), NOW) is True

    def test_cancelled_future_slot_unavailable(self):
        assert is_slot_available(slot(2, 10, 11, cancelled=True), NOW) is False

class TestAccess:
    @pytest.mark.parametrize("user", [None, FakeUser(logged_in=False, enrolled={1})])
    def test_not_logged_in(self, db, user):
        r = get_course_staff_schedule(user, 1, db, NOW)
        assert (r.ok, r.error) == (False, ERR_NOT_LOGGED_IN)
        assert db.calls == []

    def test_course_not_found(self, db):
        r = get_course_staff_schedule(student(), 999, db, NOW)
        assert (r.ok, r.error) == (False, ERR_COURSE_NOT_FOUND)

    def test_user_not_associated_with_course(self, db):
        r = get_course_staff_schedule(FakeUser(enrolled={2}), 1, db, NOW)
        assert (r.ok, r.error) == (False, ERR_NOT_ASSOCIATED)
        assert not any(c[0] in ("staff", "hours", "meetings") for c in db.calls)

    def test_user_with_no_courses_rejected(self, db):
        assert get_course_staff_schedule(FakeUser(), 1, db, NOW).error == ERR_NOT_ASSOCIATED

    def test_enrolled_student_allowed(self, db):
        assert get_course_staff_schedule(student(), 1, db, NOW).ok

    def test_course_staff_allowed(self, db):
        assert get_course_staff_schedule(FakeUser(staff_of={1}), 1, db, NOW).ok

    def test_staff_of_other_course_rejected(self, db):
        assert get_course_staff_schedule(FakeUser(staff_of={2}), 1, db, NOW).error == ERR_NOT_ASSOCIATED

class TestRetrieval:
    def test_returns_only_staff_assigned_to_course(self, db):
        r = get_course_staff_schedule(student(), 1, db, NOW)
        assert [s["name"] for s in r.staff_schedule] == ["Dr. Ada", "Tim TA"]
        assert "Dr. Other" not in [s["name"] for s in r.staff_schedule]

    def test_office_hours_scoped_to_this_course(self, db):
        # PROF also holds CS201 hours (Dec 5); they must not leak into CS101.
        r = get_course_staff_schedule(student(), 1, db, NOW)
        prof = r.staff_schedule[0]
        assert [h["start"].day for h in prof["office_hours"]] == [2]
        assert ("hours", 10, 1) in db.calls and ("hours", 10, 2) not in db.calls

    def test_staff_fields_returned(self, db):
        r = get_course_staff_schedule(student(), 1, db, NOW)
        ta = r.staff_schedule[1]
        assert (ta["name"], ta["role"], ta["email"]) == ("Tim TA", "TA", "tim@uni.edu")
        assert ta["office_hours"][0]["location"] == "Lab"

    def test_course_header_and_meeting_times(self, db):
        r = get_course_staff_schedule(student(), 1, db, NOW)
        assert r.course_header == {"code": "CS101", "title": "Intro to CS"}
        assert r.meeting_times == [MeetingTime("Mon", "10:00", "11:00", "Room 1")]

    def test_availability_flags(self):
        d = FakeDB([CS101], staff={1: [PROF]}, hours={(10, 1): [
            slot(2, 10, 11), slot(3, 10, 11, cancelled=True), slot(1, 8, 9)]})
        hours = get_course_staff_schedule(student(), 1, d, NOW).staff_schedule[0]["office_hours"]
        assert [h["available"] for h in hours] == [True, False, False]

    def test_default_now_used_when_omitted(self):
        d = FakeDB([CS101], staff={1: [PROF]}, hours={(10, 1): [
            OfficeHourSlot(datetime(2999, 1, 1, 9), datetime(2999, 1, 1, 10)),
            OfficeHourSlot(datetime(2000, 1, 1, 9), datetime(2000, 1, 1, 10))]})
        hours = get_course_staff_schedule(student(), 1, d).staff_schedule[0]["office_hours"]
        assert [h["available"] for h in hours] == [True, False]

    def test_staff_order_preserved(self, db):
        db.staff[1] = [TA, PROF]
        names = [s["name"] for s in get_course_staff_schedule(student(), 1, db, NOW).staff_schedule]
        assert names == ["Tim TA", "Dr. Ada"]

class TestEdgeCases:
    def test_no_staff_but_meeting_times(self):
        d = FakeDB([CS101], meetings={1: [MeetingTime("Mon", "10:00", "11:00")]})
        r = get_course_staff_schedule(student(), 1, d, NOW)
        assert r.ok and r.staff_schedule == [] and len(r.meeting_times) == 1
        assert r.course_header["code"] == "CS101"

    def test_staff_with_no_office_hours(self):
        d = FakeDB([CS101], staff={1: [PROF]})
        r = get_course_staff_schedule(student(), 1, d, NOW)
        assert r.staff_schedule[0]["office_hours"] == []

    def test_no_staff_and_no_meeting_times(self):
        r = get_course_staff_schedule(student(), 1, FakeDB([CS101]), NOW)
        assert r.ok and r.message == MSG_NOTHING_TO_SHOW and r.course_header is None

    def test_staff_but_no_meeting_times(self):
        d = FakeDB([CS101], staff={1: [PROF]})
        r = get_course_staff_schedule(student(), 1, d, NOW)
        assert r.ok and r.meeting_times == [] and r.message is None

    def test_read_only(self, db):
        get_course_staff_schedule(student(), 1, db, NOW)
        assert all(c[0] in ("course", "meetings", "staff", "hours") for c in db.calls)

def run_render(result):
    lines = []
    render_schedule(result, lines.append)
    return lines

class TestRender:
    def test_error_shown(self):
        assert run_render(ScheduleResult(ok=False, error=ERR_NOT_ASSOCIATED)) == [ERR_NOT_ASSOCIATED]

    def test_empty_message_shown(self):
        assert run_render(ScheduleResult(ok=True, message=MSG_NOTHING_TO_SHOW)) == [MSG_NOTHING_TO_SHOW]

    def test_full_schedule(self, db):
        lines = run_render(get_course_staff_schedule(student(), 1, db, NOW))
        assert lines == [
            "CS101 - Intro to CS",
            "Meeting times:",
            "Mon 10:00-11:00 @ Room 1",
            "Staff: Dr. Ada (Instructor) - ada@uni.edu",
            "Office hours: Dec 02, 2026 10:00 AM - 11:00 AM [Available]",
            "Staff: Tim TA (TA) - tim@uni.edu",
            "Office hours: Dec 03, 2026 02:00 PM - 03:00 PM @ Lab [Available]",
        ]

    def test_unavailable_status_displayed(self):
        d = FakeDB([CS101], staff={1: [PROF]}, hours={(10, 1): [slot(2, 10, 11, cancelled=True)]})
        lines = run_render(get_course_staff_schedule(student(), 1, d, NOW))
        assert lines[-1].endswith("[Unavailable]")

    def test_staff_without_hours_message(self):
        d = FakeDB([CS101], staff={1: [PROF]})
        assert MSG_NO_OFFICE_HOURS in run_render(get_course_staff_schedule(student(), 1, d, NOW))

    def test_no_meeting_times_message(self):
        d = FakeDB([CS101], staff={1: [PROF]})
        assert MSG_NO_MEETING_TIMES in run_render(get_course_staff_schedule(student(), 1, d, NOW))




# PB-11

import sqlite3
import pb-11 as pb11
from pb11_upcoming_reservations import (
    User,
    fetch_staff_upcoming_reservations,
    handle_view_upcoming_reservations,
    is_authorized_staff,
    render_reservations_list,
)


NOW = datetime(2026, 12, 1, 12, 0, 0)

SCHEMA = """
CREATE TABLE Student     (ID INTEGER PRIMARY KEY, name TEXT, email TEXT);
CREATE TABLE Course      (ID INTEGER PRIMARY KEY, courseCode TEXT, courseName TEXT);
CREATE TABLE OfficeHours (ID INTEGER PRIMARY KEY, staffID INTEGER, courseID INTEGER);
CREATE TABLE Reservation (ID INTEGER PRIMARY KEY, officeHoursID INTEGER,
                          studentID INTEGER, dateTime TEXT, status TEXT);
"""


@pytest.fixture
def db():
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA)
    conn.executemany("INSERT INTO Student VALUES (?,?,?)", [
        (1, "Alice Adams", "alice@uni.edu"),
        (2, "Bob Brown", "bob@uni.edu"),
        (3, "Cara Chen", "cara@uni.edu"),
    ])
    conn.executemany("INSERT INTO Course VALUES (?,?,?)", [
        (10, "CS101", "Intro to CS"),
        (20, "CS201", "Data Structures"),
    ])
    # staff 100 -> CS101 (OH 1) and CS201 (OH 2); staff 200 -> CS101 (OH 3); staff 300 -> no OH
    conn.executemany("INSERT INTO OfficeHours VALUES (?,?,?)", [
        (1, 100, 10), (2, 100, 20), (3, 200, 10),
    ])
    conn.commit()
    yield conn
    conn.close()


def add_res(db, rid, oh, student, dt, status="Confirmed"):
    db.execute("INSERT INTO Reservation VALUES (?,?,?,?,?)",
               (rid, oh, student, dt, status))
    db.commit()


def make_display():
    lines = []
    return lines, lines.append


class TestIsAuthorizedStaff:
    @pytest.mark.parametrize("role", ["staff", "Staff", "STAFF"])
    def test_staff_role_is_authorized(self, role):
        assert is_authorized_staff(User(1, role)) is True

    @pytest.mark.parametrize("role", ["student", "admin", "", None, "staffer"])
    def test_non_staff_roles_rejected(self, role):
        assert is_authorized_staff(User(1, role)) is False

    def test_none_user_rejected(self):
        assert is_authorized_staff(None) is False

    def test_user_without_role_attribute_rejected(self):
        class NoRole:
            ID = 5
        assert is_authorized_staff(NoRole()) is False


class TestFetchStaffUpcomingReservations:
    def test_returns_only_reservations_for_given_staff(self, db):
        add_res(db, 1, 1, 1, "2026-12-02 10:00:00")   # staff 100
        add_res(db, 2, 3, 2, "2026-12-02 11:00:00")   # staff 200
        result = fetch_staff_upcoming_reservations(db, 100, NOW)
        assert [r["name"] for r in result] == ["Alice Adams"]

    def test_returns_required_fields(self, db):
        add_res(db, 1, 1, 1, "2026-12-02 10:00:00")
        (row,) = fetch_staff_upcoming_reservations(db, 100, NOW)
        assert row == {
            "dateTime": "2026-12-02 10:00:00",
            "name": "Alice Adams",
            "email": "alice@uni.edu",
            "courseCode": "CS101",
            "courseName": "Intro to CS",
        }

    def test_excludes_past_reservations(self, db):
        add_res(db, 1, 1, 1, "2026-11-30 10:00:00")
        add_res(db, 2, 1, 2, "2026-12-02 10:00:00")
        result = fetch_staff_upcoming_reservations(db, 100, NOW)
        assert [r["name"] for r in result] == ["Bob Brown"]

    def test_includes_reservation_exactly_at_from_datetime(self, db):
        add_res(db, 1, 1, 1, "2026-12-01 12:00:00")
        assert len(fetch_staff_upcoming_reservations(db, 100, NOW)) == 1

    def test_excludes_reservation_one_second_before_from_datetime(self, db):
        add_res(db, 1, 1, 1, "2026-12-01 11:59:59")
        assert fetch_staff_upcoming_reservations(db, 100, NOW) == []

    @pytest.mark.parametrize("status", ["Cancelled", "Pending", "Completed", "confirmed "])
    def test_only_confirmed_reservations_returned(self, db, status):
        add_res(db, 1, 1, 1, "2026-12-02 10:00:00", status=status)
        assert fetch_staff_upcoming_reservations(db, 100, NOW) == []

    def test_ordered_chronologically_ascending(self, db):
        add_res(db, 1, 1, 1, "2026-12-05 09:00:00")
        add_res(db, 2, 2, 2, "2026-12-02 09:00:00")
        add_res(db, 3, 1, 3, "2026-12-03 09:00:00")
        times = [r["dateTime"] for r in fetch_staff_upcoming_reservations(db, 100, NOW)]
        assert times == sorted(times)
        assert len(times) == 3

    def test_spans_multiple_courses_for_same_staff(self, db):
        add_res(db, 1, 1, 1, "2026-12-02 10:00:00")   # CS101
        add_res(db, 2, 2, 2, "2026-12-03 10:00:00")   # CS201
        codes = [r["courseCode"] for r in fetch_staff_upcoming_reservations(db, 100, NOW)]
        assert codes == ["CS101", "CS201"]

    def test_staff_with_no_office_hours_returns_empty(self, db):
        add_res(db, 1, 1, 1, "2026-12-02 10:00:00")
        assert fetch_staff_upcoming_reservations(db, 300, NOW) == []

    def test_staff_with_office_hours_but_no_reservations_returns_empty(self, db):
        assert fetch_staff_upcoming_reservations(db, 100, NOW) == []

    def test_unknown_staff_id_returns_empty(self, db):
        add_res(db, 1, 1, 1, "2026-12-02 10:00:00")
        assert fetch_staff_upcoming_reservations(db, 99999, NOW) == []

    def test_multiple_students_same_slot_all_returned(self, db):
        add_res(db, 1, 1, 1, "2026-12-02 10:00:00")
        add_res(db, 2, 1, 2, "2026-12-02 10:00:00")
        assert len(fetch_staff_upcoming_reservations(db, 100, NOW)) == 2

    def test_is_read_only(self, db):
        add_res(db, 1, 1, 1, "2026-12-02 10:00:00")
        before = db.execute("SELECT * FROM Reservation").fetchall()
        fetch_staff_upcoming_reservations(db, 100, NOW)
        assert db.execute("SELECT * FROM Reservation").fetchall() == before


SAMPLE = [
    {"dateTime": "2026-12-02 10:00:00", "name": "Alice Adams",
     "email": "alice@uni.edu", "courseCode": "CS101", "courseName": "Intro to CS"},
    {"dateTime": "2026-12-03 14:30:00", "name": "Bob Brown",
     "email": "bob@uni.edu", "courseCode": "CS201", "courseName": "Data Structures"},
]


class TestRenderReservationsList:
    def test_empty_list_shows_empty_state_only(self):
        lines, display = make_display()
        render_reservations_list([], display)
        assert lines == ["no upcoming office hours reservations"]

    def test_none_treated_as_empty(self):
        lines, display = make_display()
        render_reservations_list(None, display)
        assert lines == ["no upcoming office hours reservations"]

    def test_shows_header_before_reservations(self):
        lines, display = make_display()
        render_reservations_list(SAMPLE[:1], display)
        assert lines[0] == "upcoming office hours reservations:"

    def test_single_reservation_displays_all_fields(self):
        lines, display = make_display()
        render_reservations_list(SAMPLE[:1], display)
        assert lines[1:] == [
            "Time: Dec 02, 2026 10:00 AM",
            "Student: Alice Adams",
            "Email: alice@uni.edu",
            "Course: CS101 - Intro to CS",
        ]

    def test_multiple_reservations_preserve_input_order(self):
        lines, display = make_display()
        render_reservations_list(SAMPLE, display)
        students = [l for l in lines if l.startswith("Student:")]
        assert students == ["Student: Alice Adams", "Student: Bob Brown"]
        assert len(lines) == 1 + 4 * 2

    def test_does_not_show_empty_message_when_data_present(self):
        lines, display = make_display()
        render_reservations_list(SAMPLE, display)
        assert "no upcoming office hours reservations" not in lines

    def test_does_not_mutate_input(self):
        import copy
        original = copy.deepcopy(SAMPLE)
        render_reservations_list(SAMPLE, lambda _: None)
        assert SAMPLE == original


class SpyDB:
    def execute(self, *a, **k):
        raise AssertionError("DB must not be queried for unauthorized users")


class TestHandleViewUpcomingReservations:
    @pytest.mark.parametrize("user", [None, User(1, "student"), User(1, "admin"), User(1, None)])
    def test_unauthorized_user_gets_access_denied_and_no_query(self, user):
        lines, display = make_display()
        handle_view_upcoming_reservations(user, SpyDB(), display, now_fn=lambda: NOW)
        assert lines == ["access denied"]

    def test_authorized_staff_sees_own_reservations(self, db):
        add_res(db, 1, 1, 1, "2026-12-02 10:00:00")
        add_res(db, 2, 3, 2, "2026-12-02 11:00:00")   # other staff's
        lines, display = make_display()
        handle_view_upcoming_reservations(User(100, "staff"), db, display, now_fn=lambda: NOW)
        assert "Student: Alice Adams" in lines
        assert "Student: Bob Brown" not in lines
        assert "access denied" not in lines

    def test_authorized_staff_with_no_reservations_sees_empty_state(self, db):
        lines, display = make_display()
        handle_view_upcoming_reservations(User(100, "staff"), db, display, now_fn=lambda: NOW)
        assert lines == ["no upcoming office hours reservations"]

    def test_staff_with_no_office_hours_sees_empty_state(self, db):
        add_res(db, 1, 1, 1, "2026-12-02 10:00:00")
        lines, display = make_display()
        handle_view_upcoming_reservations(User(300, "staff"), db, display, now_fn=lambda: NOW)
        assert lines == ["no upcoming office hours reservations"]

    def test_uses_current_time_as_cutoff(self, db):
        add_res(db, 1, 1, 1, "2026-12-01 09:00:00")   # before NOW
        add_res(db, 2, 1, 2, "2026-12-01 15:00:00")   # after NOW
        lines, display = make_display()
        handle_view_upcoming_reservations(User(100, "staff"), db, display, now_fn=lambda: NOW)
        assert "Student: Bob Brown" in lines
        assert "Student: Alice Adams" not in lines

    def test_passes_current_user_id_to_fetch(self, monkeypatch):
        calls = []

        def fake_fetch(db, staff_id, from_dt):
            calls.append((staff_id, from_dt))
            return []

        monkeypatch.setattr(pb11, "fetch_staff_upcoming_reservations", fake_fetch)
        lines, display = make_display()
        handle_view_upcoming_reservations(User(100, "staff"), object(), display, now_fn=lambda: NOW)
        assert calls == [(100, NOW)]

    def test_cancelled_reservations_never_displayed_end_to_end(self, db):
        add_res(db, 1, 1, 1, "2026-12-02 10:00:00", status="Cancelled")
        lines, display = make_display()
        handle_view_upcoming_reservations(User(100, "staff"), db, display, now_fn=lambda: NOW)
        assert lines == ["no upcoming office hours reservations"]




