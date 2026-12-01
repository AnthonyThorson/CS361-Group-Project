# Course management acceptance tests

The scenarios below correspond to the Create Course and Delete Course stories. The [executable acceptance tests](../../OfficeHoursScheduling/OfficeHourSchedulingApp/tests/test_course_acceptance.py) use Django's test client and check responses and persisted records.

## Create Course

For these scenarios, an administrator is signed in unless stated otherwise. A valid submission has an unused course number, a name, one eligible instructor, two distinct eligible TAs, and one complete range for each person.

| Given / When | Then | Automated test |
| --- | --- | --- |
| The administrator submits a valid form. | The course, its staff links, and their respective ranges are stored. The course can be referenced by an enrollment and a confirmation is shown. | `test_success_stores_correct_staff_and_availability_and_confirmation` |
| The number already exists, including when submitted with surrounding spaces. | The existing course and related records are preserved and the form explains the duplicate. | `test_duplicate_course_preserves_existing_records`, `test_trimmed_duplicate_course_is_rejected` |
| A required number or name is empty or only whitespace. | The form marks the missing field, retains other entries, and creates nothing. | `test_required_text_fields_reject_blank_and_whitespace_and_retain_other_values` |
| The course number is longer than 20 characters or the name is longer than 120. | The form shows the applicable field limit. Values at the limits are accepted. | `test_overlength_fields_report_limits`, `test_exact_length_limits_and_trimmed_input_succeed` |
| Any of the three staff selections is missing. | The form identifies the missing position and explains the required staff count. | `test_each_staff_position_is_required` |
| The same account is selected twice, even through two different roles. | The form explains that all three people must differ. No course is saved. | `test_duplicate_ta_and_dual_role_person_are_rejected` |
| The selected account is missing, inactive, or ineligible for that role. | The affected staff field shows an error. No course is saved. | `test_missing_inactive_and_wrong_role_staff_are_rejected` |
| Any staff member has no remaining range. | The form identifies which staff member needs availability. | `test_availability_required_for_each_person`, `test_deleted_ranges_are_not_saved_but_cannot_remove_all_availability` |
| A range is incomplete, contains an invalid date, time, or location, or ends at or before its start. | The form marks the relevant range field and retains the course details. | `test_missing_and_invalid_availability_fields_are_identified` |
| The administrator submits multiple ranges. | Each range is stored under the correct person's assignment for that course. | `test_multiple_ranges_stay_with_correct_course_and_person` |
| The administrator cancels the form. | The Courses list opens and the entered data is discarded. | `test_cancel_creation_writes_nothing` |
| A database failure interrupts creation after a write. | All partial records roll back and the administrator sees the bound form and a retry message. | `test_creation_database_failure_rolls_back_partial_writes_and_preserves_form` |

## Delete Course

| Given / When | Then | Automated test |
| --- | --- | --- |
| The administrator opens the deletion page or submits without confirmation. | The page identifies the course, warns about permanent deletion, and leaves all records in place. | `test_delete_get_shows_confirmation_without_deleting`, `test_post_without_explicit_confirmation_preserves_everything` |
| The administrator confirms deletion. | The course disappears from lists and search. The selected course's staff assignments, enrollments, availability, office hours, and reservations are removed. Accounts and records for other courses are preserved. The list shows confirmation. | `test_delete_removes_dependencies_preserves_accounts_and_other_course_and_search` |
| The administrator cancels. | Course Details opens and all records remain. | `test_cancel_deletion_returns_to_course_with_all_records_intact` |
| The course has already been removed or is removed during confirmation. | The list opens with a message that the course is missing. Other records are preserved. | `test_missing_course_on_get_and_post_redirects_with_message`, `test_delete_race_reports_missing_course` |
| A database failure interrupts deletion after dependent rows are removed. | The transaction restores the original rows, displays a failure message, and permits a retry. | `test_delete_failure_after_cascade_rolls_back_and_allows_retry` |

## Access to both workflows

| Given / When | Then | Automated test |
| --- | --- | --- |
| A signed-out user requests either page or submits directly. | The user goes to login and no records change. | `test_anonymous_get_and_post_redirect_to_login_without_changes` |
| An authenticated non-admin sends a GET or POST. | The app denies access and no records change. | `test_non_admin_roles_and_staff_flag_alone_cannot_get_or_post` |
| A signed-in administrator submits without a CSRF token. | Django rejects the request. A valid token allows a confirmed deletion to proceed. | `test_csrf_required_for_create_and_delete`, `test_admin_can_sign_in_and_confirm_deletion_with_csrf` |

Run from `OfficeHoursScheduling/`:

```sh
python manage.py test OfficeHourSchedulingApp.tests.test_course_acceptance
python manage.py test OfficeHourSchedulingApp.tests.test_course_units
```
