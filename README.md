# CSV to Entra ID Users

**Turns a spreadsheet of new people into Entra ID accounts, without clicking through the admin center for each one.** It checks who already has an account first, nothing changes until I say yes, and I can undo the whole run at the end.

<a href="https://www.linkedin.com/in/patrickbobbitt"><img src="https://raw.githubusercontent.com/pbobbitt/pbobbitt/main/assets/badges/linkedin-profile.png" height="20" alt="LinkedIn"></a> <a href="mailto:patrickbobbitt.tech+github@gmail.com"><img src="https://raw.githubusercontent.com/pbobbitt/pbobbitt/main/assets/badges/email.png" height="20" alt="Email"></a> <a href="https://www.credly.com/users/patrick-bobbitt"><img src="https://raw.githubusercontent.com/pbobbitt/pbobbitt/main/assets/badges/top-certs.png" height="20" alt="My top certifications"></a>

<p align="center"><img src="assets/demo.gif" width="100%" alt="Azure shows that Jace and Liliana have accounts and Chandra and Gideon don't. The script checks all four from a CSV. It skips Jace, who already has an account, and skips Liliana, whose address is an alias. It creates Chandra and Gideon, who then show up in Azure. After the undo, both are gone and Jace is still there."></p>

<p align="center"><i>A real run on my test tenant: one person already there, one found by an alias, and two created, then removed.</i></p>

<p align="center">
<img src="https://raw.githubusercontent.com/pbobbitt/pbobbitt/main/assets/badges/python.png" height="20" alt="Python">
<img src="https://raw.githubusercontent.com/pbobbitt/pbobbitt/main/assets/badges/microsoft-graph.png" height="20" alt="Microsoft Graph">
<img src="https://raw.githubusercontent.com/pbobbitt/pbobbitt/main/assets/badges/entra-id.png" height="20" alt="Entra ID">
</p>

## I kept typing the same thing

I often get a list of new people to add to Microsoft 365, and adding them by hand means filling in the same form over and over. Nobody assigned this. I saw a common task and wondered if I could automate it.

PowerShell would have worked just as well. I had just learned Python and read *Automate the Boring Stuff with Python*, and I was hungry to use it on something real.

## It looks before it creates

The script signs in, reads every account in the tenant, and sorts each person on the list into one of four groups.

<p align="center"><img src="assets/flowchart.png" width="90%" alt="Flow chart. For each person in the CSV, the script checks if the email already exists on the tenant, then if it is an alias, then if the person is still on the starter address (@onmicrosoft). The first two are skipped, the third gets an offer to rename it to the company's domain, and anyone left gets an offer to create an account. It prints a report, asks before renaming and again before creating, then asks whether to keep the changes. No removes the new accounts and puts the old names back."></p>

Then it prints a report. This one uses made-up people:

```text
1. Primary UPN Matches (Skipped): 1
      • Jace Beleren <jace.beleren@example.com>

2. [1] found in aliases already (Skipped):
      • lili.vess@example.com  -->  (Owned by: liliana.vess@example.com)

3. Matches .onmicrosoft.com accounts (Proposed UPN Rename): 1
      • Current:  chandra.nalaar@contoso.onmicrosoft.com
        Proposed: chandra.nalaar@example.com

4. Missing from M365 (To Create): 1
      • Gideon Jura <gideon.jura@example.com>
```

It asks before it renames anyone, and asks again before it creates anyone. At the end I can keep the changes or undo everything from that run.

## The hard part was aliases

One person can have several email addresses. If the list has `lili.vess@` but Liliana signs in as `liliana.vess@`, a simple comparison says Liliana is missing and tries to make a second account.

My first versions did check for other addresses, but in the wrong place. I was reading a field called `otherMails`, which holds extra contact addresses. The aliases on a Microsoft 365 mailbox are in `proxyAddresses`. Now the script reads that one and remembers who owns each alias, so the report can say whose account it is.

## There's no saved password to leak

* **Signing in:** the script shows a code, and I enter it on Microsoft's own sign-in page. My password and MFA never go through the script.
* **New accounts:** each one gets its own random temporary password, shown once, and has to change it at first sign-in.
* **Real lists stay private:** Git ignores every CSV except the made-up samples.

## What it doesn't do

| What I chose | Why | What I give up |
|---|---|---|
| Accounts are created without a license | They can be set up before licenses are bought | Someone still has to assign a license before the person gets email |
| It asks before making changes | I'd rather read the report than fix a mistake | It can't run on its own on a schedule |
| Passwords are shown on screen | There's no password file left behind | I have to copy them before closing the window |

## Try it

Use a test tenant first. You need Python and an admin account that can create users.

<details><summary><picture><img src="assets/plus.png" height="18" align="absmiddle" alt=""></picture> <b>Run it</b></summary>

On Windows, in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

On Linux or Mac:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

It asks for your tenant's domain and the path to your CSV. Start with `sample_users.csv`, and change `example.com` to a domain your tenant owns.

The CSV needs these three columns, which match a Google Workspace user export:

```text
First Name [Required],Last Name [Required],Email Address [Required]
```

</details>

<details><summary><picture><img src="assets/plus.png" height="18" align="absmiddle" alt=""></picture> <b>Where everything lives</b></summary>

| File | What it does |
|---|---|
| `main.py` | Asks the questions, prints the report, and handles the undo |
| `csv_handler.py` | Reads and cleans up the CSV |
| `matching.py` | Sorts each person into one of the four groups |
| `graph_service.py` | Signs in and talks to Microsoft Graph |
| `tests/` | Tests that run without signing in |
| `live_tests/` | Two small checks against a real test tenant |

</details>

<details><summary><picture><img src="assets/plus.png" height="18" align="absmiddle" alt=""></picture> <b>Run the tests</b></summary>

```bash
python -m unittest discover -s tests
```

They cover messy CSV files, all four groups, and a connection that drops partway through a run or its undo. None of them touch a real tenant.

</details>

## Let's connect

I'm always happy to talk about cloud, networking or homelabs.

<a href="https://www.linkedin.com/in/patrickbobbitt"><img src="https://raw.githubusercontent.com/pbobbitt/pbobbitt/main/assets/badges/linkedin-profile.png" height="20" alt="LinkedIn"></a> <a href="mailto:patrickbobbitt.tech+github@gmail.com"><img src="https://raw.githubusercontent.com/pbobbitt/pbobbitt/main/assets/badges/email.png" height="20" alt="Email"></a>
