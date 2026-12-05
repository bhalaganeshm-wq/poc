"""Small query helpers shared by the routers."""


def like_pattern(q: str) -> str:
    """Escape LIKE wildcards in user input so a search for '50%' matches literally."""
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
