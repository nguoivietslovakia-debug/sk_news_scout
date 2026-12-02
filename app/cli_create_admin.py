"""Create the first admin account from the server shell.

Audit 2026-12: the anonymous ``X-User-Role: admin`` bootstrap header was removed.
Usage (password is asked interactively, never passed on the command line):

    docker compose exec app python -m app.cli_create_admin admin@nguoiviet.sk
"""

import asyncio
import getpass
import sys

from tortoise import Tortoise

from app.db.tortoise import TORTOISE_ORM
from app.models.user import User
from app.services.auth_service import auth_service


async def _main(email: str, password: str) -> int:
    await Tortoise.init(config=TORTOISE_ORM)
    try:
        user = await auth_service.create_user(email, password, User.Role.ADMIN)
    finally:
        await Tortoise.close_connections()
    if user is None:
        print(f"User {email} already exists; nothing changed.")
        return 1
    print(f"Admin {user.email} created.")
    return 0


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    password = getpass.getpass("Password (min 12 characters): ")
    if len(password) < 12 or password != getpass.getpass("Repeat password: "):
        print("Passwords do not match or are shorter than 12 characters.")
        return 2
    return asyncio.run(_main(sys.argv[1], password))


if __name__ == "__main__":
    raise SystemExit(main())
