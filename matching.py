def sort_users(csv_users: list[dict], identities: dict) -> dict:
    """Sorts each person in the CSV into one of four groups."""
    groups = {"exists": [], "alias": [], "rename": [], "create": []}

    for user in csv_users:
        email = user["email"]
        prefix = email.split("@")[0]

        # 1. Someone already signs in with this address
        if email in identities["exact_upns"]:
            groups["exists"].append(user)

        # 2. The address is already an alias on someone's account
        elif email in identities["alias_map"]:
            groups["alias"].append({**user, "owner": identities["alias_map"][email]})

        # 3. Same name before the @, but still on the starter .onmicrosoft.com address
        elif prefix in identities["onmicrosoft_users"]:
            match = identities["onmicrosoft_users"][prefix]
            groups["rename"].append(
                {**user, "id": match["id"], "current_upn": match["current_upn"]}
            )

        # 4. No account yet
        else:
            groups["create"].append(user)

    return groups
