// Blackpide Kasa – günlük ciro kayıtları (Blackpide uygulaması yazar, Claude okur).
// İstekler uygulamanın gizli anahtarıyla imzalı olmalı; imzasız istek reddedilir.
const SHEET_ID = '1OWt6bNrqJtIr0azk6qqxT9fcIjhQwFnhhzdBlt8o-qs';
const SECRET = '<gizli – Apps Script projesinde>';
function sig_(msg) { return Utilities.computeHmacSha256Signature(msg, SECRET).map(function (b) { return ('0' + (b & 255).toString(16)).slice(-2); }).join(''); }
function out_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
function fresh_(ts) { return Math.abs(Date.now() - Number(ts)) < 10 * 60 * 1000; }
function day_(d) { if (d instanceof Date) return Utilities.formatDate(d, 'Europe/Paris', 'yyyy-MM-dd'); return String(d).replace(/^'/, ''); }
function rows_() {
  var v = SpreadsheetApp.openById(SHEET_ID).getSheets()[0].getDataRange().getValues(), m = {};
  for (var i = 1; i < v.length; i++) { var d = day_(v[i][0]); if (/^\d{4}-\d{2}-\d{2}$/.test(d) && v[i][1] !== '' && v[i][1] !== null) m[d] = Number(v[i][1]); }
  return m;
}
function doGet(e) {
  var p = e.parameter || {};
  if (!fresh_(p.ts) || sig_('get|' + p.ts) !== p.sig) return out_({ ok: false, err: 'auth' });
  return out_({ ok: true, rev: rows_() });
}
function doPost(e) {
  var b; try { b = JSON.parse(e.postData.contents); } catch (x) { return out_({ ok: false, err: 'json' }); }
  var entries = b.entries || [];
  if (!fresh_(b.ts) || sig_('post|' + b.ts + '|' + JSON.stringify(entries)) !== b.sig) return out_({ ok: false, err: 'auth' });
  var lock = LockService.getScriptLock(); lock.waitLock(20000);
  try {
    var sh = SpreadsheetApp.openById(SHEET_ID).getSheets()[0], v = sh.getDataRange().getValues();
    var when = Utilities.formatDate(new Date(), 'Europe/Paris', 'yyyy-MM-dd HH:mm');
    entries.forEach(function (en) {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(en.d)) return;
      var val = (en.v === null || en.v === undefined) ? '' : Number(en.v), row = -1;
      for (var i = 1; i < v.length; i++) { if (day_(v[i][0]) === en.d) { row = i + 1; break; } }
      if (row > 0) sh.getRange(row, 1, 1, 3).setValues([["'" + en.d, val, when]]);
      else { sh.appendRow(["'" + en.d, val, when]); v.push([en.d, val, when]); }
    });
    if (sh.getLastRow() > 2) sh.getRange(2, 1, sh.getLastRow() - 1, 4).sort(1);
  } finally { lock.releaseLock(); }
  return out_({ ok: true, rev: rows_() });
}
