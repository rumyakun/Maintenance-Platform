"""Schema-owned error paths; unknown keys and union labels never escape."""

from typing import get_args

from pydantic import BaseModel

from .transport import FieldIssue


def _model_type(annotation: object) -> type[BaseModel] | None:
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return annotation
    for argument in get_args(annotation):
        model = _model_type(argument)
        if model is not None:
            return model
    return None


def sanitized_issues(
    errors: list[dict], model: type[BaseModel], *, prefix: str, code: str
) -> list[FieldIssue]:
    issues: list[FieldIssue] = []
    for error in errors:
        current = model
        path = [prefix] if prefix else []
        location = error["loc"]
        if location and location[0] == "body":
            location = location[1:]
        for part in location:
            if isinstance(part, int):
                # Array offsets are unnecessary for the public error contract.
                continue
            if current is None or part not in current.model_fields:
                break
            path.append(part)
            current = _model_type(current.model_fields[part].annotation)
        issue = FieldIssue(field_key=".".join(path) or "request", issue_code=code)
        if issue not in issues:
            issues.append(issue)
    return issues
