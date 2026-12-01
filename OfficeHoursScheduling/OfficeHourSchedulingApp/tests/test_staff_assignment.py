# PB-07: Assign staff members (Instructor / TA) to courses
# Assumed route: courses:assignments -> /courses/<id>/assignments/
# POST fields: action=add (user, role) or action=remove (assignment)
from datetime import date, time

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client, TestCase, override_settings
from django.urls import NoReverseMatch, reverse

from OfficeHourSchedulingApp.models import (
    Availability,
    Course,
    OfficeHour,
    Reservation,
    StaffAssignment,
)

FAST_HASHER = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@override_settings(PASSWORD_HASHERS=FAST_HASHER)
class AssignStaffToCourseTests(TestCase):
    password = "A-strong-test-password-42!"

    def setUp(self):
        self.user_model = get_user_model()
        for name in ("Administrator", "Instructor", "TA", "Student"):
            Group.objects.get_or_create(name=name)

        self.admin = self.make_user("admin@example.test", "", superuser=True)
        self.client.force_login(self.admin)

        self.instructor = self.make_user("ada@example.test", "Ada", "Instructor")
        self.other_instructor = self.make_user(
            "alan@example.test", "Alan", "Instructor"
        )
        self.ta = self.make_user("grace@example.test", "Grace", "TA")
        self.other_ta = self.make_user("linus@example.test", "Linus", "TA")
        self.student = self.make_user("charles@example.test", "Charles", "Student")
        self.inactive_ta = self.make_user(
            "ivan@example.test", "Ivan", "TA", is_active=False
        )

        self.course = Course.objects.create(
            course_number="CS361", course_name="Software Engineering"
        )
        self.other_course = Course.objects.create(
            course_number="CS337", course_name="Data Structures"
        )
        self.instructor_assignment = StaffAssignment.objects.create(
            course=self.course, user=self.instructor, role="Instructor"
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

    def assignments_url(self, course_id=None):
        course_id = course_id or self.course.pk
        try:
            return reverse("schedule:assignments", args=[course_id])
        except NoReverseMatch:
            return f"/courses/{course_id}/assignments/"

    def detail_url(self, course_id=None):
        return reverse("courses:detail", args=[course_id or self.course.pk])

    def post_add(self, user_id, role, *, course_id=None):
        return self.client.post(
            self.assignments_url(course_id),
            {"action": "add", "user": user_id, "role": role},
            follow=True,
        )

    def post_remove(self, assignment_id, *, course_id=None):
        return self.client.post(
            self.assignments_url(course_id),
            {"action": "remove", "assignment": assignment_id},
            follow=True,
        )

    def record_snapshot(self):
        models = (
            Course,
            StaffAssignment,
            Availability,
            OfficeHour,
            Reservation,
            self.user_model,
        )
        snapshot = {
            model.__name__: list(model.objects.order_by("pk").values())
            for model in models
        }
        for row in snapshot[self.user_model.__name__]:
            row.pop("last_login", None)
        return snapshot

    def assert_rejected(self, payload, *, course_id=None):
        before = self.record_snapshot()

        response = self.client.post(
            self.assignments_url(course_id), payload, follow=True
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(before, self.record_snapshot())
        return response

    def test_assignment_page_lists_only_active_instructor_and_ta_accounts(self):
        response = self.client.get(self.assignments_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Alan")
        self.assertContains(response, "Grace")
        self.assertNotContains(response, "Charles")
        self.assertNotContains(response, "Ivan")

    def test_assignment_page_shows_only_this_courses_current_staff(self):
        StaffAssignment.objects.create(
            course=self.other_course, user=self.inactive_ta, role="TA"
        )

        response = self.client.get(self.assignments_url())

        self.assertContains(response, "Ada")
        self.assertNotContains(response, "Ivan")

    def test_successfully_assign_ta_to_a_course(self):
        response = self.post_add(self.ta.pk, "TA")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            StaffAssignment.objects.filter(
                course=self.course, user=self.ta, role="TA"
            ).exists()
        )

    def test_successfully_assign_instructor_to_a_course_without_one(self):
        response = self.post_add(
            self.other_instructor.pk, "Instructor", course_id=self.other_course.pk
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            StaffAssignment.objects.filter(
                course=self.other_course, user=self.other_instructor, role="Instructor"
            ).exists()
        )

    def test_new_assignment_is_displayed_on_the_course_detail_page(self):
        self.post_add(self.ta.pk, "TA")

        response = self.client.get(self.detail_url())

        self.assertContains(response, "Grace")

    def test_same_staff_member_can_be_assigned_to_different_courses(self):
        self.post_add(self.ta.pk, "TA")
        self.post_add(self.ta.pk, "TA", course_id=self.other_course.pk)

        self.assertEqual(StaffAssignment.objects.filter(user=self.ta).count(), 2)

    def test_course_cannot_get_a_second_instructor(self):
        self.assert_rejected(
            {"action": "add", "user": self.other_instructor.pk, "role": "Instructor"}
        )

    def test_duplicate_assignment_is_rejected(self):
        self.post_add(self.ta.pk, "TA")

        self.assert_rejected({"action": "add", "user": self.ta.pk, "role": "TA"})

    def test_account_must_belong_to_the_selected_role_group(self):
        cases = [
            ("ta as instructor", self.ta, "Instructor"),
            ("instructor as ta", self.other_instructor, "TA"),
            ("student as ta", self.student, "TA"),
            ("student as instructor", self.student, "Instructor"),
        ]

        for label, user, role in cases:
            with self.subTest(case=label):
                self.assert_rejected(
                    {"action": "add", "user": user.pk, "role": role},
                    course_id=self.other_course.pk,
                )

    def test_inactive_account_cannot_be_assigned(self):
        self.assert_rejected(
            {"action": "add", "user": self.inactive_ta.pk, "role": "TA"}
        )

    def test_missing_unknown_or_invalid_user_or_role_is_rejected(self):
        cases = [
            {"action": "add", "user": "", "role": "TA"},
            {"action": "add", "user": 999999, "role": "TA"},
            {"action": "add", "user": "abc", "role": "TA"},
            {"action": "add", "user": self.ta.pk, "role": ""},
            {"action": "add", "user": self.ta.pk, "role": "Student"},
            {"action": "add", "user": self.ta.pk},
        ]

        for payload in cases:
            with self.subTest(payload=payload):
                self.assert_rejected(payload)

    def test_unknown_or_missing_action_does_not_change_anything(self):
        before = self.record_snapshot()

        for action in ("", "delete", "ADD", "update"):
            with self.subTest(action=action):
                self.client.post(
                    self.assignments_url(),
                    {
                        "action": action,
                        "user": self.ta.pk,
                        "role": "TA",
                        "assignment": self.instructor_assignment.pk,
                    },
                    follow=True,
                )

                self.assertEqual(before, self.record_snapshot())

    def test_successfully_remove_assignment_and_its_staff_records(self):
        assignment = StaffAssignment.objects.create(
            course=self.course, user=self.ta, role="TA"
        )
        elsewhere = StaffAssignment.objects.create(
            course=self.other_course, user=self.ta, role="TA"
        )

        response = self.post_remove(assignment.pk)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(StaffAssignment.objects.filter(pk=assignment.pk).exists())
        self.assertTrue(StaffAssignment.objects.filter(pk=elsewhere.pk).exists())
        self.assertTrue(
            StaffAssignment.objects.filter(pk=self.instructor_assignment.pk).exists()
        )
        self.assertNotContains(self.client.get(self.detail_url()), "Grace")

    def test_removing_assignment_also_removes_its_availability_and_office_hours(self):
        assignment = StaffAssignment.objects.create(
            course=self.course, user=self.ta, role="TA"
        )
        Availability.objects.create(
            assignment=assignment,
            date=date(2026, 12, 1),
            start_time=time(10),
            end_time=time(11),
            location="EMS E180",
        )
        OfficeHour.objects.create(
            assignment=assignment,
            date=date(2026, 12, 1),
            start_time=time(12),
            end_time=time(13),
            location="EMS E180",
        )

        self.post_remove(assignment.pk)

        self.assertEqual(Availability.objects.count(), 0)
        self.assertEqual(OfficeHour.objects.count(), 0)

    def test_cannot_remove_assignment_belonging_to_another_course(self):
        elsewhere = StaffAssignment.objects.create(
            course=self.other_course, user=self.ta, role="TA"
        )

        self.assert_rejected({"action": "remove", "assignment": elsewhere.pk})

        self.assertTrue(StaffAssignment.objects.filter(pk=elsewhere.pk).exists())

    def test_removing_unknown_or_missing_assignment_does_not_change_anything(self):
        for value in (999999, "abc", ""):
            with self.subTest(assignment=value):
                self.assert_rejected({"action": "remove", "assignment": value})

    def test_only_administrators_can_open_or_change_assignments(self):
        plain_staff_instructor = self.make_user(
            "staffer@example.test", "Stan", "Instructor", is_staff=True
        )
        non_admins = [
            ("instructor", self.instructor),
            ("ta", self.ta),
            ("student", self.student),
            ("is_staff instructor", plain_staff_instructor),
        ]
        before = self.record_snapshot()

        for label, user in non_admins:
            with self.subTest(user=label):
                self.client.force_login(user)

                get_response = self.client.get(self.assignments_url())
                add_response = self.client.post(
                    self.assignments_url(),
                    {"action": "add", "user": self.ta.pk, "role": "TA"},
                )
                remove_response = self.client.post(
                    self.assignments_url(),
                    {
                        "action": "remove",
                        "assignment": self.instructor_assignment.pk,
                    },
                )

                self.assertEqual(get_response.status_code, 403)
                self.assertEqual(add_response.status_code, 403)
                self.assertEqual(remove_response.status_code, 403)
                self.assertEqual(before, self.record_snapshot())

    def test_administrator_group_member_can_assign_staff(self):
        group_admin = self.make_user("boss@example.test", "Boss", "Administrator")
        self.client.force_login(group_admin)

        response = self.post_add(self.ta.pk, "TA")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            StaffAssignment.objects.filter(course=self.course, user=self.ta).exists()
        )

    def test_anonymous_user_is_redirected_to_login(self):
        self.client.logout()
        url = self.assignments_url()

        response = self.client.get(url)

        self.assertRedirects(
            response, f"{reverse('login')}?next={url}", fetch_redirect_response=False
        )

    def test_post_without_csrf_token_is_rejected_and_changes_nothing(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.admin)
        before = self.record_snapshot()

        response = csrf_client.post(
            self.assignments_url(),
            {"action": "add", "user": self.ta.pk, "role": "TA"},
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(before, self.record_snapshot())

    def test_assignment_page_for_nonexistent_course_returns_not_found(self):
        response = self.client.get(self.assignments_url(course_id=999999))

        self.assertEqual(response.status_code, 404)
