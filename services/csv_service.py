"""
LeadPilot Nexus - CSV import/export service.

Import is defensive: a bad row never aborts the whole import, it is
simply counted as skipped/errored and processing continues.
"""
from __future__ import annotations

import csv
import io
from typing import IO

from sqlalchemy.orm import Session

import crud
import schemas
from config import settings

REQUIRED_COLUMNS = {"first_name"}
KNOWN_COLUMNS = [
    "first_name",
    "last_name",
    "email",
    "phone",
    "job_title",
    "company",
    "industry",
    "company_size",
    "location",
    "website",
    "source",
    "notes",
]

EXPORT_COLUMNS = KNOWN_COLUMNS + [
    "status",
    "priority",
    "score",
    "classification",
    "tags",
]


def import_leads_from_csv(db: Session, file_obj: IO[bytes]) -> schemas.CSVImportResult:
    raw = file_obj.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = raw.decode("latin-1")
        except Exception:  # noqa: BLE001
            return schemas.CSVImportResult(
                imported=0, skipped=0, errors=["Could not decode file as text."]
            )

    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        return schemas.CSVImportResult(imported=0, skipped=0, errors=["CSV file is empty."])

    fieldnames = {name.strip().lower() for name in reader.fieldnames if name}
    missing = REQUIRED_COLUMNS - fieldnames
    if missing:
        return schemas.CSVImportResult(
            imported=0,
            skipped=0,
            errors=[f"Missing required column(s): {', '.join(sorted(missing))}"],
        )

    imported = 0
    skipped = 0
    errors: list[str] = []

    row_number = 1  # header is row 1
    while True:
        row_number += 1
        try:
            row = next(reader)
        except StopIteration:
            break
        except csv.Error as exc:
            # e.g. a field over the csv module's size limit: the reader
            # resumes at the next record, so skip just this one.
            skipped += 1
            errors.append(f"Row {row_number}: could not be parsed ({exc}), skipped.")
            continue

        if row_number - 1 > settings.max_csv_rows:
            errors.append(
                f"Row {row_number}: import limit of {settings.max_csv_rows} rows reached, "
                "remaining rows were skipped."
            )
            skipped += 1
            continue

        normalized = {
            (k or "").strip().lower(): (v or "").strip() for k, v in row.items() if k
        }
        first_name = normalized.get("first_name", "").strip()
        if not first_name:
            skipped += 1
            errors.append(f"Row {row_number}: missing required 'first_name', skipped.")
            continue

        payload = {col: normalized.get(col, "") for col in KNOWN_COLUMNS}
        payload["source"] = payload.get("source") or "CSV Import"

        try:
            lead_data = schemas.LeadCreate(**payload)
            crud.create_lead(db, lead_data)
            imported += 1
        except Exception as exc:  # noqa: BLE001
            skipped += 1
            errors.append(f"Row {row_number}: {exc}")
            continue

    return schemas.CSVImportResult(imported=imported, skipped=skipped, errors=errors[:50])


def export_leads_to_csv(db: Session) -> str:
    leads, _ = crud.list_leads(db, page=1, page_size=100_000)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=EXPORT_COLUMNS)
    writer.writeheader()
    for lead in leads:
        writer.writerow({col: getattr(lead, col, "") for col in EXPORT_COLUMNS})
    return buffer.getvalue()
