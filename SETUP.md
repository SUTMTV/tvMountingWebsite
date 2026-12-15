# Setup: Jobber -> Meta Conversions API sync

This branch adds server-side tracking. When something happens in Jobber, Jobber calls
`POST /webhooks/jobber` on the website, the site looks up the customer in Jobber, and
sends a hashed event to Meta's Conversions API.

| Jobber webhook topic | Meta event |
| --- | --- |
| REQUEST_CREATE | none (ignored; the browser pixel Lead on /thank-you is the source of truth) |
| QUOTE_APPROVED | QuoteApproved (custom event, with quote total, USD) |
| INVOICE_UPDATE (only when the invoice status is PAID) | Purchase (invoice total, USD) |
| APP_DISCONNECT | clears stored tokens |

## 1. Render: add a Postgres database (needed so tokens survive restarts)

The Jobber refresh token changes every time it is refreshed (refresh token rotation),
so it must be stored somewhere that survives redeploys and restarts. Render's normal
disk does not. Without DATABASE_URL the app falls back to a temporary SQLite file and
you would have to reconnect Jobber after every restart.

1. In Render, create a **Postgres** database (the free tier is enough).
2. Copy its **Internal Database URL** and add it to the web service as env var `DATABASE_URL`.

## 2. Jobber developer app

1. Go to https://developer.getjobber.com and create an app (custom/private integration).
2. OAuth Callback URL: `https://www.southernutahtvmounting.com/jobber/callback`
3. Scopes (read only): **Read Requests**, **Read Quotes**, **Read Invoices**, **Read Clients**.
   (Webhooks are only delivered if the app has the read scope for that object.)
4. Webhooks, all pointing to `https://www.southernutahtvmounting.com/webhooks/jobber`:
   QUOTE_APPROVED, INVOICE_UPDATE, APP_DISCONNECT. Do not subscribe REQUEST_CREATE
   (the code ignores it anyway, to avoid double-counting the pixel Lead).
   (Jobber's docs describe invoice payment changes arriving as INVOICE_UPDATE; the code
   checks the invoice status is PAID. If your Developer Center also lists INVOICE_PAID,
   you can add it too; the code handles it.)
5. Copy the app's **Client ID** and **Client Secret**.

## 3. Meta Conversions API token

In Meta Events Manager, open pixel 1713880446802417 -> Settings -> Conversions API ->
**Generate access token**. Keep it secret.

## 4. Render environment variables (web service)

| Variable | Value |
| --- | --- |
| JOBBER_CLIENT_ID | from the Jobber app |
| JOBBER_CLIENT_SECRET | from the Jobber app (also used to verify webhook signatures) |
| JOBBER_REDIRECT_URI | https://www.southernutahtvmounting.com/jobber/callback |
| JOBBER_SETUP_KEY | a long random string you choose; protects the connect pages |
| META_CAPI_TOKEN | from Events Manager |
| META_PIXEL_ID | optional, defaults to 1713880446802417 |
| META_TEST_EVENT_CODE | optional, only while testing in Events Manager > Test events |
| DATABASE_URL | Internal Database URL of the Render Postgres |
| FLASK_SECRET_KEY | optional; defaults to a value derived from the Jobber secret |

## 5. Connect Jobber (once, after deploy)

Open `https://www.southernutahtvmounting.com/jobber/connect?key=<JOBBER_SETUP_KEY>`,
log in to Jobber and click Allow Access. You should see "Jobber connected".
Check with `https://www.southernutahtvmounting.com/jobber/status?key=<JOBBER_SETUP_KEY>`.

## Notes

- Customer data sent to Meta is SHA-256 hashed after normalization. Raw customer data is never logged.
- Duplicate webhook deliveries are ignored (one event per Jobber record; one Purchase per invoice).
- Leads come only from the browser pixel on /thank-you. REQUEST_CREATE does not send a
  server-side Lead, so website leads are not double-counted.
- Tests: `pip install pytest requests && pytest -q tests`
