# Arogya Sahayika (simple version)

Offline-first ASHA worker app. FastAPI + SQLite backend, single-page web app that saves to the browser and syncs when online.

## Run
    pip install -r requirements.txt
    uvicorn main:app --reload
Open http://localhost:8000 (API docs: http://localhost:8000/docs)

## Demo logins (OTP is always 1234)
- ASHA worker: 9999999999
- Supervisor: 8888888888 (can download the patient CSV)

## Try the offline mode
1. Log in, then turn off Wi-Fi (or DevTools > Network > Offline).
2. Add patients, visits, tasks, stock. The "waiting to sync" counter goes up.
3. Go back online. Data syncs automatically. Open the app in a second browser as the other user to see it arrive.

## How sync works
- Every record has a client-made UUID, so re-sending never creates duplicates.
- Changes wait in a queue (browser localStorage) and are pushed to `/api/sync/push`.
- Conflicts: the record with the newer `updated_at` wins.
- The app pulls new changes from `/api/sync/pull?since=<time>`.

## Included / not included
Included: OTP+JWT login, roles, patients, pregnancy risk rules, visits with GPS and vitals, tasks, medicine stock with alerts, dashboard, CSV export.
Not included (next steps): real SMS OTP, Flutter app, Postgres, vaccination schedule, camps, charts/maps, push notifications, AI chat, multilingual UI, encryption at rest.
