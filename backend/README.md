# Growth Register

Anganwadi workers can record monthly child measurements and instantly see which children have lost weight or failed to gain, enabling early referral without waiting for formal review.

## How to Run

1. Install Python 3.8+ if not already installed.
2. Navigate to the project directory:
   ```
   cd growth-register
   ```
3. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
4. Start the application:
   ```
   python app.py
   ```
5. Open a browser and go to `http://localhost:5000`

The database is auto-created and seeded with 21 sample records on first run. Click the reset button (&#x21bb;) in the header to restore sample data at any time.

## Field Definitions

| Field | Type | Description | Values |
|---|---|---|---|
| `record_id` | Integer | Unique identifier for each measurement (auto-increment) | 1, 2, 3... |
| `child_id` | Integer | Unique identifier for each child | 1, 2, 3... |
| `child_name` | Text | Full name of the child | Any text, max 100 chars |
| `age_months` | Integer | Age of the child in months at the time of measurement | 0–72 (optional) |
| `visit_date` | Date | Date the measurement was taken (YYYY-MM-DD) | Valid past dates |
| `weight_kg` | Float | Weight in kilograms | 0–50 (optional, nullable) |
| `height_cm` | Float | Height in centimeters | 0–150 (optional) |
| `status` | Text | Growth status (derived, see below) | baseline, normal, monitor, alert |

## Derived Value: Status Calculation

When a record is viewed, the system computes `weight_change_kg` using the child's **previous** measurement (same `child_id`, earlier `visit_date`). The `status` is then determined:

| Condition | Status | Meaning |
|---|---|---|
| First measurement for this child | `baseline` | No prior data to compare |
| Weight gained or unchanged | `normal` | Child is growing adequately |
| Lost weight but less than 0.5 kg | `monitor` | Needs closer observation |
| Lost 0.5 kg or more | `alert` | Needs immediate referral |

`weight_change_kg` and `days_since_last_visit` are also computed from the previous record. These derived values are never stored; they are calculated fresh every time a record is fetched.

## Sample Dataset (21 Records)

The dataset includes 7 children with 2–4 visits each. Awkward edge cases built in:

- **Missing value**: Sunita Devi (child 6) has a visit with no weight recorded (2025-03-01)
- **Unusually old date**: Lakshmi Nair (child 7) has a measurement from 2020-06-15, far older than the other records
- **Duplicate name**: "Priya" appears twice — Priya Patel (child 2) and Priya Singh (child 4) — to test search disambiguation
- **Weight loss alert**: Meena Kumari (child 3) shows consecutive weight loss of 0.8 kg then 0.7 kg
- **Weight loss monitor**: Aarav Sharma (child 1) loses 0.3 kg; Priya Singh loses 0.2 kg

## API Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/api/records` | List records (query: `search`, `status`, `child_id`, `sort_by`, `order`) |
| GET | `/api/records/:id` | Get a single record |
| POST | `/api/records` | Create a record |
| PUT | `/api/records/:id` | Update a record |
| DELETE | `/api/records/:id` | Delete a record |
| GET | `/api/children` | List all children with visit counts |
| GET | `/api/stats` | Summary statistics |
| POST | `/api/seed` | Seed database with sample data |
| POST | `/api/reset` | Drop, recreate, and reseed database |

## What Is Not Finished

- **Authentication**: No login — any visitor can read/write all data. In production this would require role-based access (worker vs. supervisor).
- **Export**: No CSV/PDF export of records.
- **Charts/Visualizations**: No growth chart plotting (weight-for-age z-scores).
- **Offline support**: The app requires a network connection to the server.
- **Bulk import**: No CSV/Excel upload for batch measurements.
- **Pagination**: All records are fetched at once; page-through would be needed for very large datasets.
- **Audit log**: Changes are not tracked beyond `created_at`/`updated_at` timestamps.
