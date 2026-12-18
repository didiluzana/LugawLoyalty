# Lugawan sa Simbahan Loyalty — Digital Loyalty Card

A complete Django 5.2 project for a restaurant loyalty program. Customers scan a QR at the cashier, collect digital visits and receive free-food rewards at configurable milestones. The restaurant name, rewards and check-in availability can be edited in the admin. No separate mobile app is required. The app icon and website logo depict a bowl of lugaw. The brand name is Lugawan sa Simbahan Loyalty. The responsive tropical theme uses teal, coral, mango and mint colors, with color-coded visit milestones and free-food labels.

## 1. Run locally

Requires Python 3.10+ (Python 3.12 recommended). From the folder containing `manage.py`:

```bash
python -m venv .venv
```

Activate the virtual environment:

- Windows PowerShell: `\.venv\Scripts\Activate.ps1` (or use `.venv\Scripts\python.exe` in place of `python` below)
- macOS/Linux: `source .venv/bin/activate`

```bash
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open http://127.0.0.1:8000. Create a customer account with a Philippine mobile number and password. The administrator signs in with the superuser username and password at /admin/ or /login/. No demo usernames or passwords are shipped.

## 2. Customize rewards

Sign in as an administrator at http://127.0.0.1:8000/admin/.

- Under Loyalty > Programs, open the single program to change the restaurant name or pause scanning.
- Under Loyalty > Rewards, edit or disable the sample rewards and create your own.

Sample rules (replace these with your actual menu items and thresholds):

| Visits | Free item |
| --- | --- |
| Visit 3 | Iced tea |
| Visit 5 | Garlic rice |
| Visit 10 | Grilled fish |

All visits count toward a single repeating **10-visit card**. The default rewards unlock at visits 3, 5 and 10 only; visits 6 and 9 do not issue another visit-3 reward. The next visit after the 10th begins a fresh card at visit 1. Lifetime visit numbers for these rewards are 3, 5, 10, 13, 15, 20, 23, 25, 30 and so on. Redeeming a reward does not reset or reduce progress. At visit 10 the completed card remains on screen until visit 11, which displays 1/10 on cycle 2. Unclaimed rewards remain redeemable across cycles. The stamp card shows each configured free item's name beneath its milestone, and the labels update automatically when the administrator changes the menu. Administrators can choose milestones between 1 and 10. Rewards already earned retain their original food and lifetime visit number; there is no automatic expiration or retroactive issuance. Edits to food names and thresholds apply to future visits.

**Upgrading an existing installation:** Stop the server and back up the existing database. Copy the updated source files over the current project, including the new migration. Preserve your existing `db.sqlite3` (or configured PostgreSQL database), environment configuration and credentials. The branding migration changes the restaurant name only and leaves existing visits, rewards, and claims intact. Run `python manage.py migrate` and restart. Existing visits are retained and determine the current 10-visit card position; existing reward claims remain valid, including rewards earned under the previous rules. No old rewards are revoked or retroactively added. If you previously configured a reward above 10 visits, it is ignored until its milestone is updated; the cashier dashboard displays a warning.

## 3. Install the loyalty app (Android / iPhone)

On the cashier dashboard select **App install QR** (/staff/install-qr/). The QR permanently points to the public /install/ page when your public domain is unchanged. Download the PNG or print the poster. It is distinct from the rotating check-in QR and never records a visit by itself.

- Android Chrome: scan the printed QR, open the site, and use the **Install loyalty app** button if Chrome offers it. Otherwise use the Chrome menu > Install app or Add to Home screen. Confirm.
- iPhone/iPad Safari: scan the QR, open Safari, choose Share > Add to Home Screen, enable Open as Web App if offered, and tap Add.
- Browsers and phone operating systems require user confirmation; a QR cannot silently install or add an icon.
- Deploy over HTTPS and keep PUBLIC_BASE_URL set to the actual public application origin. The manifest and home-screen icons are served by Django, and the service worker is served at the site root. The app opens the main loyalty card or login screen. It requires a live internet connection. The worker is network-only and never caches customer cards, visits, QR tokens, or reward codes.

## 4. How customers check in

1. At the cashier, staff sign in and open **Show check-in QR** at /staff/qr/.
2. After a purchase, the customer uses their phone camera to open the QR link.
3. On their first scan, they register or sign in. Otherwise, a signed-in customer automatically collects a stamp. Customers already logged in can instead tap **Scan QR Code** inside their dashboard. This uses the phone camera (permission required in a modern HTTPS browser). If the camera is blocked or the site is on an HTTP LAN address, **Scan from photo** lets the customer select a QR photo for on-device decoding. No images are uploaded. The decoded same-origin check-in link is sent through the existing signed and CSRF-protected visit workflow. The bundled jsQR 1.4.0 library is Apache-2.0-licensed; its license is in loyalty/static/loyalty/vendor/jsQR-LICENSE.txt. The browser uses a CSRF-protected POST; a manual button is provided if JavaScript is disabled.
4. The customer sees their visit count, reward progress, recent visits, and unlocked reward codes on the digital card.

One visit per account per Philippine calendar day is allowed. The on-screen QR refreshes every 60 seconds and each signed link expires after five minutes. Do not print or post the rotating QR; leave the screen open on a phone, tablet or computer at the cashier. Staff should display the QR only to paying customers. It is a time-limited shared code, not proof of physical presence or payment. Sharing a still-valid QR photo can still allow remote check-ins; for stricter controls, integrate a POS transaction or staff-approved check-in.

For phone testing on the same Wi-Fi, use the computer's real LAN IP address. Example (replace IP):

macOS/Linux:
```bash
export PUBLIC_BASE_URL=http://192.168.1.20:8000
python manage.py runserver 0.0.0.0:8000
```

Windows PowerShell:
```powershell
$env:PUBLIC_BASE_URL="http://192.168.1.20:8000"
python manage.py runserver 0.0.0.0:8000
```

Open that same LAN address on the cashier and customer devices. Allow your firewall to accept the port on the trusted local network. Do not expose Django's development server to the public internet.

## 5. Staff and redemption

- Admin > Users > Add user, create a cashier username and strong password. Open that user and enable Staff status, leaving Superuser status unchecked. Staff accounts can access the cashier dashboard and redemption pages; ordinary customers cannot.
- Cashier logs in at /login/. The staff dashboard shows visits today, unclaimed rewards and recent check-ins/redemptions.
- Customer shows the reward's 10-character code on their card. Cashier opens **Redeem reward**, enters the code, verifies the customer and food, then clicks **Confirm redemption** when handing out the food.
- Codes are generated only when a milestone is reached. Redeemed rewards cannot be redeemed a second time; an audit record stores who processed each redemption and when. Visit and reward ledgers are read-only in Django admin.

## 6. Railway / PostgreSQL deployment

The project includes `railway.json`, a Procfile, Gunicorn and WhiteNoise. This uploaded repository currently configures SQLite in `config/settings.py`. Its database settings are preserved by the branding update. If deploying with PostgreSQL, explicitly configure the Django database backend to use the Railway database before deployment; the DATABASE_URL environment variable alone does not switch this SQLite configuration to PostgreSQL.

1. Push the extracted project into a private Git repository, without SQLite data or secrets.
2. Create an application service from that repository and add a PostgreSQL database. Connect its DATABASE_URL to the app.
3. Assign a public HTTPS domain. Configure the following application environment variables:
   - DEBUG=0
   - SECRET_KEY = a unique random value (generate with `python -c "import secrets; print(secrets.token_urlsafe(64))"`)
   - PUBLIC_BASE_URL = the app's complete HTTPS origin, e.g. https://loyalty.example.com (no trailing path)
   - ALLOWED_HOSTS = its hostname
   - CSRF_TRUSTED_ORIGINS = its complete HTTPS origin
   - DATABASE_URL = the connected PostgreSQL URL
   - TRUST_PROXY_HTTPS=1 only when running behind a trusted HTTPS reverse proxy that sets X-Forwarded-Proto reliably.
4. The included start command runs migrations, collects static files and starts Gunicorn. If your platform overrides it, configure that command directly.
5. Create the superuser once from a management shell/one-off command running in the deployed environment: `python manage.py createsuperuser`.
6. Log in via HTTPS, configure the menu and test scans on actual customer phones and cashier devices.

The `.env.example` is documentation; Django reads the real process environment rather than automatically loading a .env file. Deployment and hosting costs are not included. No live domain or Railway service has been provisioned.

## 7. Test and production notes

```bash
python manage.py test
python manage.py check
```

The test suite checks scanning, expired and invalid links, duplicate visits, registration, normalized phones, reward cycles, staff access, QR image generation, CSRF protection and repeated redemption.

This project intentionally uses name, Philippine mobile number and a password. Numbers are normalized, not verified via SMS/OTP. Customers can sign in on other devices but there is no automated password recovery; a trusted administrator can change passwords via Django admin after verifying ownership. Add SMS verification, password recovery, a privacy notice/retention policy suitable for your restaurant, and production-grade authentication rate limiting (shared cache or reverse proxy) before opening a public sign-up campaign. The built-in login throttle is basic and uses the local process cache. Never give administrator or staff credentials to customers. Use backups and restrict staff access to authorized cashiers.

Timezone: Asia/Manila. Django is responsible for the ledger; browser markup is not trusted to authorize visits or rewards.
