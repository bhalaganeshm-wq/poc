"""Send SMS through one of two providers:

- textbee.dev: uses the shop's own Android phone and SIM as the gateway (free plan available).
- Twilio: a paid SMS API with a free trial credit (trial accounts send only to verified numbers).
"""
import base64
import json
import logging
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

log = logging.getLogger("textiles.sms")

TEXTBEE_SEND_URL = "https://api.textbee.dev/api/v1/gateway/send-sms"
TWILIO_SEND_URL = "https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"

_TEXTBEE_ERRORS = {
    400: "The phone gateway refused the message. Check the textbee app is running and the phone is enabled in your textbee dashboard.",
    401: "The textbee API key is wrong or was revoked. Update it in Settings → SMS gateway.",
    403: "Your textbee account can't send messages. Verify your email in the textbee dashboard.",
    429: "Daily or monthly SMS limit reached on your textbee plan (free plan: 50 a day, 300 a month).",
}

# Twilio error codes that shop owners actually hit, explained in plain words.
_TWILIO_ERRORS = {
    20003: "Twilio rejected the Account SID or Auth Token. Copy both again from the Twilio Console.",
    21211: "Twilio says this mobile number is not valid.",
    21212: "The 'From' number is not valid. Use the phone number Twilio gave you, in +1… format.",
    21606: "The 'From' number can't send SMS. Pick an SMS-capable number in the Twilio Console.",
    21408: "Twilio isn't allowed to send to India yet. In the Twilio Console open Messaging → Settings → "
           "Geo permissions, tick India, and save.",
    21608: "Twilio trial accounts can only send to verified numbers. Add this number under "
           "Phone Numbers → Verified Caller IDs in the Twilio Console, or upgrade the account.",
    21610: "This customer has replied STOP to your Twilio number, so Twilio won't message them.",
    20429: "Too many messages at once. Wait a minute and try again.",
}


class SmsError(Exception):
    """Raised with a message that is safe to show the user."""


@dataclass(frozen=True)
class SmsConfig:
    provider: str  # "textbee" | "twilio"
    textbee_key: str = ""
    textbee_device: str = ""
    twilio_sid: str = ""
    twilio_token: str = ""
    twilio_from: str = ""

    @property
    def ready(self) -> bool:
        if self.provider == "twilio":
            return bool(self.twilio_sid and self.twilio_token and self.twilio_from)
        return bool(self.textbee_key)


def normalize_indian_mobile(raw: str) -> str:
    """Return +91XXXXXXXXXX, or "" if it is not a valid Indian mobile number."""
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10:
        digits = "91" + digits
    return f"+{digits}" if re.fullmatch(r"91[6-9][0-9]{9}", digits) else ""


def _post(req: urllib.request.Request, provider: str) -> dict:
    try:
        with urllib.request.urlopen(req, timeout=15) as res:  # noqa: S310 - fixed https URLs
            return json.loads(res.read(100_000).decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        log.warning("%s send failed: HTTP %s", provider, e.code)
        detail = {}
        try:
            detail = json.loads(e.read(20_000).decode("utf-8") or "{}")
        except (ValueError, OSError, AttributeError):
            pass
        raise _HttpFailure(e.code, detail if isinstance(detail, dict) else {})
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        log.warning("%s send failed: %s", provider, type(e).__name__)
        raise SmsError("Could not reach the SMS service. Check the internet connection and try again.")


class _HttpFailure(Exception):
    def __init__(self, status: int, body: dict) -> None:
        self.status = status
        self.body = body


def _send_textbee(cfg: SmsConfig, to: str, message: str) -> dict:
    body: dict = {"recipients": [to], "message": message}
    if cfg.textbee_device:
        body["deviceId"] = cfg.textbee_device
    req = urllib.request.Request(
        TEXTBEE_SEND_URL,
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={"x-api-key": cfg.textbee_key, "Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        payload = _post(req, "textbee")
    except _HttpFailure as f:
        raise SmsError(_TEXTBEE_ERRORS.get(f.status, f"SMS gateway error ({f.status})"))
    data = payload.get("data", payload) if isinstance(payload, dict) else {}
    if isinstance(data, dict) and data.get("success") is False:
        raise SmsError(str(data.get("message") or "The SMS gateway did not accept the message"))
    return {"to": to, "provider": "textbee", "id": data.get("smsBatchId") if isinstance(data, dict) else None}


def _send_twilio(cfg: SmsConfig, to: str, message: str) -> dict:
    form = {"To": to, "Body": message}
    # A Messaging Service SID (MG…) goes in its own field; a phone number goes in From.
    form["MessagingServiceSid" if cfg.twilio_from.startswith("MG") else "From"] = cfg.twilio_from
    token = base64.b64encode(f"{cfg.twilio_sid}:{cfg.twilio_token}".encode()).decode()
    req = urllib.request.Request(
        TWILIO_SEND_URL.format(sid=urllib.parse.quote(cfg.twilio_sid, safe="")),
        data=urllib.parse.urlencode(form).encode("utf-8"),
        method="POST",
        headers={"Authorization": f"Basic {token}", "Content-Type": "application/x-www-form-urlencoded",
                 "Accept": "application/json"},
    )
    try:
        payload = _post(req, "twilio")
    except _HttpFailure as f:
        code = f.body.get("code")
        if code in _TWILIO_ERRORS:
            raise SmsError(_TWILIO_ERRORS[code])
        if f.status == 401:
            raise SmsError(_TWILIO_ERRORS[20003])
        msg = f.body.get("message")
        raise SmsError(f"Twilio error {code or f.status}: {msg}" if msg else f"Twilio error ({f.status})")
    # Twilio accepted it ("queued"); delivery happens after.
    return {"to": to, "provider": "twilio", "id": payload.get("sid"), "status": payload.get("status")}


def send_sms(cfg: SmsConfig, phone: str, message: str) -> dict:
    to = normalize_indian_mobile(phone)
    if not to:
        raise SmsError("Not a valid Indian mobile number")
    if not cfg.ready:
        raise SmsError("SMS is not set up. An admin can connect it in Settings → SMS gateway.")
    return _send_twilio(cfg, to, message) if cfg.provider == "twilio" else _send_textbee(cfg, to, message)
