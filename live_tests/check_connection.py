import sys
import os

# Allow Python to find modules in the root folder
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from graph_service import MSGraphService


def run_smoke_test():
    print("\n=== Live M365 Cloud Connection Test ===")
    tenant = input("Enter Tenant Domain (e.g. company.onmicrosoft.com): ").strip()

    if not tenant:
        print("Error: Tenant domain cannot be empty.")
        return

    print(f"\nConnecting to {tenant}...")
    graph = MSGraphService(tenant)

    print("Fetching cloud users...")
    identities = graph.get_tenant_identities()
    emails = identities["exact_upns"] | set(identities["alias_map"])

    print("\n" + "=" * 50)
    print("CONNECTION SUCCESSFUL!")
    print(f"Found {len(emails)} unique cloud identities (UPNs/Emails/Aliases)")
    print("=" * 50)


if __name__ == "__main__":
    run_smoke_test()
