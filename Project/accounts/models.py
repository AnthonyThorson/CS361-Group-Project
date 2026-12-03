from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Project account with the role used for login routing."""

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        LECTURER = "lecturer", "Lecturer"
        TA = "ta", "TA"
        STUDENT = "student", "Student"

    email = models.EmailField(unique=True)
    role = models.CharField(max_length=16, choices=Role.choices, blank=True)

    def has_valid_role(self):
        """Return whether this account has a supported login role."""
        return bool(self.role) and self.role in self.Role.values
