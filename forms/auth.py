import re

from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Optional, ValidationError

from models.user import User

USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9_]{3,100}$")

LANGUAGE_CHOICES = [
    ("English", "English"),
    ("Urdu", "Urdu"),
    ("Roman Urdu", "Roman Urdu"),
]


class SignupForm(FlaskForm):
    username = StringField(
        "Username",
        validators=[
            DataRequired(message="Username is required."),
            Length(min=3, max=100, message="Username must be 3–100 characters."),
        ],
        render_kw={"placeholder": "Choose a username", "autocomplete": "username"},
    )
    email = StringField(
        "Email",
        validators=[
            DataRequired(message="Email is required."),
            Email(message="Enter a valid email address."),
            Length(max=150),
        ],
        render_kw={"placeholder": "you@example.com", "autocomplete": "email"},
    )
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(message="Password is required."),
            Length(min=8, max=128, message="Password must be at least 8 characters."),
        ],
        render_kw={"placeholder": "Min. 8 characters", "autocomplete": "new-password"},
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(message="Please confirm your password."),
            EqualTo("password", message="Passwords must match."),
        ],
        render_kw={"placeholder": "Repeat password", "autocomplete": "new-password"},
    )
    preferred_language = SelectField(
        "Preferred Language",
        choices=LANGUAGE_CHOICES,
        default="English",
    )
    submit = SubmitField("Create Account")

    def validate_username(self, field):
        if not USERNAME_PATTERN.match(field.data.strip()):
            raise ValidationError(
                "Username may only contain letters, numbers, and underscores."
            )

    def validate_email(self, field):
        email = field.data.strip().lower()
        if User.query.filter_by(email=email).first():
            raise ValidationError("This email is already registered.")


class LoginForm(FlaskForm):
    email = StringField(
        "Email",
        validators=[
            DataRequired(message="Email is required."),
            Email(message="Enter a valid email address."),
        ],
        render_kw={"placeholder": "you@example.com", "autocomplete": "email"},
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(message="Password is required.")],
        render_kw={"placeholder": "Your password", "autocomplete": "current-password"},
    )
    remember = BooleanField("Remember me")
    submit = SubmitField("Sign In")


class ProfileForm(FlaskForm):
    username = StringField(
        "Username",
        validators=[
            DataRequired(message="Username is required."),
            Length(min=3, max=100),
        ],
    )
    email = StringField(
        "Email",
        validators=[
            DataRequired(message="Email is required."),
            Email(message="Enter a valid email address."),
            Length(max=150),
        ],
    )
    preferred_language = SelectField(
        "Preferred Language",
        choices=LANGUAGE_CHOICES,
    )
    current_password = PasswordField(
        "Current Password",
        render_kw={"placeholder": "Required only when changing password"},
    )
    new_password = PasswordField(
        "New Password",
        validators=[
            Optional(),
            Length(min=8, max=128, message="Password must be at least 8 characters."),
        ],
        render_kw={"placeholder": "Leave blank to keep current password"},
    )
    confirm_new_password = PasswordField(
        "Confirm New Password",
        validators=[
            Optional(),
            EqualTo("new_password", message="New passwords must match."),
        ],
    )
    submit = SubmitField("Save Changes")

    def __init__(self, *args, **kwargs):
        self._user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)

    def validate_username(self, field):
        if not USERNAME_PATTERN.match(field.data.strip()):
            raise ValidationError(
                "Username may only contain letters, numbers, and underscores."
            )
        if self._user:
            existing = User.query.filter(
                User.username == field.data.strip(),
                User.id != self._user.id,
            ).first()
            if existing:
                raise ValidationError("This username is already taken.")

    def validate_email(self, field):
        email = field.data.strip().lower()
        if self._user:
            existing = User.query.filter(
                User.email == email,
                User.id != self._user.id,
            ).first()
            if existing:
                raise ValidationError("This email is already in use.")

    def validate_confirm_new_password(self, field):
        if self.new_password.data and not field.data:
            raise ValidationError("Please confirm your new password.")

    def validate_current_password(self, field):
        if self.new_password.data and not field.data:
            raise ValidationError("Current password is required to set a new password.")
