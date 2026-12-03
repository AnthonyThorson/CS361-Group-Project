# Course management low-level design

This design describes Create Course and Delete Course in the active Django project. The code lives in [ProjectApp](../../Project/ProjectApp).

## Routes and classes

| Route and name | Django view | Template and inputs |
| --- | --- | --- |
| GET `/courses/` · `courses:list` | `CourseListView` | `courses/list.html`. Optional `q` searches the number and name. |
| GET/POST `/courses/create/` · `courses:create` | `CourseCreateView` | `courses/create.html`. Course number, name, instructor, two TAs, and three availability formsets. |
| GET `/courses/<pk>/` · `courses:detail` | `CourseDetailView` | `courses/detail.html`. Loads the course, staff accounts, and availability. |
| GET/POST `/courses/<pk>/delete/` · `courses:delete` | `CourseDeleteView` | `courses/delete.html`. Displays course number, name, and deletion warning. POST requires a CSRF token and `confirm=yes` to delete. |

`AdministratorRequiredMixin` uses `LoginRequiredMixin` and `is_administrator(user)`. Anonymous requests redirect to the existing login with a return URL. After login, the accounts app routes by role. Administrators can open **Manage courses** on their dashboard. Active administrators and signed-in superusers have access. Other authenticated users receive HTTP 403.

## Database classes

Each model has a Django-managed primary key. The columns below show the fields relevant to these two stories.

| Model | Fields | Constraints or purpose |
| --- | --- | --- |
| `Course` | `course_number` (text, 20), `course_name` (text, 120) | Number is unique. Both values are trimmed and required. |
| `StaffAssignment` | `course_id`, `user_id`, `role` (Instructor or TA) | One row per course and user. A database constraint allows at most one instructor. The creation service requires exactly one instructor and two TAs. |
| `Availability` | `assignment_id`, `location` (text, 120), `date`, `start_time`, `end_time` | Every row belongs to a single staff assignment. End must be later than start. |
| `Enrollment` | `course_id`, `student_id` | One row per course and student. |
| `OfficeHour` | `assignment_id`, `location`, `date`, `start_time`, `end_time`, `status` | Existing scheduled or canceled office hour. Course deletion removes both statuses. |
| `Reservation` | `office_hour_id`, `student_id`, `status` | One row per office hour and student. Course deletion removes both active and canceled reservations. |
| `accounts.User` | Account ID, email, active flag, `role` | Django's configured account model. Assignments, enrollments, and reservations reference existing account IDs. The Instructor assignment maps to `lecturer`, and the TA assignment maps to `ta`. |

```mermaid
flowchart TD
    C["Course"]
    S["StaffAssignment"]
    E["Enrollment"]
    A["Availability"]
    O["OfficeHour"]
    R["Reservation"]
    C -->|Cascade| S
    C -->|Cascade| E
    S -->|Cascade| A
    S -->|Cascade| O
    O -->|Cascade| R
```

This diagram follows cascade direction from the record being removed to its dependents. Account foreign keys point from the dependent records to accounts, so deleting a course does not delete any account.

## Create Course

1. GET renders a blank `CourseForm` and one availability formset for each of `instructor`, `ta1`, and `ta2`. The dropdowns show active accounts with the matching role.
2. `CourseForm` validates the required number and name, lengths, number uniqueness, staff eligibility, and distinct IDs. Each `AvailabilityForm` parses its calendar date and times and validates the location and the time order. Each formset requires at least one remaining complete range and allows up to 50 rows. Rows marked for deletion are skipped. Adding a row and canceling leave the stored records untouched.
3. When all four forms or formsets validate, the view calls `services.create_course(course_number=…, course_name=…, staff=…)`. Each staff tuple contains the account, role, and the list of cleaned availability ranges.
4. Inside one transaction, the service checks the number of assignments and distinct IDs, reloads the selected accounts, and rechecks activity and role. It saves the course, each assignment, and the availability rows for that assignment.
5. On success, the view posts a confirmation and redirects to Course Details. For invalid input, stale staff, a duplicate course number, or a database error, it renders the bound form again with field or form errors. The database uniqueness constraint also protects the number when two submissions compete. A failure within the service rolls back all writes.

## Delete Course

1. GET finds the course by primary key and displays the confirmation page. No records are removed on GET.
2. Cancel returns to Course Details. An unconfirmed POST redisplays the page with a prompt to confirm. A confirmed POST calls `services.delete_course(pk)`.
3. The service runs in one transaction. It fetches the target using `select_for_update()` and deletes it by primary key. Django follows the foreign key cascades above. The service raises `Course.DoesNotExist` if another request already removed the course.
4. A missing course sends the user to Courses with an explanatory message. A database error rolls back deletion and leaves the confirmation page available for another attempt. On success, the view shows a message and returns to Courses.

The course workflow uses Django's transaction boundaries and database constraints. On the project's SQLite backend, `select_for_update()` does not provide row-level locking. Users may receive a retry message if a concurrent write encounters a database lock.

## Verification

The [acceptance suite](../../Project/ProjectApp/tests/acceptance/test_course_acceptance.py) exercises both workflows through Django's test client. The [unit suite](../../Project/ProjectApp/tests/unit/test_course_units.py) calls form, model, authorization, and service code directly. The validation-only tests run without a database. The service tests use Django's test database to check persistence and rollback.
