import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import django

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
os.environ["SECRET_KEY"] = "test-only-isolated-browser-suite-5FSo2kwREyW0"
os.environ["DEBUG"] = "False"

from django.conf import settings

with TemporaryDirectory(prefix="afterhours-e2e-") as directory:
    settings.DATABASES["default"]["NAME"] = Path(directory) / "e2e.sqlite3"
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
    settings.BREVO_API_KEY = ""
    settings.EMAIL_VERIFICATION_REQUIRED = True
    settings.MAILERS = {
        "default": {
            "BACKEND": "django.core.mail.backends.filebased.EmailBackend",
            "OPTIONS": {"file_path": str(Path(".npm-cache/e2e-mail").resolve())},
        },
    }
    django.setup()
    from django.contrib.auth import get_user_model
    from django.core.management import call_command

    call_command("migrate", verbosity=0)
    get_user_model().objects.create_superuser(
        email="staff@afterhours.test", password="StaffE2e!5724"
    )
    get_user_model().objects.create_superuser(
        email="reset-staff@afterhours.test", password="StaffE2e!5724"
    )
    call_command("runserver", "127.0.0.1:8765", use_reloader=False, verbosity=0)
