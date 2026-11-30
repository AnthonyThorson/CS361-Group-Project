# PB-08: View office-hour schedules by course or staff member
# Assumed routes:
#   courses:schedule        -> /courses/<id>/schedule/             (by course)
#   courses:staff_schedule  -> /courses/staff/<user_id>/schedule/  (by staff member)
# Assumed GET filters: staff (user id), from_date, to_date (YYYY-MM-DD)
# Students see office hours but not staff availability ranges.
from datetime import time, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase, override_settings
from django.urls import NoReverseMatch, reverse
from django.utils import timezone

from OfficeHourSchedulingApp.models import (
    Availability,
    Course,
    Enrollment,
    OfficeHour,
    StaffAssignment,
)

FAST_HASHER = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@override_settings(PASSWORD_HASHERS=FAST_HASHER)
class ScheduleTestCase(TestCase):
    password = "A-strong-test-password-42!"

    def setUp(self):
        self.user_model = get_user_model()
        for name in ("Administrator", "Instructor", "TA", "Student"):
            Group.objects.get_or_create(name=name)

        self.admin = self.make_user("admin@example.test", "", superuser=True)
        self.client.force_login(self.admin)

        self.instructor = self.make_user("ada@example.test", "Ada", "Instructor")
        self.ta = self.make_user("grace@example.test", "Grace", "TA")
        self.other_ta = self.make_user("linus@example.test", "Linus", "TA")
        self.student = self.make_user("charles@example.test", "Charles", "Student")

        self.course = Course.objects.create(
            course_number="CS361", course_name="Software Engineering"
        )
        self.other_course = Course.objects.create(
            course_number="CS337", course_name="Data Structures"
        )

    def make_user(self, email, first_name, *groups, superuser=False, **extra):
        manager = self.user_model.objects
        create = manager.create_superuser if superuser else manager.create_user
        if self.user_model.USERNAME_FIELD == "email":
            user = create(
                email=email, password=self.password, first_name=first_name, **extra
            )
        else:
            user = create(
                username=email.split("@")[0],
                email=email,
                password=self.password,
                first_name=first_name,
                **extra,
            )
        for name in groups:
            user.groups.add(Group.objects.get(name=name))
        return user

    def course_url(self, course_id=None):
        course_id = course_id or self.course.pk
        try:
            return reverse("schedule:schedule", args=[course_id])
        except NoReverseMatch:
            return f"/courses/{course_id}/schedule/"

    def staff_url(self, user_id):
        try:
            return reverse("schedule:staff_schedule", args=[user_id])
        except NoReverseMatch:
            return f"/courses/staff/{user_id}/schedule/"

    def assignments_url(self, course_id=None):
        course_id = course_id or self.course.pk
        try:
            return reverse("schedule:assignments", args=[course_id])
        except NoReverseMatch:
            return f"/courses/{course_id}/assignments/"

    def assign(self, user, course, role):
        return StaffAssignment.objects.create(course=course, user=user, role=role)

    def day(self, days_from_today):
        return timezone.localdate() + timedelta(days=days_from_today)

    def availability(
        self, assignment, location, *, days=2, start=time(9), end=time(10)
    ):
        return Availability.objects.create(
            assignment=assignment,
            date=self.day(days),
            start_time=start,
            end_time=end,
            location=location,
        )

    def office_hour(
        self, assignment, location, *, days=2, start=time(14), end=time(15)
    ):
        return OfficeHour.objects.create(
            assignment=assignment,
            date=self.day(days),
            start_time=start,
            end_time=end,
            location=location,
        )

    def assert_redirects_to_login(self, url):
        self.client.logout()

        response = self.client.get(url)

        self.assertRedirects(
            response, f"{reverse('login')}?next={url}", fetch_redirect_response=False
        )

    def assert_error_text(self, response):
        text = response.content.decode(errors="replace").lower()
        self.assertTrue(any(term in text for term in ("invalid", "valid", "error")))


class CourseScheduleTests(ScheduleTestCase):
    def test_administrator_sees_course_staff_availability_and_office_hours(self):
        instructor = self.assign(self.instructor, self.course, "Instructor")
        ta = self.assign(self.ta, self.course, "TA")
        self.availability(instructor, "Avail Room 1")
        self.office_hour(ta, "Office Room 1")

        response = self.client.get(self.course_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "CS361")
        self.assertContains(response, "Ada")
        self.assertContains(response, "Grace")
        self.assertContains(response, "Avail Room 1")
        self.assertContains(response, "Office Room 1")

    def test_schedule_only_shows_data_from_the_selected_course(self):
        mine = self.assign(self.ta, self.course, "TA")
        theirs = self.assign(self.other_ta, self.other_course, "TA")
        self.office_hour(mine, "Mine Room")
        self.office_hour(theirs, "Theirs Room")

        response = self.client.get(self.course_url())

        self.assertContains(response, "Mine Room")
        self.assertNotContains(response, "Theirs Room")
        self.assertNotContains(response, "Linus")

    def test_administrator_can_open_every_course_schedule(self):
        for course in (self.course, self.other_course):
            with self.subTest(course=course.course_number):
                response = self.client.get(self.course_url(course.pk))
                self.assertEqual(response.status_code, 200)

    def test_assigned_staff_and_enrolled_student_can_view_their_course(self):
        self.assign(self.instructor, self.course, "Instructor")
        self.assign(self.ta, self.course, "TA")
        Enrollment.objects.create(course=self.course, student=self.student)
        users = [
            ("instructor", self.instructor),
            ("ta", self.ta),
            ("student", self.student),
        ]

        for role, user in users:
            with self.subTest(role=role):
                self.client.force_login(user)
                response = self.client.get(self.course_url())
                self.assertEqual(response.status_code, 200)

    def test_users_unrelated_to_the_course_cannot_view_its_schedule(self):
        self.assign(self.instructor, self.other_course, "Instructor")
        Enrollment.objects.create(course=self.other_course, student=self.student)
        users = [
            ("instructor", self.instructor),
            ("ta", self.ta),
            ("student", self.student),
        ]

        for role, user in users:
            with self.subTest(role=role):
                self.client.force_login(user)
                response = self.client.get(self.course_url())
                self.assertEqual(response.status_code, 403)

    def test_student_sees_office_hours_but_not_staff_availability(self):
        ta = self.assign(self.ta, self.course, "TA")
        self.availability(ta, "Private Avail Room")
        self.office_hour(ta, "Public Office Room")
        Enrollment.objects.create(course=self.course, student=self.student)
        self.client.force_login(self.student)

        response = self.client.get(self.course_url())

        self.assertContains(response, "Public Office Room")
        self.assertNotContains(response, "Private Avail Room")

    def test_course_without_staff_or_hours_shows_empty_state(self):
        response = self.client.get(self.course_url())

        self.assertEqual(response.status_code, 200)
        text = response.content.decode(errors="replace").lower()
        self.assertTrue(
            any(
                term in text
                for term in ("no staff", "no office hours", "nothing scheduled")
            )
        )

    def test_staff_filter_limits_office_hours_to_one_staff_member(self):
        ta = self.assign(self.ta, self.course, "TA")
        other = self.assign(self.other_ta, self.course, "TA")
        self.office_hour(ta, "Grace Room")
        self.office_hour(other, "Linus Room")

        response = self.client.get(self.course_url(), {"staff": self.ta.pk})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Grace Room")
        self.assertNotContains(response, "Linus Room")

    def test_date_filter_limits_displayed_office_hours(self):
        ta = self.assign(self.ta, self.course, "TA")
        self.office_hour(ta, "Soon Room", days=2)
        self.office_hour(ta, "Later Room", days=20)

        response = self.client.get(
            self.course_url(),
            {"from_date": self.day(0).isoformat(), "to_date": self.day(7).isoformat()},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Soon Room")
        self.assertNotContains(response, "Later Room")

    def test_invalid_filters_stay_on_page_and_report_errors(self):
        self.assign(self.ta, self.course, "TA")
        bad_filters = [
            {"from_date": self.day(10).isoformat(), "to_date": self.day(1).isoformat()},
            {"from_date": "not-a-date"},
            {"staff": "abc"},
            {"staff": self.other_ta.pk},
        ]

        for params in bad_filters:
            with self.subTest(params=params):
                response = self.client.get(self.course_url(), params)

                self.assertEqual(response.status_code, 200)
                self.assert_error_text(response)

    def test_administrator_sees_assign_staff_link_but_students_do_not(self):
        Enrollment.objects.create(course=self.course, student=self.student)

        admin_response = self.client.get(self.course_url())
        self.assertContains(admin_response, self.assignments_url())

        self.client.force_login(self.student)
        student_response = self.client.get(self.course_url())
        self.assertNotContains(student_response, self.assignments_url())

    def test_nonexistent_course_returns_not_found(self):
        response = self.client.get(self.course_url(999999))

        self.assertEqual(response.status_code, 404)

    def test_anonymous_user_is_redirected_to_login(self):
        self.assert_redirects_to_login(self.course_url())


class StaffScheduleTests(ScheduleTestCase):
    def test_administrator_sees_staff_member_across_all_courses(self):
        first = self.assign(self.ta, self.course, "TA")
        second = self.assign(self.ta, self.other_course, "TA")
        self.office_hour(first, "CS361 Room")
        self.office_hour(second, "CS337 Room")

        response = self.client.get(self.staff_url(self.ta.pk))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Grace")
        self.assertContains(response, "CS361")
        self.assertContains(response, "CS337")
        self.assertContains(response, "CS361 Room")
        self.assertContains(response, "CS337 Room")

    def test_availability_and_office_hours_are_both_listed(self):
        assignment = self.assign(self.ta, self.course, "TA")
        self.availability(assignment, "Avail Room")
        self.office_hour(assignment, "Office Room")

        response = self.client.get(self.staff_url(self.ta.pk))

        self.assertContains(response, "Avail Room")
        self.assertContains(response, "Office Room")

    def test_only_the_selected_staff_members_data_is_shown(self):
        mine = self.assign(self.ta, self.course, "TA")
        theirs = self.assign(self.other_ta, self.course, "TA")
        self.office_hour(mine, "Grace Room")
        self.office_hour(theirs, "Linus Room")

        response = self.client.get(self.staff_url(self.ta.pk))

        self.assertContains(response, "Grace Room")
        self.assertNotContains(response, "Linus Room")

    def test_entries_are_sorted_by_date_then_start_time(self):
        assignment = self.assign(self.ta, self.course, "TA")
        self.office_hour(assignment, "Third Room", days=5)
        self.office_hour(
            assignment, "Second Room", days=2, start=time(15), end=time(16)
        )
        self.office_hour(assignment, "First Room", days=2, start=time(9), end=time(10))

        response = self.client.get(self.staff_url(self.ta.pk))

        self.assertEqual(response.status_code, 200)
        text = response.content.decode(errors="replace")
        positions = [text.index(room) for room in ("First", "Second", "Third")]
        self.assertEqual(positions, sorted(positions))

    def test_staff_member_without_assignments_shows_empty_state(self):
        response = self.client.get(self.staff_url(self.other_ta.pk))

        self.assertEqual(response.status_code, 200)
        text = response.content.decode(errors="replace").lower()
        self.assertTrue(
            any(
                term in text
                for term in ("no courses", "no office hours", "nothing scheduled")
            )
        )

    def test_date_range_filter_limits_displayed_entries(self):
        assignment = self.assign(self.ta, self.course, "TA")
        self.office_hour(assignment, "Soon Room", days=2)
        self.office_hour(assignment, "Later Room", days=20)

        response = self.client.get(
            self.staff_url(self.ta.pk),
            {"from_date": self.day(0).isoformat(), "to_date": self.day(7).isoformat()},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Soon Room")
        self.assertNotContains(response, "Later Room")

    def test_invalid_date_range_stays_on_page_and_reports_errors(self):
        bad_ranges = [
            {"from_date": self.day(10).isoformat(), "to_date": self.day(1).isoformat()},
            {"from_date": "not-a-date", "to_date": self.day(1).isoformat()},
        ]

        for params in bad_ranges:
            with self.subTest(params=params):
                response = self.client.get(self.staff_url(self.ta.pk), params)

                self.assertEqual(response.status_code, 200)
                self.assert_error_text(response)

    def test_unknown_or_non_staff_account_returns_not_found(self):
        cases = [("unknown", 999999), ("student", self.student.pk)]

        for label, user_id in cases:
            with self.subTest(target=label):
                response = self.client.get(self.staff_url(user_id))
                self.assertEqual(response.status_code, 404)

    def test_only_administrators_can_view_a_staff_schedule(self):
        non_admins = [
            ("instructor", self.instructor),
            ("ta viewing own schedule", self.ta),
            ("student", self.student),
        ]

        for label, user in non_admins:
            with self.subTest(user=label):
                self.client.force_login(user)
                response = self.client.get(self.staff_url(self.ta.pk))
                self.assertEqual(response.status_code, 403)

    def test_anonymous_user_is_redirected_to_login(self):
        self.assert_redirects_to_login(self.staff_url(self.ta.pk))
