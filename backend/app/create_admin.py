"""Create an administrator. There is no public sign-up for this role.

Usage: python -m app.create_admin --email admin@example.com --phone 9800000000
"""

import argparse
import getpass
import sys

from pydantic import BaseModel, ValidationError

from app.core.database import SessionLocal
from app.core.errors import FieldConflictError
from app.schemas.fields import Email, NewPassword, Phone
from app.services import user_service


class AdminInput(BaseModel):
    email: Email
    phone: Phone
    password: NewPassword


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an administrator account.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--phone", required=True)
    args = parser.parse_args()
    password = getpass.getpass("Password (at least 8 characters): ")

    try:
        data = AdminInput(email=args.email, phone=args.phone, password=password)
        with SessionLocal() as db:
            user = user_service.create_admin(db, data.email, data.phone, data.password)
            db.commit()
    except ValidationError as exc:
        sys.exit("\n".join(f"{e['loc'][0]}: {e['msg']}" for e in exc.errors()))
    except FieldConflictError as exc:
        sys.exit(exc.detail[0]["msg"])
    print(f"Created administrator {user.email}")


if __name__ == "__main__":
    main()
