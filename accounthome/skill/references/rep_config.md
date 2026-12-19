# rep_config.json

Settings file read by `setup_app.py` and the page's Salesforce refresh. Every value must come from the rep or from Salesforce/Glean lookups in Step 2. Leave links blank (`""`) rather than guessing.

```json
{
  "rep": {"name": "Rep Name", "email": "rep@infoblox.com", "territory": "UK&I 9", "sf_user_id": "005..."},
  "places": {"team_site": "https://infoblox.sharepoint.com/sites/...", "portal_deck": ""},
  "accounts": [
    {"key": "acme", "name": "ACME", "mono": "AC", "logo": "", "id": "001XXXXXXXXXXXXXXX", "tier": 1, "group": "",
     "partners": ["COMPUTACENTER", "AZURE"], "sharepoint": "", "glean_project": ""}
  ],
  "team": [
    {"name": "Rep Name", "role": "Account executive (page owner)", "access": "owner", "email": "rep@infoblox.com"},
    {"name": "SA Name", "role": "Solutions architect", "access": "edit", "email": "sa@infoblox.com"},
    {"name": "Manager Name", "role": "First-line manager", "access": "view", "email": "mgr@infoblox.com"}
  ],
  "partner_managers": {"BT": "Kelly-Louise Viollet", "CDW": "Kelly-Louise Viollet", "NTT": "Kelly-Louise Viollet", "TRUSTMARQUE": "Kelly-Louise Viollet", "VIZST": "Kelly-Louise Viollet",
                       "SOFTCAT": "Amelia Hicks", "COMPUTACENTER": "Amelia Hicks", "WWT": "Amelia Hicks", "KHIPU": "Amelia Hicks", "AWS": "Cloud", "AZURE": "Cloud", "GCP": "Cloud"},
  "manager_order": ["Kelly-Louise Viollet", "Amelia Hicks", "Cloud", "Other partners"],
  "import": {"label": "Backup of 19 Dec 2026", "import_id": "backup-2026-12-19-v1", "stamp": "2026-12-19T12:00:00.000Z",
             "quote_parent": {"0Q0...": "006..."}, "primary_choice": {"006...": ["acme", "cloud"]}, "key_map": {}}
}
```

Fields
- `key`: the account's short key. For a backup import it must match the key in the old local file (from `extract_local.js`), or map old to new in `import.key_map`.
- `id`: 18-character Salesforce Account ID, one per row. `tier`: 1 FOCUS (max 5), 2 GROW (max 10), 3 NEW LOGO (max 10), 4 MAINTAIN. `group`: optional designation within the tier.
- `partners`: codes from AZURE, AWS, GCP, BT, CDW, NTT, TRUSTMARQUE, VIZST, SOFTCAT, COMPUTACENTER, WWT, KHIPU, HCL, KERV, SYSTAL, ZONES. Partners with no manager fall under "Other partners".
- `logo`: leave blank; the page shows the `mono` letters. Customer logos are not stored in this repository.
- `team`: everyone who can own a next step; `access` is a label only. Real access comes from Glean sharing.
- `import`: set to `null` to start blank. `setup_app.py --backup` fills `backup_file`. `stamp` is the backup date; `quote_parent` and `primary_choice` hold the rep's Step 2 answers.
- The use cases, their Salesforce `Compelling_Project_Driver__c` values, stages and products are fixed in `refresh_data.py`, so every rep's page counts the same way.
