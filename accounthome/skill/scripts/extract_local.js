// Read a rep's old local "Account Home.html" (and optional backup JSON) and print a draft account list.
// Usage: node extract_local.js "<path to Account Home.html>" [<path to backup.json>]
const fs = require('fs'), vm = require('vm');
const [, , htmlPath, backupPath] = process.argv;
const html = fs.readFileSync(htmlPath, 'utf8').replace(/data:[^"')\s]{200,}/g, 'DATA');
function grab(name) {
  const m = html.match(new RegExp('const ' + name + '\\s*=\\s*([\\[{][\\s\\S]*?[\\]}]);\\s*\\n'));
  if (!m) return undefined;
  try { return vm.runInNewContext('(' + m[1] + ')'); } catch (e) { return undefined; }
}
const accounts = grab('ACCOUNTS') || [];
const tiers = grab('DEFAULT_TIER') || {}, partners = grab('DEFAULT_PARTNERS') || {}, portal = grab('DEFAULT_PORTAL') || {};
const mgr = grab('PARTNER_MGR') || {};
const b = backupPath ? JSON.parse(fs.readFileSync(backupPath, 'utf8')) : {};
const GL = 'https://app.glean.com/library/projects/';
const out = accounts.map(a => {
  const link = (b.links || {})[a.id] || {};
  const gl = link.gl !== undefined ? link.gl : (a.gl ? (String(a.gl).startsWith('http') ? a.gl : GL + a.gl) : '');
  return {
    key: a.id, name: a.name, mono: a.mono || '', logo: a.logo || '',
    salesforce: (a.sf || []).map(s => ({ label: s[0], name: s[1], id: s[2] })),
    tier_local: (b.tiers && b.tiers[a.id]) || tiers[a.id] || 'maintain',
    partners: (b.partners && b.partners[a.id]) || partners[a.id] || [],
    portal_local: (b.portal && a.id in b.portal) ? !!b.portal[a.id] : !!portal[a.id],
    sharepoint_local: (link.sp !== undefined ? link.sp : a.sp) || '', glean_project_local: gl || '',
    squares_in_backup: b.uc && b.uc[a.id] ? Object.values(b.uc[a.id]).filter(v => Object.values(v || {}).some(x => String(x || '').trim())).length : 0,
  };
});
const backupKeys = Object.keys(b.uc || {}).filter(k => !accounts.some(a => a.id === k));
console.log(JSON.stringify({ accounts: out, portal_deck: b.portalDeck || '', partner_managers_local: mgr,
  backup_keys_without_account: backupKeys }, null, 2));
