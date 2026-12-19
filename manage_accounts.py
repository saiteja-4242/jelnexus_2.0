"""
Local CLI utility to provision real Gmail-based Higher Authority or Authority Officer
accounts securely using bcrypt (passwords entered privately via getpass — never stored in code).

Usage:
    python manage_accounts.py create-admin
    python manage_accounts.py create-officer
    python manage_accounts.py reset-password
    python manage_accounts.py list
"""

import getpass
import sys

from jalnexus.auth import provision_staff_account, reset_staff_password
from jalnexus.db import init_db, list_users, mask_mobile


def main() -> None:
    init_db()
    if len(sys.argv) < 2 or sys.argv[1] not in ("create-admin", "create-officer", "reset-password", "list"):
        print("Usage: python manage_accounts.py [create-admin | create-officer | reset-password | list]")
        sys.exit(1)

    cmd = sys.argv[1]
    if cmd == "list":
        users = list_users()
        print(f"Total accounts: {len(users)}")
        for u in users:
            print(
                f"  U-{u['id']:<3} role={u['role']:<10} email={u['email'] or '-':<32} "
                f"mobile={mask_mobile(u['mobile'])} active={u['is_active']} demo={u['is_demo']}"
            )
        return

    if cmd == "reset-password":
        print("\nReset password for an Authority Officer or Higher Authority account")
        identifier = input("Registered Email or 10-digit Mobile: ").strip()
        new_pw = getpass.getpass("New Password (min 8 chars, letter + number): ")
        confirm = getpass.getpass("Confirm New Password: ")
        ok, msg = reset_staff_password(
            identifier=identifier,
            new_password=new_pw,
            confirm_password=confirm,
            allow_cli_bootstrap=True,
        )
        print(("\nSUCCESS: " if ok else "\nFAILED: ") + msg.replace("**", "").replace("`", ""))
        if not ok:
            sys.exit(1)
        return

    role = "admin" if cmd == "create-admin" else "authority"
    label = "Higher Authority" if role == "admin" else "Authority Officer"
    print(f"\nProvision new {label} account (stored hashed with bcrypt in jalnexus.db)")
    full_name = input("Full Name: ").strip()
    email = input("Registered Email (e.g. name@gmail.com): ").strip()
    mobile = input("10-digit Mobile Number: ").strip()
    area = input("Zone / Area (default: District HQ): ").strip() or "District HQ"
    designation = input(f"Designation (default: {label}): ").strip() or label
    password = getpass.getpass("Password (min 8 chars, letter + number): ")
    confirm = getpass.getpass("Confirm Password: ")

    ok, msg, user = provision_staff_account(
        full_name=full_name,
        email=email,
        mobile=mobile,
        password=password,
        confirm_password=confirm,
        role=role,
        area=area,
        designation=designation,
        allow_cli_bootstrap=True,
    )
    if ok and user:
        print(f"\nSUCCESS: {label} account created (U-{user['id']}, email={user['email']}).")
        print("NOTE: The user will be prompted to replace this temporary password on first login.")
        print("Sign in at http://localhost:8501/?page=login")
    else:
        print(f"\nFAILED: {msg}")
        sys.exit(1)


if __name__ == "__main__":
    main()
