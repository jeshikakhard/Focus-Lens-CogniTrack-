# FocusLens — Deployment Guide

## Files in this package

| File | Purpose |
|------|---------|
| `index.html` | Complete single-file app (HTML + CSS + JS) |
| `manifest.json` | PWA manifest for installability |
| `sw.js` | Service worker for offline support |
| `google-apps-script.js` | Backend code for Google Sheets sync |
| `README.md` | This file |

---

## Quick Deploy (Netlify — 60 seconds)

1. Go to [netlify.com](https://netlify.com) → Sign in
2. Drag and drop this entire folder onto the Netlify dashboard
3. Your app is live at `https://your-site.netlify.app`

---

## Demo Accounts (pre-seeded)

| Email | Password | Role |
|-------|----------|------|
| `demo@focuslens.app` | `demo123` | **Admin** |
| `admin@focuslens.app` | `admin123` | **Admin** |

---

## Features

- ✅ Account creation with SHA-256 password hashing
- ✅ Secure login with session persistence
- ✅ Admin panel (visible only to admins)
- ✅ User management: view, delete, search, export CSV
- ✅ Password change from Settings
- ✅ Live app tracking simulator
- ✅ YouTube content NLP analysis
- ✅ Focus scoring engine
- ✅ Weekly reports
- ✅ Goals management
- ✅ Progressive Web App (installable)
- ✅ Service worker (offline support)
- ✅ Responsive (mobile + desktop)

---

## Google Sheets Backend (Optional)

The app works fully offline/locally without this. To enable cloud sync:

### Step 1 — Create Google Sheet
1. Go to [sheets.google.com](https://sheets.google.com) → Create blank sheet
2. Copy the Sheet ID from the URL:  
   `https://docs.google.com/spreadsheets/d/COPY_THIS_ID/edit`

### Step 2 — Deploy Apps Script
1. In your Sheet: **Extensions → Apps Script**
2. Delete default code, paste entire `google-apps-script.js`
3. Replace `YOUR_GOOGLE_SHEET_ID_HERE` with your Sheet ID
4. Click **Deploy → New Deployment**
   - Type: `Web App`
   - Execute as: `Me`
   - Who has access: `Anyone`
5. Click **Deploy**, copy the Web App URL

### Step 3 — Connect to App
In `index.html`, find this line near the top of the `<script>`:
```js
SCRIPT_URL: 'https://script.google.com/macros/s/AKfycbxYOUR_DEPLOYMENT_ID_HERE/exec',
```
Replace with your actual Web App URL.

---

## Platform Tracker Scripts

Available in **Settings → Platform Tracker Setup**:
- **Windows**: PowerShell script that logs active window every 30 seconds
- **macOS**: Bash script using `osascript` for active app detection

---

## Security Notes

- Passwords are hashed with **SHA-256 + salt** in the browser using `crypto.subtle`
- Admin panel is hidden from non-admin users
- Password hashes are shown as `abc123••••••ef89` in the admin panel — never plain text
- For production: upgrade to bcrypt/Argon2 on the server side
