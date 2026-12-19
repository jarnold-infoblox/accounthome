---
name: Account Home Builder
description: Builds a sales rep's own shared, refreshable Account Home page in Glean (tiered account grid of 15 use-case squares with Salesforce opportunity stage, ACV and close date, Patch health, Unmatched opportunities and exports), owned by that rep, with their account team as editors or viewers. Use when an Infoblox rep asks to set up, copy, rebuild or migrate their Account Home, Expansion Opportunity grid or seller cockpit page, including importing a local Account Home.html backup.
---

# Account Home Builder

Builds the same Account Home that Jez Arnold piloted for UK&I 3, but for the rep running this chat. Salesforce is read only throughout: never create, update or delete Salesforce records. Never guess a link, ID, field value, stakeholder or amount; show it as missing and say so.

## 0. Check who is running it (stop if it is not the rep)
The page belongs to whoever builds it, and its Salesforce refresh runs with that person's access. So the rep must run this skill from their own Glean account. If the user is building a page for someone else, stop and explain: the page would be owned by the user, show the user's Salesforce view, and the rep could not manage sharing. Offer to draft a short message asking the rep to run the skill themselves.

## 1. Collect the details (one message)
Ask only for what is missing, in this shape:
- Name, Salesforce login email, territory (for example "UK&I 3"), SharePoint team site link, Portal deck link (or "add later").
- Accounts: exact Salesforce account name or 18-character ID, and partners for each, or "use every account I own".
- Tiers: Tier 1 FOCUS (up to 5), Tier 2 GROW (up to 10), Tier 3 NEW LOGO (up to 10); everything else is Tier 4 MAINTAIN. Optional designations within a tier (for example Healthcare, Councils).
- Account team: name, role, and edit or view for each person. Resolve each name with employee_search; ask if ambiguous.
- Partner managers: in UK&I the pilot used Kelly-Louise Viollet (BT, CDW, NTT, Trustmarque, Vizst) and Amelia Hicks (Softcat, Computacenter, WWT, Khipu). Confirm these for the rep's patch.
- Their old local Account Home.html and backup JSON, if they used the local version.

If they attached the local file, run `node scripts/extract_local.js "<html>" "<backup.json>"` to draft the account list, tiers, partners and links. Treat its output as a draft to check, not as fact.

## 2. Check accounts and links, then wait for confirmation
Run `python3 scripts/check_accounts.py --rep-email <email> --accounts <file>` (a JSON list of `{"key": "...", "sf": "<ID or exact name>"}`), or `--owned` to list every account the rep owns. It resolves the rep's Salesforce user (pass `--sf-user-id` if several users share the email), each Account ID and owner, the Salesforce Portal flag (`IsCustomerPortal`), the SharePoint site (`https://infoblox.sharepoint.com/sites/<AccountID>`, only if it exists) and candidate Glean projects the rep owns.

Show one table: account, Account ID, owner, SharePoint, Glean project, partners, Portal (Salesforce vs the rep's list), tier, and anything missing. Flag accounts the rep does not own, names that did not resolve (offer the candidates), brands spread over several Salesforce accounts (the page uses one Account ID per row, so ask which one) and tiers over their cap. Use ask_user_questions for real choices. Do not build until the rep confirms.

If a backup is being imported, also list: Quote links (`0Q0…`; look up each Quote's `OpportunityId` and ask whether to link that opportunity instead), opportunities linked to several squares (ask which square is primary) and old stage labels.

## 3. Build
1. Write the confirmed settings to `/home/user/work/rep_config.json` following [references/rep_config.md](references/rep_config.md).
2. Run `python3 scripts/setup_app.py --config /home/user/work/rep_config.json [--backup <backup.json>]`. It builds the page at `/home/user/output/account_home/`, fetches Salesforce data, imports the backup once into the shared state, and renders it. It refuses to overwrite an existing page that already has shared squares.
3. After the page appears, rename it with `rename_artifact` to `<REP NAME IN CAPITALS> | Account Home`. If the artifact is not found yet, do it on the next turn.

Import rules (already built in): squares are keyed `AccountID|use-case`; old `✅ UDDI` and `✅ NIOS` stages become "already in use" with the product (Universal DDI, NIOS DDI) and `✅ PS` adds Professional Services; `Proposal` and `Opportunity created` give way to the linked opportunity's Salesforce stage; opportunity links are stored as 18-character Opportunity IDs; Quotes are rejected or replaced by the opportunity the rep chose.

## 4. Check before handing over
Run `python3 scripts/verify_shared.py` then `node scripts/verify.js /home/user/output/account_home`. Report every FAIL and fix it before handing over. The checks cover two editors at once, reload, a refresh leaving typed squares untouched, linked IDs resolving, viewer and unknown-role read-only, the one-time import and the exports. Say plainly that they run outside a browser, so the rep's first real check is two people editing at once in Glean.

Then list what still needs the rep's input (the verify output ends with it): missing SharePoint or Glean links, the two Kentik use cases with no Salesforce value, rejected links, ✅ squares Salesforce does not confirm, squares without a named stakeholder, next steps without an owner or date.

## 5. Sharing
The rep is the owner automatically because they built it. For editors, tell the rep to use Glean's Share menu and choose edit access. The sharing tool can only grant view access. For viewers, the rep can share from the Share menu, or you can call `request_share_chat_or_artifact` with role VIEWER once they ask. Remind them that anyone they share with sees the Salesforce figures on the page, even without their own Salesforce access. Viewer and unknown-role read-only is how the page behaves, not a security control.

## Later changes and refreshes
The page is a standard refreshable HTML artifact: follow the artifact_html_sandbox skill's refresh and editing guides. Keep the shared-state roots (`squares`, `accounts`, `settings`, `meta`) and their keys unchanged so the team's squares survive. Ask for one change at a time.
