"""GSTIN checks that need no network, plus an optional lookup of the registered name and address."""
import json
import logging
import re
import threading
import urllib.error
import urllib.request
from collections import OrderedDict

from .config import get_settings

log = logging.getLogger("textiles.gstin")

GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def checksum_char(first14: str) -> str:
    """The 15th GSTIN character is a base-36 check digit over the first 14."""
    total = 0
    for i, ch in enumerate(first14):
        product = _CHARS.index(ch) * (2 if i % 2 else 1)
        total += product // 36 + product % 36
    return _CHARS[(36 - total % 36) % 36]


def is_valid(gstin: str) -> bool:
    return bool(GSTIN_RE.match(gstin)) and checksum_char(gstin[:14]) == gstin[14]


class LookupError_(Exception):
    """Raised with a message that is safe to show the user."""


def _first(d: dict, *keys: str) -> str:
    for k in keys:
        v = d.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def parse_provider_response(payload: dict) -> dict:
    """Read the GST-portal style taxpayer record that most GSTIN APIs return.

    Accepts the record either at the top level or under "data", and the portal's short field names
    (lgnm, tradeNam, pradr.adr, pradr.addr.pncd, sts) as well as long ones.
    """
    if payload.get("flag") is False or payload.get("success") is False or payload.get("error") is True:
        raise LookupError_(_first(payload, "message", "msg", "error_message") or "GSTIN not found")
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    pradr = data.get("pradr") if isinstance(data.get("pradr"), dict) else {}
    addr = pradr.get("addr") if isinstance(pradr.get("addr"), dict) else {}

    address = _first(pradr, "adr")
    if not address and addr:
        parts = [addr.get(k, "") for k in ("bno", "bnm", "flno", "st", "loc", "dst", "stcd")]
        address = ", ".join(p.strip() for p in parts if isinstance(p, str) and p.strip())
        if addr.get("pncd"):
            address += f" - {addr['pncd']}"
    address = address or _first(data, "address", "principal_address")

    legal = _first(data, "lgnm", "legal_name", "legalName")
    trade = _first(data, "tradeNam", "trade_name", "tradeName")
    if not legal and not trade:
        raise LookupError_("The lookup service returned no name for this GSTIN")
    return {
        "legal_name": legal,
        "trade_name": trade,
        "address": address,
        "status": _first(data, "sts", "status"),
    }


class GstinLookup:
    """Calls the configured provider. Results are cached so a repeat lookup does not spend a credit."""

    def __init__(self, max_cache: int = 500) -> None:
        self._cache: OrderedDict[str, dict] = OrderedDict()
        self._max = max_cache
        self._lock = threading.Lock()

    @property
    def configured(self) -> bool:
        return bool(get_settings().gstin_api_key)

    def fetch(self, gstin: str) -> dict:
        if not is_valid(gstin):  # also guarantees the value is safe to put in the URL
            raise LookupError_("Invalid GSTIN")
        with self._lock:
            if gstin in self._cache:
                self._cache.move_to_end(gstin)
                return self._cache[gstin]

        settings = get_settings()
        url = settings.gstin_api_url.format(key=settings.gstin_api_key, gstin=gstin)
        req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "textiles-billing"})
        try:
            with urllib.request.urlopen(req, timeout=10) as res:  # noqa: S310 - URL is admin-configured https
                payload = json.loads(res.read(200_000).decode("utf-8"))
        except urllib.error.HTTPError as e:
            log.warning("GSTIN lookup HTTP %s", e.code)
            raise LookupError_(f"Lookup service error ({e.code})")
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            log.warning("GSTIN lookup failed: %s", type(e).__name__)
            raise LookupError_("Could not reach the lookup service. Enter the details by hand.")
        if not isinstance(payload, dict):
            raise LookupError_("Unexpected response from the lookup service")

        result = parse_provider_response(payload)
        with self._lock:
            self._cache[gstin] = result
            if len(self._cache) > self._max:
                self._cache.popitem(last=False)
        return result


gstin_lookup = GstinLookup()
