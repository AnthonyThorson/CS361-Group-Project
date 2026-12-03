# Office Hours Scheduling

## Run locally

Use Python 3.12 or newer. From the repository root:

```sh
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
cd Project
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open `http://127.0.0.1:8000/login/` and sign in with an administrator account.
Choose **Manage courses** on the admin dashboard to open the course list.

## Accounts and roles

Course management uses the role on the existing `accounts.User` record. An
active account with the `admin` role can manage courses. An active superuser
can also access course pages when signed in. The course form offers active
accounts with the `lecturer` role for Instructor and the `ta` role for TA.
Create the staff accounts before creating a course.

For a local administrator, use the same email address for **Username** and
**Email address** in `createsuperuser`. Give that account the `admin` role for
the project's login flow, replacing the example email:

```sh
python manage.py shell -c "from accounts.models import User; User.objects.filter(username='admin@example.test').update(role=User.Role.ADMIN)"
```

For local staff fixtures, create one account with `lecturer` and two with `ta`.
For example, from `python manage.py shell`:

```python
from accounts.models import User

for address, role in (
    ("lecturer@example.test", User.Role.LECTURER),
    ("ta1@example.test", User.Role.TA),
    ("ta2@example.test", User.Role.TA),
):
    User.objects.get_or_create(username=address, defaults={"email": address, "role": role})
```

## Course workflows

- `/courses/`: list and search by course number or name.
- `/courses/create/`: required course number (20 characters maximum), course
  name (120), one instructor, two distinct TAs, and at least one availability
  range per person. Each range has a required location (120), date, start, and
  end. End must be later than start on the same date. Add multiple ranges with
  the button; check Delete to omit a range. At most 50 ranges per person are
  accepted. Course numbers are trimmed and unique with the database's default
  case-sensitive comparison; names are trimmed and cannot be whitespace only.
- `/courses/<id>/`: staff and availability, with a Delete course action.
- `/courses/<id>/delete/`: confirmation with the number/name and a permanent
  deletion warning. GET never deletes; POST requires `confirm=yes` and CSRF.
  Cancel returns to the detail page. Creation Cancel returns to the course list.

Creation and deletion are transactional. Validation and database failures keep
the submitted form available and roll back partial changes. Creation rechecks
staff accounts/roles before saving. Course deletion cascades through
`StaffAssignment -> Availability` and `StaffAssignment -> OfficeHour ->
Reservation`, and removes the course's `Enrollment` records. All account rows
and other courses' records remain. `Enrollment` makes new courses available
for the team's future student-assignment workflow. Office-hour/reservation
models support course deletion. The earlier office-hour listing and
cancellation code remains in the legacy `OfficeHoursScheduling/` folder.

The [high-level design](design/course-management/high-level-design.md) covers the
course pages and responsibilities. The [low-level design](design/course-management/low-level-design.md)
describes the routes, models, validation, and transactions. The
[acceptance criteria](design/course-management/acceptance-criteria.md)
map the stories to their executable tests.

## Verify

From `Project/`:

```sh
python manage.py check
python manage.py makemigrations ProjectApp --check --dry-run
python manage.py test ProjectApp.tests.acceptance ProjectApp.tests.unit
python manage.py test accounts.tests
```

The tests cover successful creation, duplicate/blank/overlength information,
staff counts/roles/distinctness, availability validation and multiple ranges,
permissions, CSRF, cancellations, missing courses, account/other-course
preservation, and rollback when a write or cascade fails.
