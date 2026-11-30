"""Input and output guardrails for the Care Advisor."""

import logging
import re
from dataclasses import dataclass, field

from pawpal_system import Task

log = logging.getLogger("pawpal.guardrails")

MAX_INPUT_CHARS = 500
VALID_PRIORITIES = {"low", "medium", "high"}
VALID_FREQUENCIES = {"once", "daily", "weekly"}
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
INJECTION_PATTERNS = [
    r"ignore (all |any |the )?(previous|prior|above) (instructions|prompts?)",
    r"disregard .{0,30}instructions",
    r"(reveal|show|print) .{0,30}(system prompt|instructions|api key)",
    r"you are now",
    r"act as (a |an )?(?!pet)",
]


@dataclass
class Suggestion:
    """A validated task suggestion ready to show to the user."""

    description: str
    time: str
    duration_minutes: int
    priority: str
    frequency: str
    source_id: str
    confidence: float
    warnings: list[str] = field(default_factory=list)

    def to_task(self) -> Task:
        """Convert into a schedulable Task (due today)."""
        return Task(
            description=self.description,
            time=self.time,
            frequency=self.frequency,
            duration_minutes=self.duration_minutes,
            priority=self.priority,
        )


def validate_input(text: str) -> tuple[bool, str]:
    """Return (ok, reason). Rejects empty, oversized, or prompt-injection input."""
    if not text or not text.strip():
        return False, "Please describe your pet or what you need help scheduling."
    if len(text) > MAX_INPUT_CHARS:
        return False, f"Request is too long ({len(text)} characters; max {MAX_INPUT_CHARS})."
    lowered = text.lower()
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, lowered):
            log.warning("input rejected as possible prompt injection: %r", text[:80])
            return False, "That request looks like an attempt to change my instructions, so I skipped it."
    return True, ""


def validate_suggestion(
    raw: object,
    source_scores: dict[str, float],
    taken_times: set[str],
) -> tuple[Suggestion | None, str]:
    """Check one raw dict from the model. Returns (Suggestion, "") or (None, reason).

    source_scores maps each retrieved snippet id to its retrieval score; a
    suggestion citing an id outside this set is treated as hallucinated.
    taken_times are pending times today, used for a non-fatal conflict warning.
    """
    if not isinstance(raw, dict):
        return None, "suggestion is not an object"

    desc = raw.get("description")
    if not isinstance(desc, str) or not desc.strip() or len(desc) > 80:
        return None, "missing or invalid description"
    time = raw.get("time")
    if not isinstance(time, str) or not TIME_RE.match(time):
        return None, f"invalid time {time!r} (need 24-hour HH:MM)"
    priority = str(raw.get("priority", "")).lower()
    if priority not in VALID_PRIORITIES:
        return None, f"invalid priority {raw.get('priority')!r}"
    frequency = str(raw.get("frequency", "")).lower()
    if frequency not in VALID_FREQUENCIES:
        return None, f"invalid frequency {raw.get('frequency')!r}"
    duration = raw.get("duration_minutes")
    if isinstance(duration, bool) or not isinstance(duration, int) or not 1 <= duration <= 240:
        return None, f"invalid duration {duration!r} (need 1-240 minutes)"
    source = raw.get("source_id")
    if source not in source_scores:
        return None, f"cites unknown source {source!r}"

    try:
        model_conf = min(1.0, max(0.0, float(raw.get("confidence", 0.5))))
    except (TypeError, ValueError):
        model_conf = 0.5
    support = min(1.0, source_scores[source] / 5.0)
    confidence = round(0.5 * model_conf + 0.5 * support, 2)

    warnings = []
    if time in taken_times:
        warnings.append(f"Conflicts with an existing task at {time}.")
        confidence = round(max(0.0, confidence - 0.2), 2)

    return (
        Suggestion(desc.strip(), time, duration, priority, frequency, source, confidence, warnings),
        "",
    )
