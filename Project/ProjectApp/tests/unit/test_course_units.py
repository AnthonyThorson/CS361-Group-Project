"""Direct tests of course validation and persistence without HTTP requests."""

from datetime import date, time

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase

from ... import services
from ...forms import AvailabilityForm, AvailabilityFormSet
from ...models import Availability, Course, StaffAssignment
from ...roles import INSTRUCTOR, TA, is_administrator


class CourseValidationTests(SimpleTestCase):
    def test_course_model_trims_number_and_name(self):
        course = Course(course_number="  CS361 ", course_name=" Software Engineering ")
        course.clean()
        self.assertEqual(course.course_number, "CS361")
        self.assertEqual(course.course_name, "Software Engineering")

    def test_course_model_reports_both_whitespace_only_fields(self):
        course = Course(course_number="  ", course_name="\t")
        with self.assertRaises(ValidationError) as caught:
            course.clean()
        self.assertEqual(set(caught.exception.message_dict), {"course_number", "course_name"})


class AvailabilityValidationTests(SimpleTestCase):
    def range_payload(self, **overrides):
        return {
            "date": "2030-09-04",
            "start_time": "10:00",
            "end_time": "10:01",
            "location": "  Room 180  ",
            **overrides,
        }

    def test_form_returns_typed_values_and_accepts_a_positive_interval(self):
        form = AvailabilityForm(self.range_payload())
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data, {
            "date": date(2030, 9, 4),
            "start_time": time(10),
            "end_time": time(10, 1),
            "location": "Room 180",
        })

    def test_form_rejects_equal_or_earlier_end_time_on_end_field(self):
        for end in ("10:00", "09:59"):
            with self.subTest(end=end):
                form = AvailabilityForm(self.range_payload(end_time=end))
                self.assertFalse(form.is_valid())
                self.assertEqual(set(form.errors), {"end_time"})

    def test_model_also_rejects_invalid_range_when_called_without_form(self):
        availability = Availability(start_time=time(10), end_time=time(10))
        with self.assertRaises(ValidationError) as caught:
            availability.clean()
        self.assertIn("end_time", caught.exception.message_dict)

    def test_formset_requires_a_range_after_marked_rows_are_removed(self):
        data = {
            "ta1-TOTAL_FORMS": "1",
            "ta1-INITIAL_FORMS": "0",
            "ta1-0-DELETE": "on",
        }
        data.update({f"ta1-0-{field}": value for field, value in self.range_payload().items()})
        formset = AvailabilityFormSet(data, prefix="ta1")
        self.assertFalse(formset.is_valid())
        self.assertEqual(formset.non_form_errors().as_data()[0].code, "too_few_forms")


class CourseServiceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.instructor = User.objects.create_user(
            username="instructor@example.test", email="instructor@example.test", role=User.Role.LECTURER,
        )
        cls.ta1 = User.objects.create_user(
            username="ta1@example.test", email="ta1@example.test", role=User.Role.TA,
        )
        cls.ta2 = User.objects.create_user(
            username="ta2@example.test", email="ta2@example.test", role=User.Role.TA,
        )

    def staff(self):
        ranges = [{
            "date": date(2030, 9, 4),
            "start_time": time(10),
            "end_time": time(11),
            "location": "Room 180",
        }]
        return [(self.instructor, INSTRUCTOR, ranges), (self.ta1, TA, ranges), (self.ta2, TA, ranges)]

    def create(self, staff):
        return services.create_course(course_number="CS361", course_name="Software Engineering", staff=staff)

    def assert_no_course_records(self):
        self.assertFalse(Course.objects.exists())
        self.assertFalse(StaffAssignment.objects.exists())
        self.assertFalse(Availability.objects.exists())

    def test_course_service_rejects_missing_or_extra_staff(self):
        staff = self.staff()
        for assignments in (staff[:-1], staff + [staff[-1]]):
            with self.subTest(count=len(assignments)):
                with self.assertRaisesMessage(ValidationError, "one instructor and two TAs"):
                    self.create(assignments)
                self.assert_no_course_records()

    def test_course_service_rejects_the_same_person_twice(self):
        staff = self.staff()
        staff[2] = staff[1]
        with self.assertRaisesMessage(ValidationError, "different people"):
            self.create(staff)
        self.assert_no_course_records()

    def test_course_service_rolls_back_when_the_last_staff_member_has_no_availability(self):
        staff = self.staff()
        staff[2] = (self.ta2, TA, [])
        with self.assertRaisesMessage(ValidationError, "at least one available time range"):
            self.create(staff)
        self.assert_no_course_records()

    def test_course_service_rechecks_a_staff_members_current_role(self):
        staff = self.staff()
        get_user_model().objects.filter(pk=self.ta2.pk).update(role=get_user_model().Role.STUDENT)
        with self.assertRaisesMessage(ValidationError, "no longer available"):
            self.create(staff)
        self.assert_no_course_records()

    def test_course_service_rechecks_that_a_staff_account_still_exists(self):
        staff = self.staff()
        get_user_model().objects.filter(pk=self.ta2.pk).delete()
        with self.assertRaisesMessage(ValidationError, "no longer available"):
            self.create(staff)
        self.assert_no_course_records()

    def test_course_service_rechecks_that_a_staff_account_is_active(self):
        staff = self.staff()
        get_user_model().objects.filter(pk=self.ta2.pk).update(is_active=False)
        with self.assertRaisesMessage(ValidationError, "no longer available"):
            self.create(staff)
        self.assert_no_course_records()

    def test_delete_service_reports_a_missing_course(self):
        with self.assertRaises(Course.DoesNotExist):
            services.delete_course(123)
        self.assert_no_course_records()


class AdministratorRuleTests(TestCase):
    def test_active_admin_role_allows_access_but_staff_flag_alone_does_not(self):
        User = get_user_model()
        user = User.objects.create_user(username="staff@example.test", is_staff=True)
        self.assertFalse(is_administrator(user))
        user.role = User.Role.ADMIN
        self.assertTrue(is_administrator(user))
        user.is_active = False
        self.assertFalse(is_administrator(user))

    def test_anonymous_user_is_not_an_administrator(self):
        self.assertFalse(is_administrator(AnonymousUser()))
