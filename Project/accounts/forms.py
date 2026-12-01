from django import forms


class EmailLoginForm(forms.Form):
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)

    def clean_email(self):
        """Normalize and validate email input in the implementation step."""
        raise NotImplementedError

    def clean_password(self):
        """Validate password input in the implementation step."""
        raise NotImplementedError

    def clean(self):
        """Coordinate form-wide validation in the implementation step."""
        raise NotImplementedError
