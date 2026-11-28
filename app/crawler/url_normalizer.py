"""URL normalization and hashing utilities."""

from hashlib import sha256
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


TRACKING_QUERY_PREFIXES = ("utm_",)
TRACKING_QUERY_KEYS = {"fbclid", "gclid", "mc_cid", "mc_eid", "igshid"}


class URLNormalizer:
    """Normalize article URLs before deduplication."""

    @staticmethod
    def normalize(url: str) -> str:
        """Return a stable URL with trackers and fragments removed."""
        parts = urlsplit(url.strip())
        netloc = parts.netloc.lower()
        path = parts.path or "/"
        if path != "/" and path.endswith("/"):
            path = path.rstrip("/")

        kept_params = []
        for key, value in parse_qsl(parts.query, keep_blank_values=True):
            key_lower = key.lower()
            if key_lower in TRACKING_QUERY_KEYS:
                continue
            if key_lower.startswith(TRACKING_QUERY_PREFIXES):
                continue
            kept_params.append((key, value))

        query = urlencode(kept_params, doseq=True)
        return urlunsplit((parts.scheme.lower() or "https", netloc, path, query, ""))

    @staticmethod
    def hash_url(url: str) -> str:
        """Return SHA-256 hash of a normalized URL."""
        return sha256(url.encode("utf-8")).hexdigest()


url_normalizer = URLNormalizer()
