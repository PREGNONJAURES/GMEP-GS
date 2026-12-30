import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend


class ResendEmailBackend(BaseEmailBackend):
    api_url = "https://api.resend.com/emails"

    def send_messages(self, email_messages):
        sent_count = 0
        api_key = settings.EMAIL_API_KEY
        if not api_key:
            raise OSError("DJANGO_EMAIL_API_KEY n’est pas configurée.")

        for message in email_messages:
            if not message.recipients():
                continue
            if message.attachments:
                raise NotImplementedError(
                    "Le backend Resend ne prend pas en charge les pièces jointes."
                )

            payload = {
                "from": message.from_email or settings.DEFAULT_FROM_EMAIL,
                "to": message.to,
                "subject": message.subject,
                "text": message.body,
            }
            if message.cc:
                payload["cc"] = message.cc
            if message.bcc:
                payload["bcc"] = message.bcc
            if message.reply_to:
                payload["reply_to"] = message.reply_to
            for content, mimetype in getattr(message, "alternatives", ()):
                if mimetype == "text/html":
                    payload["html"] = content

            request = Request(
                self.api_url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            try:
                with urlopen(request, timeout=10) as response:
                    if not 200 <= response.status < 300:
                        raise OSError(
                            f"Resend a refusé l’e-mail (HTTP {response.status})."
                        )
            except HTTPError as error:
                try:
                    error_body = json.loads(error.read(2048).decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError, OSError):
                    error_body = {}
                provider_message = (
                    error_body.get("message")
                    if isinstance(error_body, dict)
                    else None
                )
                detail = (
                    f": {provider_message[:240]}"
                    if isinstance(provider_message, str) and provider_message
                    else ""
                )
                raise OSError(
                    f"Resend a refusé l’e-mail (HTTP {error.code}){detail}."
                ) from error
            sent_count += 1

        return sent_count
