import secrets
import string
import subprocess
import sys
import time
import webbrowser
import msal
import requests

# Official Client ID for Microsoft Graph Command Line Tools (native Microsoft public client)
CLIENT_ID = "14d82eec-204b-4c2f-b7e8-296a70dab67e"
GRAPH_ENDPOINT = "https://graph.microsoft.com/v1.0"
SCOPES = ["https://graph.microsoft.com/User.ReadWrite.All"]
TIMEOUT = 30  # Seconds to wait on a dead connection before giving up


def make_temp_password(length: int = 16) -> str:
    """Makes a random password with upper case, lower case and a number."""
    letters = string.ascii_letters + string.digits
    while True:
        password = "".join(secrets.choice(letters) for _ in range(length))
        if (
            any(c.isupper() for c in password)
            and any(c.islower() for c in password)
            and any(c.isdigit() for c in password)
        ):
            return password


class MSGraphService:
    def __init__(self, tenant_id: str):
        # If user entered an email like admin@domain.com, grab just the domain
        if "@" in tenant_id:
            tenant_id = tenant_id.split("@")[1]

        self.tenant_id = tenant_id
        self.token = self._authenticate()

    def _open_private_browser(self, url: str):
        """Opens a private Edge window on Windows, or the default browser elsewhere."""
        if sys.platform == "win32":
            subprocess.Popen(f'start msedge -inprivate "{url}"', shell=True)
        else:
            webbrowser.open(url)

    def _authenticate(self):
        """Authenticates using interactive Device Code flow."""
        app = msal.PublicClientApplication(
            CLIENT_ID,
            authority=f"https://login.microsoftonline.com/{self.tenant_id}",
        )
        flow = app.initiate_device_flow(scopes=SCOPES)

        # If Microsoft rejects the flow, print the exact reason
        if "user_code" not in flow:
            error_code = flow.get("error", "Unknown")
            error_desc = flow.get("error_description", "No description provided.")
            raise Exception(f"Device flow failed [{error_code}]: {error_desc}")

        print("\n" + "=" * 60)
        print(f"Enter this code: {flow['user_code']}")
        print("=" * 60)

        # Prompt the user
        print(f"Sign in at: {flow['verification_uri']}")
        choice = input("\nOpen that page for you now? (Y/n): ").strip().lower()
        # Pressing Enter counts as yes
        if choice in ("", "y", "yes"):
            self._open_private_browser(flow["verification_uri"])

        # Set strict 2-minute (120 seconds) timeout starting after the user receives the URL
        flow["expires_at"] = time.time() + 120
        print("\nWaiting for you to sign in (times out in 2 minutes)...")

        result = app.acquire_token_by_device_flow(flow)

        if "access_token" in result:
            return result["access_token"]
        elif result.get("error") in ("expired_token", "authorization_pending"):
            raise TimeoutError(
                "Login timed out after 2 minutes. Please run the command again."
            )
        else:
            raise Exception(f"Login failed: {result.get('error_description')}")

    def _headers(self):
        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
        }

    def get_tenant_identities(self) -> dict:
        """Fetches all users from Entra and indexes them for matching.

        Returns:
            exact_upns: set of all lowercased UPNs
            alias_map: dict of { alias_email: owner_upn }
            onmicrosoft_users: dict of { prefix: user_data } for .onmicrosoft.com accounts
        """
        url = f"{GRAPH_ENDPOINT}/users?$select=id,userPrincipalName,mail,proxyAddresses&$top=999"

        exact_upns = set()
        alias_map = {}
        onmicrosoft_users = {}

        while url:
            resp = requests.get(url, headers=self._headers(), timeout=TIMEOUT)
            resp.raise_for_status()
            data = resp.json()

            for user in data.get("value", []):
                # Entra Object ID
                user_id = user.get("id")
                # Sign-in username (UPN)
                upn = (user.get("userPrincipalName") or "").lower()
                # Primary mailbox address
                mail = (user.get("mail") or "").lower()

                if not upn:
                    continue

                exact_upns.add(upn)

                # Primary Mailbox address (if different from UPN)
                if mail and mail != upn:
                    alias_map[mail] = upn

                # Exchange Online Aliases
                for proxy in user.get("proxyAddresses", []):
                    proxy_lower = proxy.lower()
                    if proxy_lower.startswith("smtp:"):
                        alias_email = proxy_lower.split("smtp:")[1].strip()
                        # Don't add their primary UPN as its own alias
                        if alias_email != upn:
                            alias_map[alias_email] = upn

                # Check if this account uses an initial .onmicrosoft.com domain
                domain = upn.split("@")[-1] if "@" in upn else ""
                if domain.endswith(".onmicrosoft.com"):
                    prefix = upn.split("@")[0]
                    onmicrosoft_users[prefix] = {
                        "id": user_id,
                        "current_upn": upn,
                    }

            url = data.get("@odata.nextLink")

        return {
            "exact_upns": exact_upns,
            "alias_map": alias_map,
            "onmicrosoft_users": onmicrosoft_users,
        }

    def update_user_upn(self, user_id_or_upn: str, new_upn: str):
        """Updates an existing account's userPrincipalName (HTTP PATCH)."""
        url = f"{GRAPH_ENDPOINT}/users/{user_id_or_upn}"
        payload = {"userPrincipalName": new_upn}
        resp = requests.patch(url, headers=self._headers(), json=payload, timeout=TIMEOUT)
        # Graph API returns HTTP 204 No Content on successful patch
        if resp.status_code == 204:
            return True, None
        try:
            return False, resp.json()
        except Exception:
            return False, {"error": {"message": resp.text}}

    def create_user(
        self,
        first_name: str,
        last_name: str,
        email: str,
        temp_password: str,
    ):
        """Creates an unlicensed account in Entra ID."""
        url = f"{GRAPH_ENDPOINT}/users"
        payload = {
            "accountEnabled": True,
            "displayName": (f"{first_name} {last_name}".strip() or email.split("@")[0]),
            "mailNickname": email.split("@")[0],
            "userPrincipalName": email,
            "givenName": first_name,
            "surname": last_name,
            "usageLocation": "US",
            "passwordProfile": {
                "forceChangePasswordNextSignIn": True,
                "password": temp_password,
            },
        }
        resp = requests.post(url, headers=self._headers(), json=payload, timeout=TIMEOUT)
        return resp.status_code == 201, resp.json()

    def delete_user(self, user_id_or_upn: str):
        """Deletes a user from Entra ID."""
        url = f"{GRAPH_ENDPOINT}/users/{user_id_or_upn}"
        resp = requests.delete(url, headers=self._headers(), timeout=TIMEOUT)
        return resp.status_code == 204
