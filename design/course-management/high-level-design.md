# Course management high-level design

The Create Course story lets an administrator create a course with one instructor, two distinct TAs, and dated availability for each person. The Delete Course story lets an administrator permanently remove a course and its dependent records after reviewing a confirmation page.

The original [project design](../TA%20Office%20Hours%20Design.pdf) shows course creation and staff assignment on separate pages. These stories collect the initial assignments during creation. The original Delete Account prototype covers a different action. Course deletion has its own confirmation page.

## Pages and navigation

| Page | What the administrator does | Result |
| --- | --- | --- |
| Courses | Finds a course by number or name, opens its details, or starts a new course. | Opens the selected page. |
| Create Course | Enters the course number and name, selects staff, and adds availability by person. | A successful submission opens the course details with a confirmation message. Validation errors return to the same form with the entered values. Cancel returns to Courses. |
| Course Details | Reviews the saved staff and availability or selects Delete Course. | Delete Course opens the confirmation page. |
| Confirm Deletion | Reviews the number, name, and impact, then confirms or cancels. | Confirm returns to Courses with a success message. Cancel returns to Course Details. If the course is already gone, the app returns to Courses and says so. |

```mermaid
flowchart TD
    L["Courses"]
    C["Create Course"]
    D["Course Details"]
    X["Confirm Deletion"]
    L -->|Create course| C
    C -->|Save| D
    C -->|Cancel| L
    L -->|View course| D
    D -->|Delete course| X
    X -->|Confirm or course missing| L
    X -->|Cancel| D
```

Guests are directed to the existing login. An active user with the Admin role can open the feature from the admin dashboard. An active superuser also has course access when signed in.

## Responsibilities and data

| Part | Responsibility |
| --- | --- |
| Django views and templates | Check access, collect inputs, show validation and confirmation messages, and direct the user to the next page. |
| Forms | Validate the course identifier, check staff selections, and validate ranges for each person. |
| Course services | Save the course, assignments, and availability together. Delete the selected course and its dependent records together. A failed write rolls back the operation. |
| Database models | Link existing accounts to the course through staff assignments and enrollments. Link staff availability and office hours to the staff assignment. Link reservations to the office hour. |

Availability is a dated range that records when and where a staff member is available. It is distinct from an office hour. A new course can be referenced by a student enrollment. Deleting a course removes its assignments, enrollments, availability, office hours, and reservations. Accounts and other courses' records are preserved.

See the [low-level design](low-level-design.md) for the data model and request processing. See the [acceptance criteria](acceptance-criteria.md) for the executable scenario mapping.
