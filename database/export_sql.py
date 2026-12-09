"""Export schema definitions from a migrated MySQL test database."""

import argparse
import os
import re
import sys
from pathlib import Path

from sqlalchemy import create_engine, make_url

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.models import Base


def write(folder, filename, statements, *, stored=False):
    script = "-- Generated from a migrated MySQL database. Install via backend/manage.py.\n\n"
    if stored:
        script += "DELIMITER $$\n\n" + "$$\n\n".join(statements) + "$$\n\nDELIMITER ;\n"
    else:
        script += ";\n\n".join(statements) + ";\n"
    (folder / filename).write_text(script, encoding="utf-8")


def redact(ddl):
    ddl = re.sub(r"\bDEFINER=`[^`]+`@`[^`]+`\s+", "", ddl)
    return re.sub(r"\sAUTO_INCREMENT=\d+", "", ddl)


def object_ddl(connection, kind, name):
    column = "SQL Original Statement" if kind == "TRIGGER" else f"Create {kind.title()}"
    escaped = name.replace("`", "``")
    row = connection.exec_driver_sql(f"SHOW CREATE {kind} `{escaped}`").mappings().one()
    return redact(row[column])


def export(connection, folder):
    write(folder, "schema.sql", [object_ddl(connection, "TABLE", table.name) for table in Base.metadata.sorted_tables])
    write(folder, "views.sql", [object_ddl(connection, "VIEW", "v_claim_activity")])
    routines = connection.exec_driver_sql(
        "SELECT ROUTINE_TYPE, ROUTINE_NAME FROM information_schema.ROUTINES "
        "WHERE ROUTINE_SCHEMA = DATABASE() ORDER BY ROUTINE_NAME"
    ).all()
    for kind in ("FUNCTION", "PROCEDURE"):
        statements = [object_ddl(connection, kind, name) for routine_type, name in routines if routine_type == kind]
        if not statements:
            raise ValueError(f"No {kind.lower()} definitions found")
        write(folder, f"{kind.lower()}s.sql", statements, stored=True)
    triggers = connection.exec_driver_sql(
        "SELECT TRIGGER_NAME FROM information_schema.TRIGGERS WHERE TRIGGER_SCHEMA = DATABASE() ORDER BY TRIGGER_NAME"
    ).scalars()
    write(folder, "triggers.sql", [object_ddl(connection, "TRIGGER", name) for name in triggers], stored=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    raw_url = os.environ.get("CAMPUS_SQL_EXPORT_URL")
    if not raw_url or make_url(raw_url).drivername != "mysql+pymysql":
        parser.error("Set CAMPUS_SQL_EXPORT_URL to a migrated MySQL test database")
    engine = create_engine(raw_url, hide_parameters=True)
    args.output.mkdir(parents=True, exist_ok=True)
    try:
        with engine.connect() as connection:
            export(connection, args.output)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
