"""Turn Gemini's quota errors into something a reader can act on.

Google names the limit it refused on — per-minute and per-day caps are
different problems with different fixes, and collapsing both into one
generic sentence hides the only detail worth knowing.
"""

import re

_PER_DAY = re.compile(r"per[_ ]?da(y|ily)", re.I)
_PER_MINUTE = re.compile(r"per[_ ]?minute", re.I)
_LIMIT_VALUE = re.compile(r"quota_value:?\s*(\d+)", re.I)


def quota_message(exc: Exception) -> str:
    raw = str(exc)

    if _PER_DAY.search(raw):
        window = ("This is a daily cap, so waiting a few minutes will not clear "
                  "it — it resets at midnight US Pacific.")
    elif _PER_MINUTE.search(raw):
        window = "This is a per-minute limit, so it should clear within a minute."
    else:
        window = ("Wait a minute and retry; if it persists it is likely a daily "
                  "cap rather than a burst limit.")

    limit = _LIMIT_VALUE.search(raw)
    allowance = f" The allowance reported was {limit.group(1)}." if limit else ""

    return (
        f"Gemini refused the request: quota reached. {window}{allowance} "
        "A new API key in the same Google Cloud project shares this quota and "
        "will not help; switching GENERATION_MODEL, using a different project, "
        "or enabling billing will."
    )
