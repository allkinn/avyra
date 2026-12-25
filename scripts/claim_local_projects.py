"""Assign local projects to one existing account, run only on a trusted local copy."""
import argparse
from sqlalchemy import select, update
from backend.app.core.database import SessionLocal
from backend.app.models.account import Account
from backend.app.models.project import ResearchProject


def main():
    parser = argparse.ArgumentParser(description="Assign all unowned local projects to an existing account.")
    parser.add_argument("--account-email", required=True)
    parser.add_argument("--apply", action="store_true", help="Actually make changes; omit for a preview.")
    args = parser.parse_args()
    with SessionLocal() as db:
        account = db.scalar(select(Account).where(Account.email == args.account_email.strip().lower()))
        if not account:
            parser.error("Account not found.")
        projects = list(db.scalars(select(ResearchProject).where(ResearchProject.owner_id.is_(None))))
        print(f"Account: {account.email}. Unowned projects: {len(projects)}.")
        for project in projects:
            print(f"{project.id}  {project.title}")
        if args.apply:
            ids = [project.id for project in projects]
            if ids:
                db.execute(update(ResearchProject).where(ResearchProject.id.in_(ids), ResearchProject.owner_id.is_(None)).values(owner_id=account.id))
                db.commit()
            print("Done.")
        else:
            print("Preview only. No changes made.")

if __name__ == "__main__":
    main()
