"""Administrative CLI bootstrap for granting the initial recruiter role.

This script requires direct server/database shell access and intentionally has
no public HTTP endpoint. Once Organization Invitations are deployed (see
docs/architecture/ORGANIZATION_INVITATION_DESIGN.md), use invitations for all
subsequent recruiter/member onboarding.

Usage (from backend/):
    python -m scripts.bootstrap_recruiter --user-id <id> --confirm
"""
import argparse
import asyncio
import sys

from sqlalchemy import select

from app.db.session import async_session
from app.models.user import User


async def promote_user(user_id: str, confirm: bool) -> int:
    if not confirm:
        print("Refusing to modify database without --confirm flag.", file=sys.stderr)
        return 2

    async with async_session() as db:
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalars().first()
        if user is None:
            print(f"User not found: {user_id}", file=sys.stderr)
            return 1

        if user.role == "recruiter":
            print(f"User {user.id} already has role='recruiter'.")
            return 0

        user.role = "recruiter"
        await db.commit()
        print(f"Bootstrapped user {user.id} to role='recruiter'.")
        return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Bootstrap an initial recruiter account (CLI only).")
    parser.add_argument("--user-id", required=True, help="Target users.id value")
    parser.add_argument("--confirm", action="store_true", help="Explicit confirmation to update role")
    args = parser.parse_args()
    return asyncio.run(promote_user(args.user_id, args.confirm))


if __name__ == "__main__":
    raise SystemExit(main())
