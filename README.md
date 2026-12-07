# LinisLink (ECO TRACK): A Proposed Waste Management System for Minglanilla, Cebu
### Community-Based Waste Collection & GIS Monitoring System — Piloted in Barangay Poblacion Ward 1, Minglanilla, Cebu

> **Capstone Research Alignment (Deliverables No. 1, No. 2, No. 3 & Student Project Guide):**
> Software-only community waste reporting, collection scheduling, personnel assignment, and GIS visualization platform (`Leaflet.js` + `OpenStreetMap`) without IoT/RFID hardware, real-time vehicle GPS tracking, or automated route optimization.

---

## 1. Core System Modules & Workflow

1. **Waste Collection Schedule & Monitoring (P1):** Create, edit, and delete recurring weekly or dated schedules organized by Barangay Poblacion Ward 1 zones/streets and RA 9003 waste types (`Biodegradable`, `Recyclable`, `Residual Waste`, `Special Waste`); log and monitor `Scheduled`, `In Progress`, `Completed`, `Delayed`, and `Missed` collection activities with place-based SMS reminders.
2. **GIS-Based Waste Concern Reporting (P2):** Residents pinpoint full or overflowing bins inside the server-validated Barangay Poblacion Ward 1 boundary, capturing coordinates, zone/landmark, title, description, optional verified photo, timestamp, and status on a shared GIS map.
3. **Full Report Lifecycle & Officer Assignment (P3 & P4):**
   `Resident Submits (Pending Review)` → `Waste Management Officer Reviews / Approves / Rejects` → `Assigns Garbage Collector (Assigned)` → `Collector Updates Status (In Progress → Collected / Cleaned)` → `Monitoring Summaries & Audit Trail`.
4. **User & Account Management (P5):** 4-role RBAC (`admin`, `officer`, `personnel`, `resident`), PH phone SMS OTP verification, OTP-based Password Recovery (`/auth/forgot-password`), Profile & Change Password (`/settings`), and System/User Activity Logs (`/admin/audit-log`).
5. **Dashboard, Analytics & Exports (P6):** Real-time totals for residents, reports, pending vs. addressed concerns, and collection activities; summaries by **zone**, **date**, and **waste category**; printable reports and downloadable CSV export (`/analytics/export.csv`).
6. **Waste Segregation Information & Announcements (P7):** Publicly accessible RA 9003 waste segregation guide and community announcements (`/announcements`).

---

## 2. Pre-Configured Staff Accounts (4 Stakeholder Roles)

| Stakeholder Role | Email | Password | Primary Portal |
|---|---|---|---|
| **1. System Administrator** | `admin@ecotrack.ph` | `AdminPass123!` | `/admin/dashboard` & `/admin/users` |
| **2. Barangay Admin / Waste Management Officer** | `officer@ecotrack.ph` | `OfficerPass123!` | `/admin/dashboard` & `/admin/reports` |
| **3. Waste Collector / Personnel** | `collector1@ecotrack.ph` | `CollectorPass123!` | `/personnel/dashboard` |
| **3. Waste Collector / Personnel (2)** | `collector2@ecotrack.ph` | `CollectorPass123!` | `/personnel/dashboard` |
| **4. Resident / Household** | *(Register at `/auth/register` or use Guest Mode)* | — | `/resident/dashboard` |

---

## 3. Setup & Running Locally

```powershell
cd C:\Users\User\Desktop\LinisLink\Linis-Link
copy .env.example .env
# Edit .env with your own SECRET_KEY and SMS gateway credentials (never commit .env!)
pip install -r requirements.txt
python seed_data.py
python run.py
```

Open **http://127.0.0.1:5000** in your browser.

To run the automated test suite:
```powershell
python test_app.py
```
