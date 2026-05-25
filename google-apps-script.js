/**
 * FocusLens — Google Apps Script Backend
 * ========================================
 * SETUP:
 * 1. Go to script.google.com → New Project
 * 2. Paste this entire file
 * 3. Replace SHEET_ID with your Google Sheet ID
 * 4. Click Deploy → New Deployment
 *    - Type: Web App
 *    - Execute as: Me
 *    - Who has access: Anyone
 * 5. Copy the Web App URL
 * 6. In index.html, replace CONFIG.SCRIPT_URL with your URL
 *
 * Sheet tabs created automatically:
 *   Users | Sessions | WebActivity | Goals
 */

const SHEET_ID = 'YOUR_GOOGLE_SHEET_ID_HERE';

// ── Response helper ────────────────────────────────────────
function respond(data) {
  return ContentService
    .createTextOutput(JSON.stringify(data))
    .setMimeType(ContentService.MimeType.JSON);
}

// ── GET ────────────────────────────────────────────────────
function doGet(e) {
  const p = e.parameter;
  try {
    switch (p.action) {
      case 'ping':       return respond({ ok: true, ts: Date.now() });
      case 'getUsers':   return respond(getUsers());
      case 'getReport':  return respond(getReport(p.userId, p.period));
      default:           return respond({ ok: true });
    }
  } catch (err) {
    return respond({ error: err.message });
  }
}

// ── POST ────────────────────────────────────────────────────
function doPost(e) {
  try {
    const body = JSON.parse(e.postData.contents);
    switch (body.action) {
      case 'sync':           return respond(syncData(body));
      case 'register':       return respond(registerUser(body));
      case 'logSession':     return respond(logSession(body));
      case 'logWebActivity': return respond(logWebActivity(body));
      case 'updateGoal':     return respond(updateGoal(body));
      case 'deleteUser':     return respond(deleteUser(body.userId));
      case 'changePassword': return respond(changePassword(body));
      default:               return respond({ ok: true });
    }
  } catch (err) {
    return respond({ error: err.message });
  }
}

// ── Sheet helpers ──────────────────────────────────────────
function getOrCreateSheet(name, headers) {
  const ss = SpreadsheetApp.openById(SHEET_ID);
  let sheet = ss.getSheetByName(name);
  if (!sheet) {
    sheet = ss.insertSheet(name);
    if (headers && headers.length) {
      sheet.appendRow(headers);
      sheet.getRange(1, 1, 1, headers.length).setFontWeight('bold');
    }
  }
  return sheet;
}

function getRows(sheetName) {
  const ss = SpreadsheetApp.openById(SHEET_ID);
  const sheet = ss.getSheetByName(sheetName);
  if (!sheet || sheet.getLastRow() < 2) return [];
  return sheet.getRange(2, 1, sheet.getLastRow() - 1, sheet.getLastColumn()).getValues();
}

// ── Users ──────────────────────────────────────────────────
function registerUser(body) {
  const sheet = getOrCreateSheet('Users', ['email','name','goal','role','passwordHash','createdAt','lastActive']);
  const rows = getRows('Users');
  if (rows.some(r => r[0] === body.email)) {
    return { error: 'Email already registered' };
  }
  const now = new Date().toISOString();
  sheet.appendRow([body.email, body.name, body.goal, body.role||'member', body.hash, now, now]);
  return { ok: true };
}

function getUsers() {
  const rows = getRows('Users');
  // Never return password hashes in list
  return rows.map(r => ({
    email: r[0], name: r[1], goal: r[2], role: r[3],
    createdAt: r[5], lastActive: r[6]
  }));
}

function deleteUser(userId) {
  const ss = SpreadsheetApp.openById(SHEET_ID);
  const sheet = ss.getSheetByName('Users');
  if (!sheet) return { error: 'Sheet not found' };
  const rows = getRows('Users');
  for (let i = rows.length - 1; i >= 0; i--) {
    if (rows[i][0] === userId) {
      sheet.deleteRow(i + 2);
      return { ok: true };
    }
  }
  return { error: 'User not found' };
}

function changePassword(body) {
  const ss = SpreadsheetApp.openById(SHEET_ID);
  const sheet = ss.getSheetByName('Users');
  if (!sheet) return { error: 'Sheet not found' };
  const rows = getRows('Users');
  for (let i = 0; i < rows.length; i++) {
    if (rows[i][0] === body.userId) {
      if (rows[i][4] !== body.currentHash) return { error: 'Wrong current password' };
      sheet.getRange(i + 2, 5).setValue(body.newHash);
      return { ok: true };
    }
  }
  return { error: 'User not found' };
}

// ── Sync (upsert user + append sessions/goals) ─────────────
function syncData(body) {
  const sheet = getOrCreateSheet('Users', ['email','name','goal','role','passwordHash','createdAt','lastActive']);
  const now = new Date().toISOString();
  const rows = getRows('Users');
  let found = false;
  for (let i = 0; i < rows.length; i++) {
    if (rows[i][0] === body.userId) {
      sheet.getRange(i + 2, 7).setValue(now); // update lastActive
      found = true;
      break;
    }
  }
  if (!found) {
    sheet.appendRow([body.userId, body.name||'', body.goal||'', body.role||'member', '', now, now]);
  }

  // Sync sessions
  if (body.sessions && body.sessions.length) {
    const sSheet = getOrCreateSheet('Sessions', ['userId','date','app','category','minutes','syncedAt']);
    body.sessions.forEach(s => {
      sSheet.appendRow([body.userId, s.date, s.app, s.cat, s.mins, now]);
    });
  }

  // Sync goals
  if (body.goals && body.goals.length) {
    const gSheet = getOrCreateSheet('Goals', ['userId','goalId','name','type','target','progress','updatedAt']);
    body.goals.forEach(g => {
      gSheet.appendRow([body.userId, g.id, g.name, g.type, g.target, g.progress, now]);
    });
  }

  return { ok: true, syncedAt: now };
}

// ── Session logging ────────────────────────────────────────
function logSession(body) {
  const sheet = getOrCreateSheet('Sessions', ['userId','date','app','category','minutes','syncedAt']);
  sheet.appendRow([
    body.userId,
    body.date || new Date().toDateString(),
    body.app,
    body.category || 'neutral',
    body.mins || 0,
    new Date().toISOString()
  ]);
  return { ok: true };
}

// ── Web activity ───────────────────────────────────────────
function logWebActivity(body) {
  const sheet = getOrCreateSheet('WebActivity', ['userId','timestamp','host','title','minutes','category']);
  sheet.appendRow([
    body.userId,
    new Date().toISOString(),
    body.host,
    body.title || '',
    body.duration || 0,
    body.category || 'neutral'
  ]);
  return { ok: true };
}

// ── Goal update ────────────────────────────────────────────
function updateGoal(body) {
  const sheet = getOrCreateSheet('Goals', ['userId','goalId','name','type','target','progress','updatedAt']);
  sheet.appendRow([
    body.userId, body.goalId, body.goalName,
    body.type, body.target, body.progress,
    new Date().toISOString()
  ]);
  return { ok: true };
}

// ── Report generation ──────────────────────────────────────
function getReport(userId, period) {
  const rows = getRows('Sessions');
  const now = new Date();
  const cutoff = new Date(now);
  if (period === 'week')  cutoff.setDate(now.getDate() - 7);
  else if (period === 'month') cutoff.setMonth(now.getMonth() - 1);
  else cutoff.setHours(0, 0, 0, 0);

  const userRows = rows.filter(r => r[0] === userId && new Date(r[1]) >= cutoff);
  const prod  = userRows.filter(r => r[3] === 'productive').reduce((s, r) => s + (r[4]||0), 0);
  const dist  = userRows.filter(r => r[3] === 'distraction').reduce((s, r) => s + (r[4]||0), 0);
  const total = userRows.reduce((s, r) => s + (r[4]||0), 0);

  const appMap = {};
  userRows.forEach(r => { appMap[r[2]] = (appMap[r[2]]||0) + (r[4]||0); });

  return {
    period, userId,
    focusScore: total > 0 ? Math.max(0, Math.min(100, Math.round(prod/total*100 - dist/total*20))) : 0,
    productive: prod,
    distraction: dist,
    total,
    efficiency: total > 0 ? Math.round(prod/total*100) : 0,
    topApps: Object.entries(appMap).sort((a,b)=>b[1]-a[1]).slice(0,10).map(([app,mins])=>({app,mins})),
    generatedAt: new Date().toISOString()
  };
}
