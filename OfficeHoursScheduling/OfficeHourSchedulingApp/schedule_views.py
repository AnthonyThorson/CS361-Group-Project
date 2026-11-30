from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View

from .models import Availability, Course, Enrollment, OfficeHour, StaffAssignment
from .roles import INSTRUCTOR, TA, is_administrator
from .views import AdministratorRequiredMixin

STAFF_ROLES = (INSTRUCTOR, TA)


def display_name(user):
    return user.get_full_name() or user.get_username()


class DateRangeForm(forms.Form):
    from_date = forms.DateField(required=False)
    to_date = forms.DateField(required=False)

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get("from_date"), cleaned.get("to_date")
        if start and end and start > end:
            raise ValidationError(
                "Invalid date range: the end date must not be before the start date."
            )
        return cleaned


class CourseScheduleFilterForm(DateRangeForm):
    staff = forms.ModelChoiceField(queryset=None, required=False)

    def __init__(self, *args, course, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["staff"].queryset = (
            get_user_model().objects.filter(course_staff_assignments__course=course).distinct()
        )


def read_filters(form):
    """Return the cleaned filters, or {} when no filter was sent or it is invalid."""
    if form.is_bound and form.is_valid():
        return form.cleaned_data
    return {}


def limit_to_dates(queryset, filters):
    if filters.get("from_date"):
        queryset = queryset.filter(date__gte=filters["from_date"])
    if filters.get("to_date"):
        queryset = queryset.filter(date__lte=filters["to_date"])
    return queryset


class CourseAssignmentsView(AdministratorRequiredMixin, View):
    """PB-07: administrators add and remove Instructor / TA assignments on a course."""

    template_name = "courses/assignments.html"

    def get(self, request, pk):
        course = get_object_or_404(Course, pk=pk)
        return self.render_page(request, course)

    def post(self, request, pk):
        course = get_object_or_404(Course, pk=pk)
        action = request.POST.get("action")
        if action == "add":
            return self.add(request, course)
        if action == "remove":
            return self.remove(request, course)
        return self.render_page(request, course, ["Choose a valid action."])

    def render_page(self, request, course, errors=()):
        assignments = course.staff_assignments.select_related("user").order_by(
            "role", "user__first_name", "user__last_name", "pk"
        )
        candidates = (
            get_user_model()
            .objects.filter(is_active=True, groups__name__in=STAFF_ROLES)
            .exclude(course_staff_assignments__course=course)
            .distinct()
            .prefetch_related("groups")
            .order_by("first_name", "last_name", "pk")
        )
        choices = []
        for user in candidates:
            roles = [role for role in STAFF_ROLES if role in {g.name for g in user.groups.all()}]
            choices.append((user.pk, f"{display_name(user)} ({user.email}) — {', '.join(roles)}"))
        context = {
            "course": course,
            "assignments": assignments,
            "choices": choices,
            "roles": STAFF_ROLES,
            "errors": list(errors),
        }
        return render(request, self.template_name, context)

    def add(self, request, course):
        role = request.POST.get("role", "")
        if role not in STAFF_ROLES:
            return self.render_page(request, course, ["Select a valid role."])
        try:
            user = get_user_model().objects.get(pk=request.POST.get("user"))
        except (ValueError, TypeError, get_user_model().DoesNotExist):
            return self.render_page(request, course, ["Select a valid staff account."])

        if course.staff_assignments.filter(user=user).exists():
            return self.render_page(
                request, course, [f"{display_name(user)} is already assigned to this course."]
            )
        if role == INSTRUCTOR and course.staff_assignments.filter(role=INSTRUCTOR).exists():
            return self.render_page(request, course, ["This course already has an instructor."])

        assignment = StaffAssignment(course=course, user=user, role=role)
        try:
            with transaction.atomic():
                assignment.full_clean()
                assignment.save()
        except ValidationError as error:
            return self.render_page(request, course, error.messages)
        except IntegrityError:
            return self.render_page(request, course, ["The assignment could not be saved."])

        messages.success(request, f"{display_name(user)} was assigned as {role}.")
        return redirect("schedule:assignments", pk=course.pk)

    def remove(self, request, course):
        try:
            assignment = course.staff_assignments.select_related("user").get(
                pk=request.POST.get("assignment")
            )
        except (ValueError, TypeError, StaffAssignment.DoesNotExist):
            return self.render_page(request, course, ["Select a valid assignment to remove."])

        name = display_name(assignment.user)
        assignment.delete()
        messages.success(request, f"{name} was removed from this course.")
        return redirect("schedule:assignments", pk=course.pk)


class CourseScheduleView(LoginRequiredMixin, UserPassesTestMixin, View):
    """PB-08 (by course): administrators, assigned staff and enrolled students."""

    template_name = "courses/schedule.html"

    def test_func(self):
        self.course = get_object_or_404(Course, pk=self.kwargs["pk"])
        user = self.request.user
        if is_administrator(user):
            self.can_see_availability = True
            return True
        if StaffAssignment.objects.filter(course=self.course, user=user).exists():
            self.can_see_availability = True
            return True
        if Enrollment.objects.filter(course=self.course, student=user).exists():
            self.can_see_availability = False
            return True
        return False

    def get(self, request, pk):
        form = CourseScheduleFilterForm(request.GET or None, course=self.course)
        filters = read_filters(form)

        office_hours = OfficeHour.objects.filter(assignment__course=self.course)
        availability = Availability.objects.filter(assignment__course=self.course)
        if filters.get("staff"):
            office_hours = office_hours.filter(assignment__user=filters["staff"])
            availability = availability.filter(assignment__user=filters["staff"])

        context = {
            "course": self.course,
            "form": form,
            "assignments": self.course.staff_assignments.select_related("user").order_by(
                "role", "user__first_name", "user__last_name", "pk"
            ),
            "office_hours": limit_to_dates(office_hours, filters).select_related(
                "assignment__user"
            ),
            "availability": (
                limit_to_dates(availability, filters).select_related("assignment__user")
                if self.can_see_availability
                else None
            ),
            "can_assign": is_administrator(request.user),
        }
        return render(request, self.template_name, context)


class StaffScheduleView(AdministratorRequiredMixin, View):
    """PB-08 (by staff member): administrators only."""

    template_name = "courses/staff_schedule.html"

    def get(self, request, user_id):
        staff = get_object_or_404(
            get_user_model().objects.filter(groups__name__in=STAFF_ROLES).distinct(),
            pk=user_id,
        )
        form = DateRangeForm(request.GET or None)
        filters = read_filters(form)

        office_hours = OfficeHour.objects.filter(assignment__user=staff)
        availability = Availability.objects.filter(assignment__user=staff)
        context = {
            "staff": staff,
            "form": form,
            "assignments": StaffAssignment.objects.filter(user=staff)
            .select_related("course")
            .order_by("course__course_number"),
            "office_hours": limit_to_dates(office_hours, filters).select_related(
                "assignment__course"
            ),
            "availability": limit_to_dates(availability, filters).select_related(
                "assignment__course"
            ),
        }
        return render(request, self.template_name, context)
