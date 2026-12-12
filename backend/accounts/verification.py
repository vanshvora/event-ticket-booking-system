import json
import secrets
import uuid
from datetime import timedelta
from email.utils import parseaddr
from urllib.error import URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.utils.crypto import salted_hmac
from rest_framework.exceptions import APIException, Throttled, ValidationError

from .models import EmailVerification


CODE_LIFETIME = timedelta(minutes=10)
RESEND_DELAY = timedelta(minutes=1)
MAX_ATTEMPTS = 5
MAX_SENDS = 4


class EmailUnavailable(APIException):
    status_code = 503
    default_detail = "Email codes are temporarily unavailable. Please try again."


def _digest(challenge_id, code):
    return salted_hmac("afterhours.email-verification", f"{challenge_id}:{code}", algorithm="sha256").hexdigest()


def _deliver(email, code, purpose):
    action = "password reset" if purpose == EmailVerification.Purpose.RESET else "email verification"
    subject = f"Your Afterhours {action} code"
    text = f"Your Afterhours {action} code is {code}. It expires in 10 minutes."
    if not settings.BREVO_API_KEY:
        if not settings.ALLOW_CONSOLE_AUTH_EMAIL:
            raise EmailUnavailable()
        send_mail(subject, text, settings.AFTERHOURS_EMAIL_FROM, [email])
        return

    name, sender = parseaddr(settings.AFTERHOURS_EMAIL_FROM)
    request = Request(
        "https://api.brevo.com/v3/smtp/email",
        data=json.dumps({
            "sender": {"name": name or "Afterhours", "email": sender},
            "to": [{"email": email}], "subject": subject, "textContent": text,
        }).encode(),
        headers={
            "api-key": settings.BREVO_API_KEY,
            "Content-Type": "application/json",
            "User-Agent": "Afterhours/1.0",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=8) as response:
            if not 200 <= response.status < 300:
                raise EmailUnavailable()
    except (URLError, OSError) as error:
        raise EmailUnavailable() from error


def issue_for(user):
    now = timezone.now()
    purpose = EmailVerification.Purpose.SIGNUP
    challenge = EmailVerification(user=user, purpose=purpose, expires_at=now + CODE_LIFETIME, last_sent_at=now)
    code = f"{secrets.randbelow(1_000_000):06d}"
    challenge.code_digest = _digest(challenge.pk, code)
    challenge.save(force_insert=True)
    _deliver(user.email, code, purpose)
    return challenge


@transaction.atomic
def resend(challenge_id):
    pending = EmailVerification.objects.filter(
        pk=challenge_id, purpose=EmailVerification.Purpose.SIGNUP, consumed_at__isnull=True
    )
    challenge = pending.select_related("user").first()
    if not challenge:
        raise ValidationError({"challenge": "This verification is no longer available."})
    _rotate(challenge)


def _rotate(challenge):
    now = timezone.now()
    elapsed = now - challenge.last_sent_at
    if elapsed < RESEND_DELAY:
        raise Throttled(wait=max(1, int((RESEND_DELAY - elapsed).total_seconds())))
    if challenge.sends >= MAX_SENDS and elapsed < timedelta(days=1):
        raise Throttled(wait=max(1, int((timedelta(days=1) - elapsed).total_seconds())))

    code = f"{secrets.randbelow(1_000_000):06d}"
    changed = EmailVerification.objects.filter(
        pk=challenge.pk, last_sent_at=challenge.last_sent_at, consumed_at=challenge.consumed_at
    ).update(
        code_digest=_digest(challenge.pk, code),
        expires_at=now + CODE_LIFETIME,
        last_sent_at=now,
        failed_attempts=0,
        sends=1 if elapsed >= timedelta(days=1) else F("sends") + 1,
        consumed_at=None,
        reset_token_digest="",
    )
    if not changed:
        raise Throttled(wait=60)
    _deliver(challenge.user.email, code, challenge.purpose)


@transaction.atomic
def start_password_reset(email):
    if not settings.BREVO_API_KEY and not settings.ALLOW_CONSOLE_AUTH_EMAIL:
        raise EmailUnavailable()
    users = get_user_model().objects
    email = users.normalize_email(email)
    key = salted_hmac("afterhours.password-reset.id", email, algorithm="sha256").digest()
    challenge_id = uuid.UUID(bytes=key[:16], version=4)
    user = users.filter(email=email, is_active=True).first()
    if not user:
        return challenge_id
    now = timezone.now()
    code = f"{secrets.randbelow(1_000_000):06d}"
    purpose = EmailVerification.Purpose.RESET
    challenge, created = EmailVerification.objects.select_for_update().get_or_create(
        user=user, purpose=purpose,
        defaults={
            "id": challenge_id, "code_digest": _digest(challenge_id, code),
            "last_sent_at": now, "expires_at": now + CODE_LIFETIME,
        },
    )
    if created:
        _deliver(user.email, code, purpose)
    else:
        try:
            _rotate(challenge)
        except Throttled:
            pass
    return challenge.pk


def confirm(challenge_id, code):
    return _consume_code(challenge_id, code, EmailVerification.Purpose.SIGNUP)


def verify_reset_code(challenge_id, code):
    token = secrets.token_urlsafe(32)
    _consume_code(challenge_id, code, EmailVerification.Purpose.RESET, token=token)
    return token


def _consume_code(challenge_id, code, purpose, *, token=None):
    now = timezone.now()
    usable = EmailVerification.objects.filter(
        pk=challenge_id, purpose=purpose, consumed_at__isnull=True, expires_at__gt=now,
        failed_attempts__lt=MAX_ATTEMPTS
    )
    changes = {"consumed_at": now}
    if token is not None:
        changes.update(reset_token_digest=_digest(challenge_id, token), expires_at=now + CODE_LIFETIME)
    with transaction.atomic():
        used = usable.filter(code_digest=_digest(challenge_id, code)).update(**changes)
        if used:
            account = EmailVerification.objects.select_related("user").get(pk=challenge_id).user
            if purpose == EmailVerification.Purpose.SIGNUP:
                account.is_active = True
                account.save(update_fields=["is_active"])
            return account
        usable.update(failed_attempts=F("failed_attempts") + 1)
    raise ValidationError({"code": "This code is incorrect, expired, or locked. Request a new code and try again."})


@transaction.atomic
def reset_password(challenge_id, token, password):
    used = EmailVerification.objects.filter(
        pk=challenge_id, purpose=EmailVerification.Purpose.RESET, consumed_at__isnull=False,
        expires_at__gt=timezone.now(), reset_token_digest=_digest(challenge_id, token),
    ).update(reset_token_digest="")
    if not used:
        raise ValidationError({"reset_token": "This reset has expired or already been used. Request a new code."})
    account = EmailVerification.objects.select_related("user").get(pk=challenge_id).user
    if not account.is_active:
        raise ValidationError({"reset_token": "This reset is no longer available."})
    try:
        password_validation.validate_password(password, user=account)
    except DjangoValidationError as error:
        raise ValidationError({"password": error.messages}) from error
    account.set_password(password)
    account.save(update_fields=["password"])
