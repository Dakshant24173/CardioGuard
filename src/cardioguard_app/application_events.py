"""Safe application-boundary events, separate from immutable backend results."""
from dataclasses import asdict, dataclass
from uuid import uuid4


@dataclass(frozen=True)
class ApplicationEvent:
    event_id: str
    code: str
    stage: str
    status: str
    message: str

    def to_dict(self):
        return asdict(self)


def event(code, stage, status="blocked"):
    # All messages are fixed. Exception messages/tracebacks and source data never enter events.
    match code:
        case "invalid_report":
            message = "Enter a nonempty interpretation of at most 20,000 characters. The original text will be preserved."
        case "invalid_schema":
            message = "Select an explicitly supported parser version."
        case "source_unavailable":
            message = "This predefined evidence source is unavailable or failed its integrity checks. Select another verified source."
        case "pairing_required":
            message = "Confirm the exact report and selected evidence pairing before running this review."
        case "stale_pairing":
            message = "The inputs changed. Prepare and confirm the new pairing before running a review."
        case "source_validation_failed":
            message = "Source validation blocked this review. No final claim interpretations or scores were published."
        case "explanation_audit_failed":
            message = "The explanation audit blocked publication. No unaudited claim interpretations or scores are displayed."
        case "pipeline_blocked":
            message = "A required backend stage blocked or failed. Only validated failure information and trusted intermediate restrictions are available."
        case _:
            code = "application_failed"
            message = "The review could not be completed. Previous results were cleared. Reset or prepare the inputs again."
    return ApplicationEvent("app-event:" + uuid4().hex, code, stage, status, message)


class ApplicationFailure(ValueError):
    def __init__(self, code, stage):
        self.event = event(code, stage)
        super().__init__(self.event.message)
