# Atlas Pulse

Atlas Pulse is an open-source Industrial IoT platform designed to connect devices, machines and edge gateways to the cloud, enabling telemetry, monitoring, alerts, automation and remote management.

## Architecture

```text
Machine
  -> Edge Gateway
  -> MQTT / REST
  -> Atlas Pulse
  -> Telemetry Storage
  -> Alerts / Automation / Dashboard
```

The project is built as a Django multi-tenant application. Public identity is separate from private organizations:

```text
Public Identity + Private Organizations + Isolated Industrial Data
```

Users can register publicly, verify their email, create an organization, accept invitations and switch between organizations. Devices, gateways, telemetry, alerts and automations are always scoped to the active organization.

## Navigation

Use the sidebar toggle to switch between icons with labels and icons alone. Your browser remembers this desktop preference. At widths of 860 px or less, the menu starts closed. Use the same toggle to show or hide the links.

## Sales CRM

Run `python manage.py migrate` after upgrading. Sign in, select an organization and open **CRM** at `/crm/`. Contacts, deals and notes belong to the active organization. Members with the Viewer role have read-only access.

Create a contact, then link a deal to that contact. Track its value in Brazilian reais (BRL), set the next follow-up date and add timestamped notes. Move the deal from lead to qualified to proposal, then mark it won or lost.

## Monthly finances

Open `/finance/` and choose a month. Administrators can manage the active organization's corporate ledger. Each member has a private personal ledger for that organization. Record income and expenses manually in Brazilian reais (BRL).

An administrator records a pró-labore payment once and selects the recipient. The same payment appears as a corporate expense and as personal income for that member. Void the original payment to remove its effect from both balances.

The ledger imposes no pró-labore cap, calculates no taxes and has no bank integration. Winning a CRM deal does not automatically record income.

## Personal health

Run `python manage.py migrate` after upgrading. Select an organization and open **Saúde** at `/health/`. Each member has a private schedule and menus for the active organization.

Schedule gym sessions, medications and meals by choosing a time and one or more weekdays. Add a separate entry for each additional time. The schedule uses the organization's time zone.

Create a reusable menu and enter its estimated calories in kcal. Link it to a meal to include that estimate in the day's planned total. Meals without a menu contribute no estimate. Unlink a menu from all meals before deleting it.

Keep the **Saúde** page open to see reminders for medications due today. Closing the page stops the reminders. The module sends no background notifications.

## Stack

- Django, Django REST Framework, Channels
- PostgreSQL, Redis, Celery, Celery Beat
- Mosquitto MQTT broker
- Django templates, CSS, JavaScript and Chart.js
- django-axes for login brute-force protection
- JWT API authentication via Simple JWT

## Local Setup

```bash
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Open `http://localhost:8000`.

Demo login:

```text
admin@atlaspulse.local
admin12345
```

## Docker

```bash
docker compose up --build
```

Then run migrations and seed data in another terminal:

```bash
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_demo
```

## Public Auth Flow

```text
Visitor -> Register -> Verify Email -> Login -> Onboarding -> Create Organization -> Dashboard
```

Invitation flow:

```text
Invite Link -> Register or Login -> Verify Email -> Accept Invitation -> Dashboard
```

Routes:

- `/` public landing page
- `/register/` public registration
- `/login/` login
- `/verify-email/<token>/` email verification
- `/verify-email-required/`
- `/onboarding/`
- `/organizations/create/`
- `/organizations/invite/`
- `/profile/`
- `/password-reset/`

## API

REST API prefix:

```text
/api/v1/
```

JWT:

```text
POST /api/v1/auth/token/
POST /api/v1/auth/token/refresh/
```

Resources:

```text
GET /api/v1/devices/
GET /api/v1/devices/<id>/
GET /api/v1/devices/<id>/telemetry/
POST /api/v1/devices/<id>/commands/
GET /api/v1/gateways/
GET /api/v1/alerts/
GET /api/v1/alert-rules/
```

## MQTT Test

```bash
mosquitto_pub \
  -t atlas/demo/motor-001/telemetry \
  -m '{"metrics":{"temperature":{"value":75,"unit":"C"}}}'
```

Default topic:

```text
atlas/{organization}/{device}/telemetry
```

## Tests

```bash
python -m pytest -q
```

## Future Phase

Documented future extensions include OPC-UA, Modbus TCP/RTU, LoRaWAN, BACnet, SNMP, edge buffering, OTA firmware updates, X.509 certificates, digital twins, Grafana, Prometheus, TimescaleDB and AI anomaly detection.

