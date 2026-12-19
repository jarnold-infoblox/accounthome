"""Build a rep's own Account Home page from their confirmed settings file.

Usage: python3 setup_app.py --config rep_config.json [--backup backup.json] [--app-dir /home/user/output/account_home] [--force]
Creates the app folder, fetches Salesforce data (read only), writes the shared starting state and renders the page.
Refuses to overwrite a page that already has shared state unless --force is given.
"""
import argparse, json, shutil, subprocess, sys
from pathlib import Path
from pycrdt import Doc, Map

SKILL = Path(__file__).resolve().parent.parent
HTML_GEN = Path("/home/user/skills/artifact_html_sandbox/html_gen.py")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--backup")
    ap.add_argument("--app-dir", default="/home/user/output/account_home")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    app = Path(a.app_dir)
    yjs = app / f"{app.name}.yjs"
    if yjs.exists() and not a.force:
        sys.exit(f"{yjs} already holds shared squares. Use --force only if the rep agreed to start again.")
    app.mkdir(parents=True, exist_ok=True)
    cfg = json.loads(Path(a.config).read_text())
    for k in ("rep", "accounts", "team"):
        if not cfg.get(k):
            sys.exit(f"Settings file is missing '{k}'.")
    ids = [x["id"] for x in cfg["accounts"]]
    if len(set(ids)) != len(ids) or len({x["key"] for x in cfg["accounts"]}) != len(ids):
        sys.exit("Each account needs a unique key and a unique Salesforce Account ID.")
    if a.backup:
        shutil.copy(a.backup, app / "source_backup.json")
        cfg.setdefault("import", {})["backup_file"] = "source_backup.json"
    (app / "rep_config.json").write_text(json.dumps(cfg, indent=1, ensure_ascii=False))
    shutil.copy(SKILL / "assets" / "template.html.tmpl", app / "template.html.tmpl")
    shutil.copy(SKILL / "scripts" / "refresh_data.py", app / "refresh_data.py")
    r = subprocess.run([sys.executable, str(app / "refresh_data.py")], capture_output=True, text=True)
    print(r.stdout[-2000:])
    if r.returncode:
        sys.exit("Salesforce refresh failed:\n" + r.stderr[-3000:])
    data = json.loads((app / "data.json").read_text())
    seed = data["seed"]
    uc_ids = [u[0] for p in data["config"]["pillars"] for u in p["uc"]]
    doc = Doc()
    sq, ac, st, meta = (doc.get(n, type=Map) for n in ("squares", "accounts", "settings", "meta"))
    with doc.transaction():
        for acc in data["accounts"]:
            for u in uc_ids:
                k = f"{acc['id']}|{u}"
                sq[k] = Map(dict(seed["squares"].get(k, {})))
        for aid, v in seed["accounts"].items():
            ac[aid] = Map(dict(v))
        for k, v in seed["settings"].items():
            st[k] = v or ""
        meta["schemaVersion"] = "1"; meta["importId"] = seed["importId"]
        meta["importedAt"] = data["metadata"]["generated_at"]; meta["importedBy"] = f"{cfg['rep']['name']} (initial build)"
    yjs.write_bytes(doc.get_update())
    (app / f"{app.name}.data_fetch_summary").write_text(
        f"Shows {cfg['rep']['name']}'s {cfg['rep'].get('territory', '')} accounts with opportunity stage, ACV, close date, Portal status and "
        f"installed products read from Salesforce, plus Portal onboarding state from SharePoint, all fetched with {cfg['rep']['name']}'s access. "
        "The squares, tiers and next steps are typed in by the account team and shared on the page; nothing is written back to Salesforce.")
    r = subprocess.run([sys.executable, str(HTML_GEN), str(app)], capture_output=True, text=True)
    if r.returncode:
        sys.exit("Render failed:\n" + r.stderr[-2000:])
    rep = data["import_report"]
    print(json.dumps({"ok": True, "page": str(app / f"{app.name}.html"), "accounts": len(data["accounts"]), "opportunities": len(data["opps"]),
                      "squares_imported": rep.get("imported", 0), "links_rejected": len(rep.get("links_rejected", [])),
                      "unresolved_opportunity_ids": data["linked_check"]["unresolved"], "errors": data["errors"]}))


if __name__ == "__main__":
    main()
