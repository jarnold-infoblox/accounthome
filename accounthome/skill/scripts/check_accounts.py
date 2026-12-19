"""Step 1 check for Account Home: resolve the rep and their accounts in Salesforce and find existing links.

Read-only. Usage:
  python3 check_accounts.py --rep-email someone@infoblox.com --owned            # list every account the rep owns
  python3 check_accounts.py --rep-email someone@infoblox.com --accounts a.json  # a.json: [{"key": "acme", "sf": "<18-char ID or exact account name>"}]
Prints JSON. Never guesses: names that do not match exactly come back as "unresolved" with candidates.
"""
import argparse, asyncio, json, os, re
import tool_sdk
from tool_sdk import salesforceactions__search_salesforce_with_soql as soql_tool


def _payload(res):
    fp = getattr(res, "file_path", None)
    data = json.load(open(fp)) if fp and os.path.exists(fp) else list(res)
    item = data[0] if isinstance(data, list) else data
    return json.loads(item) if isinstance(item, str) else item


async def soql(q):
    item = _payload(await soql_tool(soql_query=q))
    resp = item["response"]; resp = json.loads(resp) if isinstance(resp, str) else resp
    resp = resp.get("response", resp)
    recs = resp.get("records", [])
    while not resp.get("done", True) and resp.get("nextRecordsUrl"):
        item = _payload(await soql_tool(next_records_url=resp["nextRecordsUrl"]))
        resp = item["response"]; resp = json.loads(resp) if isinstance(resp, str) else resp
        resp = resp.get("response", resp); recs += resp.get("records", [])
    for r in recs:
        r.pop("attributes", None)
    return recs


def q(s):
    return s.replace("\\", "\\\\").replace("'", "\\'")


FIELDS = "Id, Name, OwnerId, Owner.Name, Type, IsCustomerPortal"


async def sharepoint_site(acc_id):
    try:
        item = _payload(await tool_sdk.glean_search(query=acc_id, app="o365sharepoint", num_results=8))
        for d in item.get("documents", []):
            if f"/sites/{acc_id}" in (d.get("url") or ""):
                return f"https://infoblox.sharepoint.com/sites/{acc_id}"
        return ""
    except Exception as e:
        return f"check failed: {str(e)[:80]}"


async def glean_projects(rep_name):
    """All Glean projects the rep owns: title -> URL."""
    out, cursor = {}, None
    for _ in range(4):
        kw = dict(query="*", app="collections", owner=rep_name, num_results=50)
        if cursor:
            kw["cursor"] = cursor
        item = _payload(await tool_sdk.glean_search(**kw))
        for d in item.get("documents", []):
            url = d.get("url") or ""
            if "/library/projects/" in url:
                out[(d.get("title") or "").strip()] = url if url.startswith("http") else "https://app.glean.com" + url
        cursor = item.get("cursor")
        if not item.get("has_more_results") or not cursor:
            break
    return out


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rep-email", required=True)
    ap.add_argument("--accounts")
    ap.add_argument("--owned", action="store_true")
    ap.add_argument("--sf-user-id", help="Use this Salesforce user ID when several share the email")
    a = ap.parse_args()
    users = await soql(f"SELECT Id, Name, Email, IsActive FROM User WHERE Email = '{q(a.rep_email)}' AND IsActive = true LIMIT 5")
    note = ""
    if a.sf_user_id:
        users = [u for u in users if u["Id"] == a.sf_user_id]
    if len(users) > 1:
        # Several active users share the email: use the one that owns accounts, and say so.
        ids = ",".join("'%s'" % u["Id"] for u in users)
        counts = {r["OwnerId"]: r["c"] for r in await soql(f"SELECT OwnerId, COUNT(Id) c FROM Account WHERE OwnerId IN ({ids}) GROUP BY OwnerId")}
        owning = [u for u in users if counts.get(u["Id"], 0) > 0]
        if len(owning) == 1:
            note = f"{len(users)} active Salesforce users share this email; using {owning[0]['Id']}, which owns {counts[owning[0]['Id']]} accounts. Others: " + ", ".join(u["Id"] for u in users if u is not owning[0])
            users = owning
    if len(users) != 1:
        print(json.dumps({"error": f"Expected one active Salesforce user for {a.rep_email}, found {len(users)}. Ask the rep which one, then pass --sf-user-id.", "users": users}))
        return
    user = users[0]
    rows, unresolved = [], []
    if a.owned:
        rows = await soql(f"SELECT {FIELDS} FROM Account WHERE OwnerId = '{user['Id']}' ORDER BY Name LIMIT 2000")
        rows = [dict(r, key="") for r in rows]
    else:
        wanted = json.load(open(a.accounts))
        for w in wanted:
            ref = str(w["sf"]).strip()
            if re.fullmatch(r"001[A-Za-z0-9]{12}([A-Za-z0-9]{3})?", ref):
                r = await soql(f"SELECT {FIELDS} FROM Account WHERE Id = '{ref}'")
            else:
                r = await soql(f"SELECT {FIELDS} FROM Account WHERE Name = '{q(ref)}' LIMIT 5")
            if len(r) == 1:
                rows.append(dict(r[0], key=w.get("key", "")))
            else:
                cands = await soql(f"SELECT {FIELDS} FROM Account WHERE Name LIKE '%{q(ref[:40])}%' AND OwnerId = '{user['Id']}' LIMIT 10")
                unresolved.append({"key": w.get("key", ""), "asked_for": ref, "exact_matches": len(r),
                                   "candidates_owned_by_rep": [{"id": c["Id"], "name": c["Name"]} for c in cands]})
    projects = await glean_projects(user["Name"])
    sites = await asyncio.gather(*[sharepoint_site(r["Id"]) for r in rows])
    out = []
    for r, sp in zip(rows, sites):
        nm = r["Name"].lower()
        gl = [{"title": t, "url": u} for t, u in projects.items() if t and (t.lower() in nm or nm.split()[0] in t.lower())]
        out.append({"key": r.get("key", ""), "id": r["Id"], "sf_name": r["Name"], "owner": (r.get("Owner") or {}).get("Name"),
                    "owned_by_rep": r.get("OwnerId") == user["Id"], "type": r.get("Type"), "portal_in_salesforce": bool(r.get("IsCustomerPortal")),
                    "sharepoint_site": sp, "glean_project_candidates": gl})
    print(json.dumps({"rep": {"name": user["Name"], "email": user["Email"], "sf_user_id": user["Id"]}, "note": note,
                      "accounts": out, "unresolved": unresolved, "glean_projects_owned": projects}, indent=1))


asyncio.run(main())
