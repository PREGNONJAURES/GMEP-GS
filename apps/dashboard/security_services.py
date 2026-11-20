import base64
import hashlib
import hmac
import re
import secrets
import struct
import time
from urllib.parse import quote

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings
from django.db import transaction

from .models import TwoFactorCredential

TOTP_PERIOD = 30
TOTP_DIGITS = 6
TOTP_WINDOW = 1


def _encryption_key():
    return hashlib.sha256(
        b"GMEP-GS/TOTP/encryption/v1\0" + settings.SECRET_KEY.encode("utf-8")
    ).digest()


def encrypt_totp_secret(secret):
    nonce = secrets.token_bytes(12)
    encrypted = AESGCM(_encryption_key()).encrypt(nonce, secret.encode("ascii"), None)
    return base64.urlsafe_b64encode(nonce + encrypted).decode("ascii")


def decrypt_totp_secret(encrypted_secret):
    value = base64.urlsafe_b64decode(encrypted_secret.encode("ascii"))
    return AESGCM(_encryption_key()).decrypt(value[:12], value[12:], None).decode("ascii")


def generate_totp_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def provisioning_uri(user, secret):
    label = quote(f"GMEP GS:{user.email}")
    issuer = quote("GMEP GS")
    return (
        f"otpauth://totp/{label}?secret={secret}&issuer={issuer}"
        f"&algorithm=SHA1&digits={TOTP_DIGITS}&period={TOTP_PERIOD}"
    )


def _totp(secret, counter):
    key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return f"{value % (10 ** TOTP_DIGITS):0{TOTP_DIGITS}d}"


def matching_counter(secret, code, timestamp=None, after_counter=-1):
    if not isinstance(code, str) or len(code) != TOTP_DIGITS or not code.isdigit():
        return None
    current = int((timestamp if timestamp is not None else time.time()) // TOTP_PERIOD)
    for counter in range(current - TOTP_WINDOW, current + TOTP_WINDOW + 1):
        if counter > after_counter and hmac.compare_digest(_totp(secret, counter), code):
            return counter
    return None


def verify_and_consume_totp(credential, code):
    with transaction.atomic():
        locked = TwoFactorCredential.objects.select_for_update().get(pk=credential.pk)
        if not locked.is_enabled:
            return False
        counter = matching_counter(
            decrypt_totp_secret(locked.encrypted_secret),
            code,
            after_counter=locked.last_verified_counter,
        )
        if counter is None:
            return False
        locked.last_verified_counter = counter
        locked.save(update_fields=["last_verified_counter"])
        return True


def create_recovery_codes():
    codes = [
        "-".join((secrets.token_hex(4), secrets.token_hex(4), secrets.token_hex(4))).upper()
        for _ in range(10)
    ]
    return codes, [recovery_code_digest(code) for code in codes]


def recovery_code_digest(code):
    normalized = code.replace("-", "").upper()
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"), normalized.encode("ascii"), hashlib.sha256
    ).hexdigest()


def verify_and_consume_recovery_code(credential, code):
    if not isinstance(code, str) or not re.fullmatch(r"[A-Fa-f0-9]{8}(-[A-Fa-f0-9]{8}){2}", code):
        return False
    digest = recovery_code_digest(code)
    with transaction.atomic():
        locked = type(credential).objects.select_for_update().get(pk=credential.pk)
        if not locked.is_enabled:
            return False
        hashes = list(locked.recovery_code_hashes)
        for index, code_hash in enumerate(hashes):
            if hmac.compare_digest(digest, code_hash):
                hashes.pop(index)
                locked.recovery_code_hashes = hashes
                locked.save(update_fields=["recovery_code_hashes"])
                return True
    return False


def verify_and_consume_two_factor_code(credential, code):
    if verify_and_consume_totp(credential, code):
        return True
    return verify_and_consume_recovery_code(credential, code)
