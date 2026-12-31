import sys
import requests
from csv_handler import parse_csv
from graph_service import MSGraphService, make_temp_password
from matching import sort_users


def main():
    """Audits a user CSV against Entra ID / M365 identities.

    Identifies exact matches, Exchange aliases, .onmicrosoft.com accounts
    needing a UPN rename, and missing users to provision.
    """
    print("=" * 60)
    print("   M365 IDENTITY AUDIT & PROVISIONING TOOL")
    print("=" * 60)

    # Inputs
    tenant_id = input("Enter Tenant Domain or M365 Tenant ID: ").strip()
    csv_path = input("Enter path to your CSV file: ").strip().strip('"')

    if not tenant_id or not csv_path:
        print("Error: Tenant Domain and CSV path are required.")
        sys.exit(1)

    # Parse CSV
    csv_users = parse_csv(csv_path)
    print(f"\nLoaded {len(csv_users)} users from CSV.")

    # Authenticate with Graph
    print("Connecting to Microsoft Graph...")
    graph = MSGraphService(tenant_id)

    # Fetch and Index Cloud Identities
    print("Auditing tenant identities against CSV...")
    identities = graph.get_tenant_identities()
    groups = sort_users(csv_users, identities)
    already_existing_upn = groups["exists"]
    already_existing_alias = groups["alias"]
    to_update_upn = groups["rename"]
    to_create_users = groups["create"]

    # --------------------------------------------------
    # AUDIT REPORT DISPLAY
    # --------------------------------------------------
    print("\n" + "=" * 60)
    print("                AUDIT REPORT")
    print("=" * 60)

    print(f"1. Primary UPN Matches (Skipped): {len(already_existing_upn)}")
    for u in already_existing_upn:
        print(f"      • {u['first_name']} {u['last_name']} <{u['email']}>")

    print(f"\n2. [{len(already_existing_alias)}] found in aliases already (Skipped):")
    for u in already_existing_alias:
        print(f"      • {u['email']}  -->  (Owned by: {u['owner']})")

    print(
        f"\n3. Matches .onmicrosoft.com accounts (Proposed UPN Rename): {len(to_update_upn)}"
    )
    for u in to_update_upn:
        print(f"      • Current:  {u['current_upn']}")
        print(f"        Proposed: {u['email']}")
        print()

    print(f"4. Missing from M365 (To Create): {len(to_create_users)}")
    for u in to_create_users:
        print(f"      • {u['first_name']} {u['last_name']} <{u['email']}>")

    print("=" * 60)

    # Exit early if nothing needs to be done
    if not to_update_upn and not to_create_users:
        print(
            "\nAll accounts already exist and are properly configured! No action required.\n"
        )
        return

    # --------------------------------------------------
    # PHASE 1: PROCESS UPN RENAMES
    # --------------------------------------------------
    stopped_on = None  # The person a rename or create call broke on, if any
    renamed_accounts = []  # Tracks {"id": ..., "old_upn": ..., "new_upn": ...}

    if to_update_upn:
        confirm_update = (
            input(
                f"\nDo you want to update UPNs for these {len(to_update_upn)} .onmicrosoft.com account(s)? (y/n): "
            )
            .strip()
            .lower()
        )

        if confirm_update in ("y", "yes"):
            print("\nUpdating UPNs in Entra ID...")
            for u in to_update_upn:
                try:
                    success, res = graph.update_user_upn(u["id"], u["email"])
                except requests.RequestException as e:
                    stopped_on = u["current_upn"]
                    print(f"  [STOPPED] {stopped_on}: {type(e).__name__}")
                    break
                if success:
                    print(f"  [UPDATED] {u['current_upn']}  -->  {u['email']}")
                    renamed_accounts.append(
                        {
                            "id": u["id"],
                            "old_upn": u["current_upn"],
                            "new_upn": u["email"],
                        }
                    )
                else:
                    err = res.get("error", {}).get("message", "Unknown error")
                    print(f"  [FAILED]  {u['current_upn']}: {err}")
        else:
            print("\nSkipped UPN updates. No accounts were renamed.")

    # --------------------------------------------------
    # PHASE 2: PROCESS BRAND NEW USERS
    # --------------------------------------------------
    newly_created = []

    if to_create_users and not stopped_on:
        confirm_create = (
            input(
                f"\nDo you want to create these {len(to_create_users)} missing users in M365 (Unlicensed)? (y/n): "
            )
            .strip()
            .lower()
        )

        if confirm_create in ("y", "yes"):
            print("\nProvisioning accounts into Entra ID...")
            print("Save these passwords now. They are only shown once.")
            for u in to_create_users:
                password = make_temp_password()
                try:
                    success, res = graph.create_user(
                        u["first_name"], u["last_name"], u["email"], password
                    )
                except requests.RequestException as e:
                    stopped_on = u["email"]
                    print(f"  [STOPPED] {stopped_on}: {type(e).__name__}")
                    break
                if success:
                    print(f"  [CREATED] {u['email']}  temporary password: {password}")
                    newly_created.append(u["email"])
                else:
                    err = res.get("error", {}).get("message", "Unknown error")
                    print(f"  [FAILED]  {u['email']}: {err}")
        else:
            print("\nSkipped account creation. No new accounts were provisioned.")

    # --------------------------------------------------
    # POST-ACTION REVIEW & ROLLBACK SAFETY NET
    # --------------------------------------------------
    if stopped_on:
        print(f"\nThe connection failed on {stopped_on}, so no more changes were made.")
        print("That last change may still have gone through. Check that account by hand.")

    if not renamed_accounts and not newly_created:
        if stopped_on:
            print("\nThere are no confirmed changes to undo. Session ended.\n")
            return
        print("\nNo directory modifications were made. Session ended.\n")
        return

    print("\n" + "=" * 60)
    print("SESSION SUMMARY:")
    if renamed_accounts:
        print(f"  • Renamed UPNs:           {len(renamed_accounts)}")
    if newly_created:
        print(f"  • Newly Created Accounts: {len(newly_created)}")
    print("\nVerify these changes in the M365 Admin Portal (Active Users).")
    print("=" * 60)

    while True:
        keep_choice = (
            input("\nDo you want to KEEP these changes in your tenant? (y/n): ")
            .strip()
            .lower()
        )

        if keep_choice in ("y", "yes"):
            print("\nChanges finalized! Tenant updates are complete.\n")
            break

        elif keep_choice in ("n", "no"):
            print("\nRollback requested! Reverting session changes...")

            failed = 0

            # Revert UPN renames back to their .onmicrosoft.com address
            for item in renamed_accounts:
                try:
                    success, _ = graph.update_user_upn(item["id"], item["old_upn"])
                except requests.RequestException:
                    success = False
                if success:
                    print(f"  [REVERTED] {item['new_upn']}  -->  {item['old_upn']}")
                else:
                    print(f"  [FAILED]   Could not revert user ID: {item['id']}")
                    failed += 1

            # Delete only the accounts that were created in this session
            for email in newly_created:
                try:
                    deleted = graph.delete_user(email)
                except requests.RequestException:
                    deleted = False
                if deleted:
                    print(f"  [DELETED]  {email}")
                else:
                    print(f"  [FAILED]   Could not remove: {email}")
                    failed += 1

            if failed:
                print(f"\nRollback finished, but {failed} change(s) need fixing by hand.\n")
            else:
                print("\nRollback complete.\n")
            if stopped_on:
                print(f"The undo did not touch {stopped_on}. Check that account by hand.\n")
            break

        else:
            print(
                "Invalid input! Please enter 'y' to keep the changes or 'n' to roll them back."
            )


if __name__ == "__main__":
    main()
