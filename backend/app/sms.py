"""Send SMS through textbee.dev, which uses the shop's own Android phone and SIM as the gateway."""
import json
import logging
import re
import urllib.error
import urllib.request

log = logging.getLogger("textiles.sms")

TEXTBEE_SEND_URL = "https://api.textbee.dev/api/v1/gateway/send-sms"

_ERRORS = {
    400: "The phone gateway refused the message. Check the textbee app is running and the phone is enabled in your textbee dashboard.",
    401: "The SMS API key is wrong or was revoked. Update it in Settings → SMS gateway.",
    403: "Your textbee account can't send messages. Verify your email in the textbee dashboard.",
    429: "Daily or monthly SMS limit reached on your textbee plan (free plan: 50 a day, 300 a month).",
}


class SmsError(Exception):
    """Raised with a message that is safe to show the user."""


def normalize_indian_mobile(raw: str) -> str:
    """Return +91XXXXXXXXXX, or "" if it is not a valid Indian mobile number."""
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10:
        digits = "91" + digits
    return f"+{digits}" if re.fullmatch(r"91[6-9][0-9]{9}", digits) else ""


def send_sms(api_key: str, device_id: str, phone: str, message: str) -> dict:
    to = normalize_indian_mobile(phone)
    if not to:
        raise SmsError("Not a valid Indian mobile number")
    body: dict = {"recipients": [to], "message": message}
    if device_id:
        body["deviceId"] = device_id
    req = urllib.request.Request(
        TEXTBEE_SEND_URL,
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={"x-api-key": api_key, "Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as res:  # noqa: S310 - fixed https URL
            payload = json.loads(res.read(100_000).decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        log.warning("SMS send failed: HTTP %s", e.code)
        raise SmsError(_ERRORS.get(e.code, f"SMS gateway error ({e.code})"))
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        log.warning("SMS send failed: %s", type(e).__name__)
        raise SmsError("Could not reach the SMS gateway. Check the internet connection and try again.")

    data = payload.get("data", payload) if isinstance(payload, dict) else {}
    if isinstance(data, dict) and data.get("success") is False:
        raise SmsError(str(data.get("message") or "The SMS gateway did not accept the message"))
    # Accepted is not delivered: the phone still has to send it.
    return {"to": to, "batch_id": (data or {}).get("smsBatchId") if isinstance(data, dict) else None}
