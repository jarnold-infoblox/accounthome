# Account Home

Internal Infoblox tool. Keep this repository private and never commit Salesforce or customer data.

Account Home is a shared, refreshable Glean page for a sales rep and their account team. It shows every account the rep manages as a row of 15 use-case squares, ordered by tier, with Salesforce opportunity stage, ACV and close date pulled onto the squares that have a linked opportunity. The team uses it to see where each account could expand, what stage each idea is at, and who owns the next step.

## Status

* Version: pilot build 0.1, 19 December 2026
* Live for one rep (UK&I 3): 18 accounts, 91 squares imported from the earlier local version, Salesforce refresh working
* Account Home Builder skill: built and tested, not yet shared with other reps
* Planned pilot: all UK&I reps, each with their own page, until mid-February 2027. Results go to the Seller Cockpit team as the case for a shared Expansion tab
* Not yet done: a live test of two people editing at once in Glean (the automated checks run outside a browser)

## What the page does

Grid
* Accounts in four tiers: Tier 1 FOCUS (up to 5), Tier 2 GROW (up to 10), Tier 3 NEW LOGO (up to 10) and Tier 4 MAINTAIN. Each tier expands and collapses, and accounts can carry a designation within a tier, such as Healthcare or Councils
* Each account row links to its Salesforce account, SharePoint site and Glean project when they exist, shows its partners, and flags Portal accounts with a link to the Portal deck
* Squares are coloured by fit: Strong (green), Possible (amber), Not now (red) or not assessed (grey). A blue bar marks a linked opportunity; a thick bar means its ACV counts on that square
* Tier headers show squares assessed, Strong, Possible and pipeline ACV
* The page fills the Glean panel, starts in dark mode with a light mode switch, and prints to one A4 landscape page

Square side panel
* Takes 75% of the screen and has the same layout for every square, with Previous and Next always in the same place (Alt plus arrow keys also work)
* Fields: project name (40 characters at most), fit, ✅ already in use with the Infoblox product, stage before an opportunity exists (Not started, To verify, Idea, Qualifying, Paused, Lost), customer stakeholder, next step (action, owner, due date), partner involved and notes
* Warnings: a stakeholder that is blank, TBC, unknown or ?? once a square reaches Qualifying; an overdue next step; a next step with no owner or date; a ✅ product that Salesforce does not show as installed
* Shows "Last updated by" and "Last updated at" for every square

Opportunities
* Link opportunities by picking from the account's open opportunities or pasting a Salesforce link or ID. Only Opportunity IDs (006…) are accepted; Quotes (0Q0…) and other records are rejected, and 15-character IDs are converted to 18 characters
* A square can link several opportunities with one primary. An opportunity can sit on several squares but has only one primary square, which is the only place its ACV counts; the others show it as influenced
* Once a square has a primary opportunity, its Salesforce stage, ACV, close date and next step show read only and the pre-opportunity stage is switched off

Views and reports
* Filters by tier, pillar, partner manager and partner
* Quick filters: Strong with no opportunity, Next step overdue, No stakeholder, Not updated in 30 days, Opportunity does not match square
* Unmatched opportunities: open opportunities on the rep's accounts that no square links to, with a suggested square from the Salesforce Solutions field and one-click linking
* Patch health (manager panel): squares assessed, Strong with no opportunity, Idea or Qualifying for over 30 days, open squares with no stakeholder, next steps missing an owner or date, overdue next steps, partner coverage, and pipeline ACV by tier and pillar, each with a note on how it is counted
* Import report: what the one-time import brought across, what it rejected, and what still needs the rep's input
* Exports: JSON backup, Markdown backup, CSV with one row per square, and Print A4

## How it works

* The page is a Glean HTML artifact. The rep who builds it owns it, and shares it from Glean: edit access for the account team, view access for managers and partner managers
* Typed content lives in Glean's shared collaboration store, so edits appear for everyone straight away and survive reloads. Salesforce data lives separately and is replaced on each refresh, so a refresh never changes what people typed
* Owner and editors can edit; viewers and anyone whose role is unknown can only read. This is page behaviour, not a security control
* Salesforce is read only. The refresh runs on demand with the page owner's access and only runs SELECT queries
* Anyone the page is shared with sees its Salesforce figures, even without Salesforce access of their own

### Shared state

| Store | Key | Fields |
|---|---|---|
| squares | `SalesforceAccountID\|useCase`, for example `001XXXXXXXXXXXXXXX\|vis` | proj, fit, stage, stageChangedAt, inUse, products, who, nextAction, nextOwner, nextDue, partner, notes, opps (Opportunity IDs with a primary flag), updatedBy, updatedById, updatedAt |
| accounts | Salesforce Account ID | tier, group, partners, sp (SharePoint), gl (Glean project), deck (Portal deck override), updatedBy, updatedAt |
| settings | name | portalDeck, teamSite |
| meta | name | schemaVersion, importId, importedAt, importedBy |

Keep these store names and keys when changing the page, or the team's squares will not carry over.

### Salesforce fields read

* Opportunity (open, or closed in the last 12 months, on the page's accounts): Id, Name, AccountId, StageName, IsClosed, IsWon, CloseDate, ACV__c, B1DDI_ACV__c, B1TD_ACV__c, Security_ACV__c, Kentik_ACV__c, IQ_ACV__c, Compelling_Project_Driver__c, NextStep, Reseller__c and reseller name, Expansion__c, OwnerId and owner name, LastModifiedDate, LastStageChangeDate, Days_In_Current_Stage__c
* Account: Id, Name, OwnerId and owner name, Type, IsCustomerPortal, Products_Sold__c, UDDI_Adoption_Status__c, GS_B1DDI_Online_Host_Status__c, GS_B1TD_Traffic_Status__c, NIOS_Active_Subscription__c, B1DDI_Active_Subscription__c, B1TD_Active_Subscription__c
* Also read: the Compelling_Project_Driver__c picklist (to confirm the use-case mapping) and the Portal onboarding state from the SharePoint onboarding list

ACV is in US dollars from ACV__c.

### Use cases

| Pillar | Code | Use case | Compelling_Project_Driver__c |
|---|---|---|---|
| Optimize | ma | M&A / divest | Networking: Mergers & Acquisitions/Divestitures |
| Optimize | bcdr | BC / DR | Networking: Business Continuity & Disaster Recovery |
| Optimize | vis | Visibility | Networking: Enterprise-Wide Visibility & Discovery |
| Optimize | branch | Branch | Networking: Branch Modernization |
| Optimize | csi | Critical services | Networking: Critical Service Independence |
| Accelerate | idm | Identity | Cloud: Identity Modernization |
| Accelerate | cloud | Cloud migration | Cloud: Cloud Migration / Transformation |
| Accelerate | mco | Multi-cloud ops | Cloud: Multi-Cloud Operations |
| Protect | ransom | Threat Defense | Security: Preempt Ransomware & Other Advanced Threats |
| Protect | ir | Incident response | Security: Incident Response |
| Protect | brand | Brand risk | Security: Brand Protection |
| Protect | ase | Attack surface | Security: Preempt Attack Surface Exploitation |
| Protect | ai | Secure AI | Security: Secure AI Usage |
| Kentik | netecon | Network economics | No Salesforce value yet |
| Kentik | appperf | App performance | No Salesforce value yet |

## Repository layout

| Path | Purpose |
|---|---|
| `skill/SKILL.md` | Instructions the Glean agent follows to build a rep's page |
| `skill/assets/template.html.tmpl` | Page template: design, script and styles |
| `skill/scripts/check_accounts.py` | Resolves the rep and their accounts in Salesforce and finds existing SharePoint sites and Glean projects |
| `skill/scripts/extract_local.js` | Reads an old local Account Home.html and backup into a draft account list |
| `skill/scripts/setup_app.py` | Builds the page from a confirmed settings file and imports a backup once |
| `skill/scripts/refresh_data.py` | Read-only Salesforce refresh, copied into each page |
| `skill/scripts/verify_shared.py` | Checks concurrent edits, reload, refresh safety and linked opportunity IDs |
| `skill/scripts/verify.js` | Checks the page script as offline, owner, editor, viewer and unknown role |
| `skill/references/rep_config.md` | Settings file format |
| `examples/rep_config.example.json` | Blank example settings file |

The scripts run inside the Glean agent sandbox, which provides `tool_sdk` (Salesforce and Glean search), `pycrdt` and Node.js. They do not run on a laptop as they stand.

## Building a page for a rep

1. Add the `skill/` folder to Glean as a skill, or use the shared Account Home Builder skill
2. The rep runs it from their own Glean account, so they own the page and its refresh uses their Salesforce access. The skill stops if someone tries to build a page for another person
3. The rep gives their name, Salesforce email, territory, accounts, tiers, partners and account team, plus their old local Account Home.html and backup if they have one
4. The skill checks every account in Salesforce, finds SharePoint sites and Glean projects that exist, and waits for the rep to confirm a summary table
5. It builds the page, imports the backup once, runs the checks, names the page "REP NAME | Account Home" and lists what still needs input
6. The rep shares the page from Glean

Importing an old backup
* Squares move to `AccountID|useCase` keys; opportunity links become Opportunity IDs
* Old ✅ UDDI and ✅ NIOS stages become ✅ already in use with Universal DDI or NIOS DDI; ✅ PS adds Professional Services
* Old Proposal and Opportunity created stages give way to the linked opportunity's Salesforce stage
* Quote links are rejected, or replaced by the opportunity the rep chooses

## Testing

Run after every build or change:
* `python3 skill/scripts/verify_shared.py --app-dir <page folder>`
* `node skill/scripts/verify.js <page folder>`

Together they check 14 things: two editors at once keep both edits, a reload keeps every change, a refresh runs and leaves typed squares untouched, linked opportunity IDs resolve, offline is read only, edits are stamped with who and when, opportunity link rules, one primary square per opportunity, Previous and Next, panels and exports, viewer and unknown role cannot edit, and the import runs once for an owner or editor and never for a viewer.

All 14 pass on the live pilot page, on a rebuild of it from a settings file (identical squares to the live page), and on a blank page with no backup. They run in Node.js with a stand-in for Glean's collaboration layer, plus real merge tests with pycrdt, so they do not replace a live two-person test in Glean.

## Data rules

* Never commit Salesforce data, rep settings files, backups, shared-state files or rendered pages. `.gitignore` blocks them; run `git status` before every commit
* Never commit credentials or tokens
* Customer logos are not stored here; accounts show initials. Partner icons and the Infoblox Alliance No.1 font are embedded in the template for internal use; check licensing with brand@infoblox.com before sharing outside Infoblox

## Known limits

* Each page shows Salesforce as its owner sees it. A manager covering several reps needs access to each rep's page
* No write-back: fields such as Compelling_Project_Driver__c still have to be updated in Salesforce
* One Salesforce Account ID per row; brands spread over several Salesforce accounts need the rep to pick one
* Network economics and App performance have no Salesforce value, so their opportunities cannot be tagged in Salesforce
* Some reps have more than one active Salesforce user on the same email; the account check picks the one that owns accounts and says so
* The page can record fit and stage, but the team still has to agree what the words mean
* Pilot tool, not a supported IT system. Keep a weekly JSON export

## Open questions for Sales Ops

* Where shared data lives, and who can see or edit each square
* Whether accounts, tiers and partner mappings come from Salesforce or each rep
* Whether the use-case list is fixed for everyone or set by region or segment
* Which fields are read from Salesforce and which, if any, are written back
* How fit and stage definitions are agreed and enforced
* Opportunity creation criteria, existing use-case or product taxonomy on opportunities, ACV split for multi-use-case deals, whether a Salesforce read integration is allowed and who maintains it, and who owns data quality across both systems

## Owner

Jez Arnold (jarnold@infoblox.com), Senior Enterprise Account Executive, EMEA UK&I.
