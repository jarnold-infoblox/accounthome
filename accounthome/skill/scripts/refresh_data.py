"""Fetch Salesforce data for Account Home and prepare the one-time backup import.

Read-only: this script only runs SELECT queries and searches. It never writes to Salesforce
and never touches the shared squares people type into (those live in the collaboration store).
"""
import asyncio
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

import tool_sdk
from tool_sdk import salesforceactions__search_salesforce_with_soql as soql_tool

APP_DIR = Path(__file__).parent
CONFIG = json.loads((APP_DIR / "rep_config.json").read_text())
YJS_FILE = APP_DIR / f"{APP_DIR.name}.yjs"
IMP = CONFIG.get("import") or {}
BACKUP_FILE = APP_DIR / IMP["backup_file"] if IMP.get("backup_file") else None
IMPORT_ID = IMP.get("import_id") or "start-blank-v1"
IMPORT_STAMP = IMP.get("stamp") or "2026-01-01T00:00:00.000Z"
IMPORT_BY = f"{CONFIG['rep']['name']} (backup import)" if BACKUP_FILE else f"{CONFIG['rep']['name']} (initial setup)"
IMPORT_LABEL = IMP.get("label") or ("Backup import" if BACKUP_FILE else "No backup imported")

REP = CONFIG["rep"]  # name, email, territory, sf_user_id
PLACES = {
    "team_site": CONFIG.get("places", {}).get("team_site", ""),
    "portal_deck": CONFIG.get("places", {}).get("portal_deck", ""),
    "seller_cockpit": "https://seller-cockpit-apis-api.infobloxcloud.com/",
    "salesforce": "https://infobloxinc.lightning.force.com/lightning/page/home",
    "glean_projects": "https://app.glean.com/library/projects",
}

# Accounts confirmed with the rep in Step 1: one Salesforce Account ID per row.
# key, display name, monogram, logo key, Salesforce Account ID, default tier, partners, SharePoint URL, Glean project URL, designation
ACCOUNTS = [(a["key"], a["name"], a.get("mono") or a["name"][:3], a.get("logo", ""), a["id"], int(a.get("tier", 4)),
             list(a.get("partners", [])), a.get("sharepoint", ""), a.get("glean_project", ""), a.get("group", ""))
            for a in CONFIG["accounts"]]
TIERS = {"1": {"label": "TIER 1", "name": "FOCUS", "max": 5}, "2": {"label": "TIER 2", "name": "GROW", "max": 10},
         "3": {"label": "TIER 3", "name": "NEW LOGO", "max": 10}, "4": {"label": "TIER 4", "name": "MAINTAIN", "max": None}}
TEAM = CONFIG["team"]

PARTNERS = {"AZURE": "Microsoft Azure", "AWS": "AWS", "GCP": "Google Cloud", "BT": "BT", "CDW": "CDW", "NTT": "NTT DATA",
            "TRUSTMARQUE": "Trustmarque Ultima", "VIZST": "Vizst Technology", "SOFTCAT": "Softcat", "COMPUTACENTER": "Computacenter",
            "WWT": "WWT", "KHIPU": "Khipu Networks", "HCL": "HCLTech", "KERV": "Kerv", "SYSTAL": "Systal", "ZONES": "Zones"}
PARTNER_MGR = CONFIG.get("partner_managers") or {}
MGR_ORDER = CONFIG.get("manager_order") or (sorted({v for v in PARTNER_MGR.values() if v != "Cloud"}) + ["Cloud", "Other partners"])

PILLARS = [
    {"k": "Optimize", "d": "Network services", "cls": "p1", "uc": [
        ["ma", "M&A and divestitures", "M&A / divest", "", "", "Networking: Mergers & Acquisitions/Divestitures"],
        ["bcdr", "Business continuity and disaster recovery", "BC / DR", "", "", "Networking: Business Continuity & Disaster Recovery"],
        ["vis", "Enterprise-wide visibility and discovery", "Visibility", "", "", "Networking: Enterprise-Wide Visibility & Discovery"],
        ["branch", "Branch modernization", "Branch", "", "", "Networking: Branch Modernization"],
        ["csi", "Critical service independence", "Critical services", "", "", "Networking: Critical Service Independence"]]},
    {"k": "Accelerate", "d": "Hybrid cloud", "cls": "p2", "uc": [
        ["idm", "Identity modernization", "Identity", "", "", "Cloud: Identity Modernization"],
        ["cloud", "Cloud migration and transformation", "Cloud migration", "", "", "Cloud: Cloud Migration / Transformation"],
        ["mco", "Multi-cloud operations", "Multi-cloud ops", "", "", "Cloud: Multi-Cloud Operations"]]},
    {"k": "Protect", "d": "Security", "cls": "p3", "uc": [
        ["ransom", "Threat Defense: preempt ransomware and AI-driven threats", "Threat Defense", "", "", "Security: Preempt Ransomware & Other Advanced Threats"],
        ["ir", "Accelerate incident response", "Incident response", "", "", "Security: Incident Response"],
        ["brand", "Brand and digital risk protection", "Brand risk", "", "", "Security: Brand Protection"],
        ["ase", "Preempt attack surface exploitation", "Attack surface", "", "", "Security: Preempt Attack Surface Exploitation"],
        ["ai", "Secure AI usage", "Secure AI", "", "", "Security: Secure AI Usage"]]},
    {"k": "Kentik", "d": "Network observability", "cls": "p4", "uc": [
        ["netecon", "Optimize network economics", "Network economics",
         "Identify high-cost transit, peering, cloud egress and underused capacity, then build a data-backed case for right-sizing or routing changes.",
         "Connectivity spend, cost per traffic unit and capacity utilization.", None],
        ["appperf", "Improve application performance", "App performance",
         "Pinpoint network paths and bottlenecks that are degrading application experience across hybrid environments.",
         "Latency, packet loss, performance-related incidents and time to isolate the cause.", None]]},
]
UC_IDS = [u[0] for p in PILLARS for u in p["uc"]]
STAGES = ["Not started", "To verify", "Idea", "Qualifying", "Paused", "Lost"]
PRODUCTS = ["Universal DDI", "NIOS DDI", "Threat Defense", "Professional Services", "Other"]

OPP_FIELDS = ("Id, Name, AccountId, StageName, IsClosed, IsWon, CloseDate, ACV__c, B1DDI_ACV__c, B1TD_ACV__c, "
              "Security_ACV__c, Kentik_ACV__c, IQ_ACV__c, Compelling_Project_Driver__c, NextStep, Reseller__c, "
              "Reseller__r.Name, Expansion__c, OwnerId, Owner.Name, LastModifiedDate, LastStageChangeDate, "
              "Days_In_Current_Stage__c")
ACCOUNT_FIELDS = ("Id, Name, OwnerId, Owner.Name, Type, IsCustomerPortal, Products_Sold__c, UDDI_Adoption_Status__c, "
                  "GS_B1DDI_Online_Host_Status__c, GS_B1TD_Traffic_Status__c, NIOS_Active_Subscription__c, "
                  "B1DDI_Active_Subscription__c, B1TD_Active_Subscription__c")


def _unwrap_soql(result):
    """Return the Salesforce query payload ({records, done, nextRecordsUrl}) from a tool result."""
    fp = getattr(result, "file_path", None)
    data = json.load(open(fp)) if fp and os.path.exists(fp) else list(result)
    item = data[0] if isinstance(data, list) else data
    if isinstance(item, str):
        item = json.loads(item)
    resp = item["response"]
    if isinstance(resp, str):
        resp = json.loads(resp)
    return resp["response"] if "response" in resp else resp


async def soql_all(query):
    """Run a read-only SOQL query and follow pagination."""
    payload = _unwrap_soql(await soql_tool(soql_query=query))
    records = list(payload.get("records", []))
    while not payload.get("done", True) and payload.get("nextRecordsUrl"):
        payload = _unwrap_soql(await soql_tool(next_records_url=payload["nextRecordsUrl"]))
        records.extend(payload.get("records", []))
    for r in records:
        r.pop("attributes", None)
    return records


def id_list(ids):
    """Quote clean 18-character IDs for a SOQL IN clause."""
    clean = [i for i in ids if re.fullmatch(r"[A-Za-z0-9]{18}", i)]
    return ",".join("'%s'" % i for i in clean)


def num(v):
    """Coerce a Salesforce number to float, keeping empty as None."""
    return None if v is None else float(v)


async def fetch_accounts():
    """Read account name, owner, Portal flag and installed-product fields for every row."""
    # --- citation_start [sf_accounts] ---
    ids = [a[4] for a in ACCOUNTS]
    rows = await soql_all(f"SELECT {ACCOUNT_FIELDS} FROM Account WHERE Id IN ({id_list(ids)})")
    # --- citation_end [sf_accounts] ---
    return {r["Id"]: r for r in rows}


def installed_products(acc):
    """Summarise which Infoblox products Salesforce records as in use on an account."""
    # --- citation_start [installed_check] ---
    sold = re.findall(r'alt="([^"]+)"', acc.get("Products_Sold__c") or "")
    def subs(field):
        try:
            return int(float(acc.get(field) or 0))
        except ValueError:
            return 0
    uddi = acc.get("UDDI_Adoption_Status__c")
    b1td = acc.get("GS_B1TD_Traffic_Status__c")
    out = {
        "Universal DDI": bool(uddi in ("Adopted", "Churn Risk") or subs("B1DDI_Active_Subscription__c") > 0 or "B1DDI Won" in sold),
        "NIOS DDI": bool(subs("NIOS_Active_Subscription__c") > 0 or "NIOS Won" in sold),
        "Threat Defense": bool(b1td in ("Adopted", "Churn Risk") or subs("B1TD_Active_Subscription__c") > 0 or "B1TD Won" in sold),
    }
    evidence = (f"Products sold: {', '.join(sold) or 'empty'}; UDDI adoption: {uddi or 'empty'}; "
                f"B1DDI adoption: {acc.get('GS_B1DDI_Online_Host_Status__c') or 'empty'}; B1TD adoption: {b1td or 'empty'}; "
                f"active subscriptions NIOS/B1DDI/B1TD: {acc.get('NIOS_Active_Subscription__c') or 'empty'}/"
                f"{acc.get('B1DDI_Active_Subscription__c') or 'empty'}/{acc.get('B1TD_Active_Subscription__c') or 'empty'}")
    # --- citation_end [installed_check] ---
    return out, evidence


def clean_opp(r):
    """Flatten an Opportunity record for the page."""
    return {
        "id": r["Id"], "name": r.get("Name"), "accountId": r.get("AccountId"), "stage": r.get("StageName"),
        "isClosed": bool(r.get("IsClosed")), "isWon": bool(r.get("IsWon")), "closeDate": r.get("CloseDate"),
        "acv": num(r.get("ACV__c")), "b1ddiAcv": num(r.get("B1DDI_ACV__c")), "b1tdAcv": num(r.get("B1TD_ACV__c")),
        "securityAcv": num(r.get("Security_ACV__c")), "kentikAcv": num(r.get("Kentik_ACV__c")), "iqAcv": num(r.get("IQ_ACV__c")),
        "driver": r.get("Compelling_Project_Driver__c"), "nextStep": r.get("NextStep"),
        "resellerId": r.get("Reseller__c"), "reseller": (r.get("Reseller__r") or {}).get("Name"),
        "expansion": r.get("Expansion__c"), "ownerId": r.get("OwnerId"), "owner": (r.get("Owner") or {}).get("Name"),
        "lastModified": r.get("LastModifiedDate"), "lastStageChange": r.get("LastStageChangeDate"),
        "daysInStage": num(r.get("Days_In_Current_Stage__c")),
    }


async def fetch_opportunities():
    """Open opportunities plus those closed in the trailing 12 months on the page's accounts."""
    # --- citation_start [sf_opps] ---
    ids = [a[4] for a in ACCOUNTS]
    rows = await soql_all(
        f"SELECT {OPP_FIELDS} FROM Opportunity WHERE AccountId IN ({id_list(ids)}) "
        f"AND (IsClosed = false OR CloseDate = LAST_N_DAYS:365) ORDER BY CloseDate ASC NULLS LAST")
    # --- citation_end [sf_opps] ---
    return {r["Id"]: clean_opp(r) for r in rows}


def linked_ids_from_shared_state():
    """Collect opportunity IDs that squares link to, from the shared store snapshot if present."""
    ids = set()
    if not YJS_FILE.exists():
        return ids, False
    try:
        from pycrdt import Doc, Map
        doc = Doc()
        squares = doc.get("squares", type=Map)
        doc.apply_update(YJS_FILE.read_bytes())
        for _, sq in squares.items():
            try:
                for o in json.loads((sq.get("opps") if hasattr(sq, "get") else None) or "[]"):
                    ids.add(o["id"])
            except (ValueError, TypeError, KeyError):
                continue
        return ids, True
    except Exception:
        return ids, False


async def resolve_linked(linked, opps):
    """Check that every linked opportunity ID exists in Salesforce; fetch ones outside the main query."""
    # --- citation_start [linked_resolution] ---
    missing = sorted(i for i in linked if i not in opps)
    found = {}
    if missing:
        rows = await soql_all(f"SELECT {OPP_FIELDS} FROM Opportunity WHERE Id IN ({id_list(missing)})")
        found = {r["Id"]: clean_opp(r) for r in rows}
    unresolved = sorted(i for i in missing if i not in found)
    # --- citation_end [linked_resolution] ---
    return found, unresolved


async def check_picklist():
    """Confirm each mapped use-case value still exists on Opportunity.Compelling_Project_Driver__c."""
    # --- citation_start [picklist_check] ---
    res = await tool_sdk.salesforce_context_selector(objects="Opportunity", part="schema", schema_query="Solutions")
    text = open(res.file_path).read() if getattr(res, "file_path", None) else str(res)
    text = text.replace('\\"', '"').replace("\\u0026", "&")
    m = re.search(r'"name": "Compelling_Project_Driver__c".*?"picklistValuesList": (\[.*?\])', text)
    values = json.loads(m.group(1)) if m else []
    mapped = {u[0]: u[5] for p in PILLARS for u in p["uc"]}
    status = {k: ("no Salesforce value" if v is None else ("ok" if v in values else "missing from picklist")) for k, v in mapped.items()}
    # --- citation_end [picklist_check] ---
    return {"values": values, "status": status, "checked": bool(values)}


async def onboarding_state(sfid):
    """Look up the account's Portal onboarding record (SharePoint onboarding list) by Account ID."""
    res = await tool_sdk.glean_search(query=sfid, app="o365sharepoint", num_results=5)
    data = json.load(open(res.file_path)) if getattr(res, "file_path", None) else list(res)
    item = data[0] if isinstance(data, list) else data
    if isinstance(item, str):
        item = json.loads(item)
    for doc in item.get("documents", []):
        sn = " | ".join(doc.get("snippets") or [])
        if "listform" in (doc.get("url") or "") and f"AccountID: {sfid}" in sn:
            def g(k):
                mm = re.search(re.escape(k) + r": ([^|]*)", sn)
                return mm.group(1).strip() if mm else None
            return {"status": "ok", "state": g("State"), "launchpad": g("Launchpad Activation"), "url": doc.get("url")}
    return {"status": "not_found"}


async def fetch_onboarding():
    """Portal onboarding state for each account; failures are shown on the page, not hidden."""
    # --- citation_start [onboarding] ---
    results = await asyncio.gather(*[onboarding_state(a[4]) for a in ACCOUNTS], return_exceptions=True)
    out = {}
    for a, r in zip(ACCOUNTS, results):
        out[a[4]] = {"status": "unavailable", "error": str(r)[:200]} if isinstance(r, Exception) else r
    # --- citation_end [onboarding] ---
    return out


# ---------- one-time import of the local backup ----------
OPP_RE = re.compile(r"/Opportunity/([A-Za-z0-9]{15,18})")
QUOTE_PARENT = IMP.get("quote_parent") or {}  # Quote ID -> the opportunity the rep chose to link instead
PRIMARY_CHOICE = {k: tuple(v) for k, v in (IMP.get("primary_choice") or {}).items()}  # opportunity -> [account key, use case]
STAGE_OK = set(STAGES) - {"Not started"}
BAD_WHO = {"", "tbc", "unknown", "??", "?"}


def build_import(opps_known):
    """Map the local backup onto Account ID|use-case keys and produce the import report."""
    # --- citation_start [import_report] ---
    backup = json.loads(BACKUP_FILE.read_text()) if BACKUP_FILE and BACKUP_FILE.exists() else {"uc": {}}
    key_map = IMP.get("key_map") or {}  # old local key -> account key, when they differ
    key_to_id = {a[0]: a[4] for a in ACCOUNTS}
    squares, report = {}, {"records_read": 0, "imported": 0, "empty": 0, "links_converted": [], "links_rejected": [],
                           "no_fit": [], "in_use": [], "in_use_no_product": [], "stakeholder_warnings": [],
                           "stage_converted": [], "unknown_accounts": [], "primary": []}
    for acct_key, ucs in backup.get("uc", {}).items():
        sfid = key_to_id.get(key_map.get(acct_key, acct_key))
        if not sfid:
            report["unknown_accounts"].append(acct_key)
            continue
        for uc, v in ucs.items():
            report["records_read"] += 1
            if uc not in UC_IDS:
                continue
            label = f"{acct_key}|{uc}"
            has = any(str(v.get(k) or "").strip() for k in ("proj", "next", "notes", "who", "opp", "stage", "rag"))
            if not has:
                report["empty"] += 1
                continue
            stage_raw = (v.get("stage") or "").strip()
            proj_raw = (v.get("proj") or "").strip()
            products, in_use, notes = [], False, (v.get("notes") or "").strip()
            if "✅" in stage_raw or "✅" in proj_raw:
                in_use = True
                if "UDDI" in stage_raw:
                    products.append("Universal DDI")
                if "NIOS" in stage_raw:
                    products.append("NIOS DDI")
                if re.search(r"✅\s*PS\b", proj_raw):
                    products.append("Professional Services")
                proj_raw = re.sub(r"✅\s*(PS\b)?", "", proj_raw).strip()
                report["in_use"].append({"square": label, "from": (v.get("stage") or "") + " / " + (v.get("proj") or ""), "products": products})
                if not [p for p in products if p != "Professional Services"]:
                    report["in_use_no_product"].append(label)
            stage = stage_raw if stage_raw in STAGE_OK else ""
            if stage_raw and "✅" not in stage_raw and stage_raw not in STAGE_OK:
                report["stage_converted"].append({"square": label, "from": stage_raw, "to": "Salesforce stage of the linked opportunity"})
            opps = []
            link = (v.get("opp") or "").strip()
            if link:
                m = OPP_RE.search(link)
                q = re.search(r"/Quote/([A-Za-z0-9]{15,18})", link)
                if m:
                    opps.append({"id": m.group(1), "primary": False})
                    report["links_converted"].append({"square": label, "to": m.group(1)})
                elif q:
                    parent = QUOTE_PARENT.get(q.group(1))
                    report["links_rejected"].append({"square": label, "link": q.group(1), "reason": "Quote, not an opportunity",
                                                     "replaced_with": parent})
                    if parent:
                        opps.append({"id": parent, "primary": False})
                else:
                    report["links_rejected"].append({"square": label, "link": link, "reason": "Not a Salesforce opportunity link", "replaced_with": None})
            who = (v.get("who") or "").strip()
            fit = v.get("rag") or ""
            if not fit:
                report["no_fit"].append(label)
            if stage == "Qualifying" or opps:
                if who.lower() in BAD_WHO:
                    report["stakeholder_warnings"].append({"square": label, "value": who or "blank"})
            squares[f"{sfid}|{uc}"] = {
                "proj": proj_raw[:40], "fit": fit, "stage": stage, "stageChangedAt": IMPORT_STAMP if stage else "",
                "inUse": in_use, "products": json.dumps(products), "who": who, "nextAction": (v.get("next") or "").strip(),
                "nextOwner": "", "nextDue": "", "notes": notes, "partner": "", "opps": json.dumps(opps),
                "updatedBy": IMPORT_BY, "updatedById": "import", "updatedAt": IMPORT_STAMP,
            }
            report["imported"] += 1
    # Mark one primary square per opportunity: the agreed choice, else the first square in grid order.
    first = {}
    order = [f"{a[4]}|{u}" for a in ACCOUNTS for u in UC_IDS]
    for key in order:
        for o in json.loads(squares.get(key, {}).get("opps", "[]")):
            first.setdefault(o["id"], key)
    for oid, key in first.items():
        choice = PRIMARY_CHOICE.get(oid)
        ck = f"{key_to_id.get(choice[0], '')}|{choice[1]}" if choice else None
        if ck in squares and any(o["id"] == oid for o in json.loads(squares[ck]["opps"])):
            key = ck  # the agreed primary square, only if it actually links this opportunity
        lst = json.loads(squares[key]["opps"])
        for o in lst:
            if o["id"] == oid:
                o["primary"] = True
        squares[key]["opps"] = json.dumps(lst)
        report["primary"].append({"opp": oid, "square": key, "name": (opps_known.get(oid) or {}).get("name")})
    report["opp_ids_checked"] = sorted(first)
    report["opp_ids_unresolved"] = sorted(i for i in first if i not in opps_known)
    # --- citation_end [import_report] ---
    accounts = {a[4]: {"tier": str(a[5]), "group": a[9], "partners": json.dumps(a[6]), "sp": a[7], "gl": a[8],
                       "deck": "", "updatedBy": IMPORT_BY, "updatedAt": IMPORT_STAMP} for a in ACCOUNTS}
    report["label"] = IMPORT_LABEL
    report["has_backup"] = bool(BACKUP_FILE and BACKUP_FILE.exists())
    return {"importId": IMPORT_ID, "squares": squares, "accounts": accounts,
            "settings": {"portalDeck": PLACES["portal_deck"], "teamSite": PLACES["team_site"]}}, report


async def main():
    now = datetime.now(timezone.utc)
    accts, opps = await asyncio.gather(fetch_accounts(), fetch_opportunities())
    missing_accounts = [a[4] for a in ACCOUNTS if a[4] not in accts]
    if missing_accounts:
        raise RuntimeError(f"Accounts not returned by Salesforce: {missing_accounts}")
    errors = []
    try:
        picklist = await check_picklist()
    except Exception as e:  # schema read is informational; show the failure on the page
        picklist = {"values": [], "status": {}, "checked": False}
        errors.append({"source": "Use-case picklist check", "message": str(e)[:200]})
    onboarding = await fetch_onboarding()

    seed, report = build_import(opps)
    linked, from_store = linked_ids_from_shared_state()
    linked |= set(report["opp_ids_checked"])
    extra, unresolved = await resolve_linked(linked, opps)
    for k, v in extra.items():
        v["outsideQuery"] = True
    opps.update(extra)
    report["opp_ids_unresolved"] = sorted(i for i in report["opp_ids_checked"] if i not in opps)

    accounts_out = []
    for key, name, mono, logo, sfid, tier, partners, sp_url, gl_url, group in ACCOUNTS:
        a = accts[sfid]
        inst, evidence = installed_products(a)
        accounts_out.append({
            "key": key, "id": sfid, "name": name, "mono": mono, "logo": logo, "sfName": a.get("Name"),
            "ownerId": a.get("OwnerId"), "owner": (a.get("Owner") or {}).get("Name"), "type": a.get("Type"),
            "portal": bool(a.get("IsCustomerPortal")), "onboarding": onboarding.get(sfid, {"status": "unavailable"}),
            "installed": inst, "installedEvidence": evidence,
            "ownedByRep": a.get("OwnerId") == REP.get("sf_user_id"),
        })

    data = {
        "metadata": {"title": "Account Home", "rep": REP["name"], "territory": REP["territory"], "import_label": IMPORT_LABEL,
                     "sf_as_of": now.isoformat(), "generated_at": now.isoformat(), "app_dir": str(APP_DIR)},
        "config": {"pillars": PILLARS, "stages": STAGES, "products": PRODUCTS, "team": TEAM, "tiers": TIERS,
                   "partners": PARTNERS, "partnerMgr": PARTNER_MGR, "mgrOrder": MGR_ORDER, "places": PLACES},
        "accounts": accounts_out,
        "opps": opps,
        "linked_check": {"checked": sorted(linked), "unresolved": unresolved, "from_shared_store": from_store},
        "picklist": picklist,
        "seed": seed,
        "import_report": report,
        "errors": errors,
        "_artifact_refresh": {"completed_at_utc": datetime.now(timezone.utc).isoformat(timespec="microseconds")},
    }
    tmp = APP_DIR / "data.json.tmp"
    tmp.write_text(json.dumps(data, ensure_ascii=False))
    os.replace(tmp, APP_DIR / "data.json")
    print(json.dumps({"ok": True, "accounts": len(accounts_out), "opps": len(opps), "unresolved": unresolved,
                      "imported": report["imported"], "errors": errors}))


if __name__ == "__main__":
    asyncio.run(main())