# Account Home

Internal Infoblox tool. Not for public use. Do not make this repository public.

Account Home is a shared, refreshable page in Glean for a sales rep and their account team. Accounts sit in tiers (FOCUS, GROW, NEW LOGO, MAINTAIN). Each account has 15 use-case squares across four pillars (Optimize, Accelerate, Protect, Kentik). The page shows Salesforce opportunity stage, ACV and close date on each square, and offers Patch health, Unmatched opportunities and JSON, Markdown and CSV exports.

It was piloted for UK&I 3 in December 2026. Each rep builds their own page with the Glean skill in `skill/`, which makes them its owner.

## How it works
* The page is a Glean HTML artifact. Squares are stored in Glean's shared collaboration store, keyed `SalesforceAccountID|useCase`, so edits are live for everyone the page is shared with and survive reloads.
* Owner and editors can edit; viewers and unknown roles can only read (page behaviour, not a security control).
* A refresh reads Salesforce with the page owner's access and never overwrites typed squares. Salesforce is read only: no record is created, updated or deleted.
* Opportunity links are stored as 18-character Opportunity IDs. Each opportunity counts its ACV on one primary square only.

## Repository layout
| Path | Purpose |
|---|---|
| `skill/SKILL.md` | Instructions the Glean agent follows to build a rep's page |
| `skill/assets/template.html.tmpl` | Page template (design, script, styles) |
| `skill/scripts/check_accounts.py` | Step 2: resolves the rep and accounts in Salesforce, finds SharePoint sites and Glean projects |
| `skill/scripts/extract_local.js` | Reads an old local Account Home.html and backup into a draft account list |
| `skill/scripts/setup_app.py` | Builds the page from a confirmed settings file and imports a backup once |
| `skill/scripts/refresh_data.py` | Salesforce refresh copied into each page (read only) |
| `skill/scripts/verify_shared.py`, `skill/scripts/verify.js` | Hand-over checks: concurrent edits, reload, refresh safety, roles, exports |
| `skill/references/rep_config.md` | Settings file format |
| `examples/rep_config.example.json` | Blank example settings file |

## Using it
1. In Glean, create a skill from the `skill/` folder (or use the shared Account Home Builder skill).
2. The rep runs it from their own Glean account and confirms the account table before anything is built.
3. The rep shares the page from Glean: edit access for the account team, view access for managers and partner managers.

The scripts run inside the Glean agent sandbox, which provides `tool_sdk` (Salesforce and Glean search), `pycrdt` and Node.js. They do not run on a laptop as they stand.

## Data rules for this repository
* Never commit Salesforce data, rep settings files, backups, shared-state files or rendered pages. `.gitignore` blocks them; check `git status` before every commit.
* Never commit credentials or tokens.
* Customer logos are not stored here. Partner icons and the Infoblox Alliance No.1 font are embedded in the template for internal use; check licensing with brand@infoblox.com before sharing outside Infoblox.

Owner: Jez Arnold (jarnold@infoblox.com), Senior Enterprise Account Executive, EMEA UK&I. This is a pilot tool, not a supported IT system.
