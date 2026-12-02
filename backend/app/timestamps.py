from datetime import UTC, datetime


def to_db(value: datetime):
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("A timezone is required")
    return value.astimezone(UTC).replace(tzinfo=None)


def to_api(value: datetime):
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def now():
    return to_db(datetime.now(UTC))
