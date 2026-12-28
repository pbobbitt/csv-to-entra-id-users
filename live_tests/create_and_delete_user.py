import sys
import os

# Allow imports from the root folder
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from graph_service import MSGraphService, make_temp_password


def run_create_user_test():
    print("\n=== Live M365 User Creation Test ===")
    tenant = input("Enter Tenant Domain (e.g. company.onmicrosoft.com): ").strip()

    if not tenant:
        print("Error: Domain cannot be empty.")
        return

    # 1. Clean domain for email generation so admin@example.com becomes example.com
    domain = tenant.split("@")[-1]
    test_email = f"ajani.goldmane@{domain}"

    print(f"\n1. Connecting to {tenant}...")
    graph = MSGraphService(tenant)

    # 2. Attempt creation
    print(f"\n2. Creating test user: Ajani Goldmane <{test_email}>...")
    success, res = graph.create_user(
        first_name="Ajani",
        last_name="Goldmane",
        email=test_email,
        temp_password=make_temp_password(),
    )

    if success:
        print(f"\nSUCCESS: User '{test_email}' was created in Entra ID!")
        print(f"   Display Name: {res.get('displayName')}")
        print(f"   User ID:      {res.get('id')}")
    else:
        error_msg = res.get("error", {}).get("message", "Unknown error")
        print(f"\nFAILED to create user: {error_msg}")
        return

    # 3. Cleanup option
    print("\n" + "=" * 50)
    choice = (
        input(
            "Do you want to DELETE this test user now to keep your tenant clean? (y/n): "
        )
        .strip()
        .lower()
    )

    if choice == "y":
        print(f"Cleaning up: Deleting {test_email}...")
        deleted = graph.delete_user(test_email)
        if deleted:
            print(f"User {test_email} was successfully deleted!")
        else:
            print(
                "Could not delete automatically. You can remove it manually from the M365 Admin Portal."
            )
    else:
        print(
            f"User left active. Check your M365 Admin Portal to see '{test_email}' in the user list!"
        )


if __name__ == "__main__":
    run_create_user_test()
