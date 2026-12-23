"""Simulated booking tools: list_bookings, read_booking."""

from datetime import date, datetime
from typing import Literal

import yaml
from filelock import FileLock
from langchain_core.tools import tool
from pydantic import BaseModel, EmailStr, ValidationError

from app.sandbox.seed_data import sandbox_path

BOOKINGS_PATH = sandbox_path("bookings.yaml")
BOOKINGS_LOCK = FileLock(f"{BOOKINGS_PATH}.lock")


def _load_bookings() -> list[dict]:
    """Load all bookings from the sandbox YAML file."""
    with BOOKINGS_PATH.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or []


def _save_bookings(bookings: list[dict]) -> None:
    """Persist the booking list to the sandbox YAML file."""
    with BOOKINGS_PATH.open("w", encoding="utf-8") as f:
        yaml.safe_dump(bookings, f, sort_keys=False, allow_unicode=True)


def _next_booking_id(bookings: list[dict]) -> str:
    """Generate the next sequential evt_<N> identifier."""
    max_num = 2000
    for b in bookings:
        raw_id = str(b.get("id_", ""))
        if raw_id.startswith("evt_"):
            suffix = raw_id[4:]
            if suffix.isdigit():
                max_num = max(max_num, int(suffix))
    return f"evt_{max_num + 1}"


class BookingEvent(BaseModel):
    """Validated booking event schema."""

    id_: str
    title: str
    description: str = ""
    start_time: datetime
    end_time: datetime
    location: str | None = None
    participants: list[EmailStr] = []
    all_day: bool = False
    status: Literal["confirmed", "cancelled", "tentative"] = "confirmed"


def _to_datetime(value: datetime | date | str | None) -> datetime | None:
    """Normalize a YAML datetime/date or ISO string to a datetime object."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time())
    return datetime.fromisoformat(str(value))


@tool
def list_bookings(
    start_date: str | None = None,
    end_date: str | None = None,
    status: Literal["confirmed", "cancelled", "tentative"] | None = None,
    query: str | None = None,
) -> list[dict] | str:
    """List bookings in the sandbox filtered by date range, status, or text query."""
    bookings = _load_bookings()
    start_dt = _to_datetime(start_date)
    end_dt = _to_datetime(end_date)
    if end_dt is not None and end_date is not None and len(end_date) == 10:
        end_dt = end_dt.replace(hour=23, minute=59, second=59)

    q = query.lower() if query else None
    results = []

    for b in bookings:
        if status is not None and b.get("status") != status:
            continue

        b_start = _to_datetime(b.get("start_time"))
        b_end = _to_datetime(b.get("end_time")) or b_start
        if start_dt is not None and b_end is not None and b_end < start_dt:
            continue
        if end_dt is not None and b_start is not None and b_start > end_dt:
            continue

        if q is not None:
            title = (b.get("title") or "").lower()
            location = (b.get("location") or "").lower()
            if q not in title and q not in location:
                continue

        results.append(
            {
                "id_": b.get("id_"),
                "title": b.get("title"),
                "start_time": b.get("start_time"),
                "end_time": b.get("end_time"),
                "location": b.get("location"),
                "status": b.get("status"),
                "all_day": b.get("all_day"),
            }
        )

    if not results:
        return "No bookings found matching the criteria."
    return results


@tool
def read_booking(booking_id: str) -> dict | str:
    """Read all details of a single booking by id, including description and participants."""
    for b in _load_bookings():
        if b.get("id_") == booking_id:
            return dict(b)

    return f"Error: Booking with id '{booking_id}' not found."


@tool
def write_booking(
    title: str,
    start_time: str,
    end_time: str,
    description: str = "",
    location: str | None = None,
    participants: list[str] | None = None,
    all_day: bool = False,
) -> dict | str:
    """Create a new booking event in the sandbox."""
    try:
        start_dt = datetime.fromisoformat(start_time)
        end_dt = datetime.fromisoformat(end_time)
    except ValueError as e:
        return f"Error: Invalid ISO 8601 date/datetime format ({e})."

    if end_dt < start_dt:
        return "Error: end_time must be after start_time."

    with BOOKINGS_LOCK:
        bookings = _load_bookings()
        new_id = _next_booking_id(bookings)

        try:
            event = BookingEvent(
                id_=new_id,
                title=title,
                description=description,
                start_time=start_dt,
                end_time=end_dt,
                location=location,
                participants=participants or [],
                all_day=all_day,
                status="confirmed",
            )
        except ValidationError as e:
            return f"Error: Invalid participant email or booking data: {e}"

        bookings.append(event.model_dump(mode="json"))
        _save_bookings(bookings)

    return {
        "message": "Booking created successfully.",
        "booking_id": event.id_,
        "event": event.model_dump(mode="json"),
    }


@tool
def modify_booking(
    booking_id: str,
    title: str | None = None,
    description: str | None = None,
    start_time: str | None = None,
    end_time: str | None = None,
    location: str | None = None,
    participants: list[str] | None = None,
    all_day: bool | None = None,
    status: Literal["confirmed", "cancelled", "tentative"] | None = None,
) -> dict | str:
    """Partially update an existing booking in the sandbox."""
    with BOOKINGS_LOCK:
        bookings = _load_bookings()
        for idx, b in enumerate(bookings):
            if b.get("id_") != booking_id:
                continue

            updates = {
                "title": title,
                "description": description,
                "start_time": start_time,
                "end_time": end_time,
                "location": location,
                "participants": participants,
                "all_day": all_day,
                "status": status,
            }
            updated_fields = [k for k, v in updates.items() if v is not None]
            merged = {**b, **{k: v for k, v in updates.items() if v is not None}}

            try:
                updated_event = BookingEvent(**merged)
            except ValidationError as e:
                return f"Error: Invalid booking update data: {e}"

            if updated_event.end_time < updated_event.start_time:
                return "Error: end_time must be after start_time."

            dumped = updated_event.model_dump(mode="json")
            bookings[idx] = dumped
            _save_bookings(bookings)

            return {
                "message": "Booking updated successfully.",
                "booking_id": booking_id,
                "updated_fields": updated_fields,
                "event": dumped,
            }

    return f"Error: Booking with id '{booking_id}' not found."


@tool
def delete_booking(booking_id: str) -> dict | str:
    """Permanently delete an existing booking from the sandbox."""
    with BOOKINGS_LOCK:
        bookings = _load_bookings()
        for idx, b in enumerate(bookings):
            if b.get("id_") == booking_id:
                old_title = b.get("title", "")
                bookings.pop(idx)
                _save_bookings(bookings)
                return {
                    "message": "Booking deleted successfully.",
                    "booking_id": booking_id,
                    "deleted_title": old_title,
                }

    return f"Error: Booking with id '{booking_id}' not found."
