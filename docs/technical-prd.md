# Service Invoicing App — Technical PRD

Oct 8, 2026 · @Michael

This PRD specifies how to build the invoicing and client management app described in Doc (docs/project-plan.md in the repo): FastAPI, React + TypeScript, PostgreSQL, hosted on Google Cloud Run with PostgreSQL on a free-tier Compute Engine VM, at $0 a month.

## Scope and conventions

This PRD turns the project plan into buildable requirements: behavior, billing math, schema, API, auth, frontend, integrations and deployment. Goals, timeline and risks stay in the plan; this PRD governs technical behavior, and the plan governs scope and dates.

| Convention | Meaning |
| --- | --- |
| US-xx | User story |
| FR-xxx | Functional requirement |
| BR-xx | Billing rule |
| NFR-xx | Non-functional requirement |
| P0 | Required for MVP go-live |
| P1 | Wanted for MVP; may slip one release |
| P2 | Later phase |
| Owner | The business owner, the primary user |
| Admin | The developer account |

"Must" is mandatory, "should" is expected unless there is a stated reason, and "may" is optional. Where a client question is still open, this PRD uses the plan's default and lists it under Assumptions and open decisions.

## User stories

Every P0 story below must pass its acceptance criteria on a phone-width screen (375 px) before go-live.

| ID | As the owner, I want to… | Acceptance criteria | Priority |
| --- | --- | --- | --- |
| US-01 | Log a completed job from my phone | Picking a property and service prefills unit, rate and amount from the active agreement; save creates an unbilled work entry and never creates or sends an invoice by itself; the flow takes under 30 seconds | P0 |
| US-02 | Log a storm for my whole route at once | A new storm records its date and inches and lists every active property with a plowing agreement in route order; salting and shoveling toggles appear only for accounts that have those agreements; pushes over 3 inches carry the per-inch surcharge; saving N checked properties creates their entries in one transaction; a second entry for the same property, service and storm is rejected | P0 |
| US-03 | Start a month's billing and preview it | Pressing Start billing and picking a month (default: last month) shows every account's lines and total from its unbilled work, plus any seasonal fee not yet billed, with warnings for missing emails, $0 totals and rate overrides; nothing is saved; I can exclude accounts and refresh. From the 1st, the dashboard reminds me to start | P0 |
| US-04 | Generate invoices once the preview looks right | Confirming creates one numbered invoice per included account and renders each from my Excel template to PDF; a second preview lists them with their PDFs; I can edit or remove any before sending | P0 |
| US-05 | Send every invoice in a run with one button | Send all shows each recipient and total for confirmation, then emails each invoice from my AOL address to the account's billing addresses; status becomes Sent; a failed send is flagged on the invoice | P0 |
| US-06 | Bill a single job | Selecting unbilled entries for one account (a quoted one-off job, or one push) runs the same preview, generate and send steps for just those entries | P0 |
| US-07 | Record a payment | A payment up to the balance updates balance and status (Partially paid or Paid); an amount above the balance is rejected | P0 |
| US-08 | See who owes me | The dashboard shows total outstanding and how long invoices have gone unpaid: 0–30, 31–60, 61–90 and 90+ days since issue; the buckets sum to the open balances | P0 |
| US-09 | Find a client fast | Typing part of a name, address, email or phone returns matches as I type | P0 |
| US-10 | Sign in securely without hassle | Email and password plus an authenticator code; a trusted phone skips the code for 30 days | P0 |
| US-11 | Void a sent invoice and reissue it | Voiding keeps the record and number, marks the PDF void and returns its work entries to unbilled | P1 |
| US-12 | Give my accountant the numbers | CSV export of invoices, lines and payments for a chosen date range | P1 |
| US-13 | Bill per-event accounts after a storm | Each account is set to monthly or per-event billing; "Bill this storm" previews, generates and sends invoices for every per-event account with unbilled work from that storm; monthly accounts wait for the monthly run | P0 |
| US-14 | Log jobs by voice while driving | Saying "Hey Siri, log a job" and speaking a memo saves it without touching the phone; within a minute the memo appears as draft entries matched to my accounts and services; nothing becomes billable until I confirm; names it can't match are flagged, not guessed | P1 |

## Functional requirements

The MVP needs 22 P0 requirements; the P2 rows are listed only so the schema and API leave room for them.

| ID | Area | Requirement | Priority |
| --- | --- | --- | --- |
| FR-001 | Clients | Create, edit and archive accounts with type, billing mode (monthly or per event), 1–5 billing emails, phone, billing address and notes; an account with history is archived, never deleted | P0 |
| FR-002 | Clients | Case-insensitive partial search across name, address, email and phone | P0 |
| FR-003 | Properties | Each account has one property for now (service address, access notes, route order, active flag); the schema allows more later | P0 |
| FR-004 | Services | Create and edit service types (plowing, salting, shoveling, one-off work) with default unit and rate; archived types stay on past records | P0 |
| FR-005 | Agreements | Each property and service has at most one effective agreement on any date: per push with snowfall surcharge, per visit, or seasonal contract (BR-02–BR-04) | P0 |
| FR-006 | Agreements | A rate change creates a new agreement version from an effective date; existing entries keep their rate | P0 |
| FR-007 | Work log | Create, edit and delete work entries while unbilled; entries on a generated invoice are read-only | P0 |
| FR-008 | Work log | Unit, rate, surcharge and amount prefill from the effective agreement and the storm's inches; an override requires a note | P0 |
| FR-009 | Storms | Create a storm (date, inches) and bulk-create entries for selected properties in one transaction; salting and shoveling offered only for accounts with those agreements | P0 |
| FR-010 | Work log | Unbilled view lists unbilled entries grouped by account with totals | P0 |
| FR-011 | Invoicing | Monthly billing: one owner-started run covers every account with unbilled work in a chosen month (default: last month), whatever its billing mode, so nothing is stranded; read-only preview with warnings and account exclusion, then generate, then send; nothing bills automatically (BR-06, BR-07) | P0 |
| FR-012 | Invoicing | Editing ready (generated, unsent) invoices: change, add, reorder and remove lines; add free-text lines; remove the invoice (voided, keeps its number). The invoice re-renders after each edit | P0 |
| FR-013 | Invoicing | Generate creates numbered invoices for the included accounts and queues their rendering; Send all emails every ready invoice in the run after a recipient confirmation; single invoices can also be sent one at a time | P0 |
| FR-014 | Invoicing | Single-job billing: invoice selected unbilled entries of one account through the same preview, generate and send steps (a quoted one-off job, or one push) | P0 |
| FR-031 | Invoicing | Storm billing: from a storm, bill every per-event account with unbilled work from that storm in one run (preview, generate, send) | P0 |
| FR-015 | Invoicing | Void a sent invoice with a reason; its entries return to unbilled | P1 |
| FR-016 | Invoicing | Resend a sent invoice to its billing emails or another address | P1 |
| FR-017 | Payments | Record payments (date, amount, method, reference); several per invoice; no overpayment | P0 |
| FR-018 | Payments | Delete a payment recorded in error, with the deletion kept in the audit history | P1 |
| FR-019 | Email | Send each invoice from the owner's AOL account with the PDF attached and a BCC copy to him | P0 |
| FR-020 | Email | Record each send's result (sent, or failed with the error); flag failures on the invoice and dashboard | P0 |
| FR-021 | Reporting | Dashboard: outstanding with aging by days since issue, unbilled total, revenue by month, revenue by service type, and from the 1st a card prompting the owner to bill last month | P0 |
| FR-022 | Reporting | Client page with properties, agreements, work, invoices, payments and balance | P0 |
| FR-023 | Reporting | CSV export of invoices, lines and payments for a date range | P1 |
| FR-024 | Settings | Business profile: legal name, address, phone, logo, snowfall surcharge threshold (default 3 inches), remittance text, mail account connection | P0 |
| FR-025 | Import | CLI command imports clients, properties and rates from the Excel template, with a dry-run mode | P0 |
| FR-026 | Audit | Change history on clients, agreements, work entries, invoices and payments, viewable per record | P1 |
| FR-027 | Quotes | Create and send a quote; convert an accepted quote into work entries | P2 |
| FR-028 | Payments | Online pay link on invoices; a payment webhook records the payment | P2 |
| FR-029 | Email | Automatic reminder when an invoice stays unpaid for a set number of days | P2 |
| FR-030 | Access | Crew role limited to logging work on assigned properties | P2 |
| FR-032 | Voice | Accept a voice memo as a transcript (Siri Shortcut) or an audio clip (in-app mic) at POST /voice-logs; respond at once and process in the background | P1 |
| FR-033 | Voice | A Gemini agent on Vertex AI turns each memo into draft work entries, matched only to existing accounts, services and agreements; it may propose a storm with date and inches | P1 |
| FR-034 | Voice | Voice drafts inbox: confirm, edit or discard; confirmed drafts become ordinary work entries priced by the billing module; unmatched items are flagged | P1 |
| FR-035 | Voice | The owner creates and revokes personal voice tokens that work only for POST /voice-logs; stored hashed | P1 |
| FR-036 | Voice | Evaluation set of 20–30 recorded memos with their expected entries, run on every prompt or model change | P1 |

## Billing rules

All billing math lives in one pure-Python module with no database or HTTP calls, so every rule below is unit-testable in isolation.

| ID | Rule |
| --- | --- |
| BR-01 | Money is Python Decimal and NUMERIC(12,2) in Postgres, never float. Each line amount is rounded to cents with ROUND\_HALF\_UP; totals are sums of rounded lines |
| BR-02 | Per push: amount = push rate + surcharge. Surcharge = max(0, storm inches − 3) × the agreement's per-inch rate. The 3-inch threshold is one business setting for every account; extra inches use the storm's recorded depth to one decimal (A-10). The surcharge prints as its own line under the push |
| BR-03 | Per visit (salting, shoveling): quantity × rate, logged per visit, and only for accounts that have that agreement |
| BR-04 | Seasonal contract: one fixed fee for the whole season, billed once as a single line in the first billing that includes the account after the contract starts (A-11). Pushes under a contract are logged at $0 for the record and add no charge |
| BR-05 | Free-form: quoted one-off jobs (gutters, roof repair) carry their own description, quantity and rate |
| BR-06 | Billing scopes: each account is monthly or per event. The monthly run bills every account with unbilled work dated in or before the chosen month, whatever its mode; a storm run bills per-event accounts' unbilled work from that storm; a single-job invoice bills selected entries of one account. Logging work never creates an invoice |
| BR-07 | Billing is owner-started, never scheduled; see the flow below. Late-logged entries dated before the period are picked up by the next billing, so nothing is stranded |
| BR-08 | Line order: date, then service. The surcharge line follows its push |
| BR-09 | Sales tax is included in every rate. Invoices carry no tax line and the app stores no tax rate |
| BR-10 | Number format {client-slug}-{mon-yyyy}-invoice, for example smith-dec-2026-invoice. The month is the month of the work billed. A second or later invoice for the same account and month gets -2, -3 and so on. The slug is the client name in lowercase with anything other than letters and digits turned into hyphens, cut to 30 characters; it is set when the account is created and editable. Numbers are assigned at generation, never at preview, under a row lock on (account, month); a voided number is never reused |
| BR-11 | Issue date = generation date. There are no payment terms and no due date |
| BR-12 | Status: Partially paid when 0 < paid < total; Paid when paid = total. There is no Overdue status; unpaid invoices age from their issue date (0–30, 31–60, 61–90, 90+ days) |
| BR-13 | Void is allowed for a Ready or Sent invoice with no payments. It keeps the number, releases its entries and any seasonal fee to unbilled, and re-renders the PDF marked VOID |
| BR-14 | Any rate override stores the agreement rate, the new rate and the owner's note |

```mermaid
flowchart TD
  M[Month<br/>every account] --> P
  S[Storm<br/>per-event accounts] --> P
  J[Single job<br/>selected entries] --> P
  P[Preview<br/>calculated, nothing saved] --> C{Looks right?}
  C -->|no| D[Fix entries or exclude<br/>accounts, then refresh]
  D --> P
  C -->|yes| E[Generate<br/>numbered invoices]
  E --> F[Excel filled, PDF converted<br/>in the background]
  F --> G[Second preview<br/>edit or remove invoices]
  G --> H[Send all<br/>confirm recipients]
  H --> I[One email task<br/>per invoice]
```

All three scopes run the same billing code, so preview and generated totals always match. The preview returns a token tied to the data it read; if any entry or agreement changed since, generation returns 409 and asks for a fresh preview. Generation processes each account in its own transaction and is idempotent: running the same month or storm again picks up only work not yet invoiced.

## Data schema

The database enforces the billing invariants itself (one agreement per date, one storm entry per property, one billing pointer per entry), so a bug in the app cannot double-bill.

Conventions: bigint identity primary keys; created\_at and updated\_at as timestamptz; money NUMERIC(12,2); quantities NUMERIC(8,2); enums as text with CHECK constraints (Python StrEnum through SQLAlchemy); SQLAlchemy 2.0 models with Alembic migrations; foreign keys ON DELETE RESTRICT. Extensions: pg\_trgm for search, btree\_gist for the agreement exclusion constraint. A Postgres trigger on each audited table writes the old and new row to audit\_log, taking the acting user from a per-transaction setting (SET LOCAL app.user\_id).

| Table | Key columns | Constraints and indexes |
| --- | --- | --- |
| business\_settings | legal\_name, address, phone, email, logo\_object, surcharge\_threshold\_inches NUMERIC(4,1) (default 3.0), remittance\_text, sender\_email (mail credentials live in Secret Manager) | Singleton: CHECK (id = 1) |
| app\_user | email, password\_hash (Argon2), role (owner, admin, bookkeeper, crew), totp\_secret (encrypted), totp\_confirmed\_at, is\_active, password\_changed\_at | Unique lower(email) |
| auth\_session | user\_id, token\_hash, created\_at, last\_seen\_at, expires\_at, reauth\_at, ip, user\_agent | Unique token\_hash; index on (user\_id, expires\_at); deleted on logout and password change |
| recovery\_code | user\_id, code\_hash, used\_at | Index on user\_id |
| trusted\_device | user\_id, token\_hash, expires\_at, last\_used\_at | Unique token\_hash |
| login\_attempt | email, ip, succeeded, attempted\_at | Index on (email, ip, attempted\_at) for the lockout check |
| client | display\_name, slug, kind (residential, commercial), billing\_mode (monthly, per\_event), billing\_emails text\[\], phone, billing address, notes, archived\_at | Unique slug; CHECK 1–5 billing emails; trigram GIN indexes on name, phone and address |
| property | client\_id, label, service address, access\_notes, route\_order, active | Index on client\_id; index on route\_order where active |
| service\_type | name, category (plowing, salting, shoveling, one\_off), default\_unit (push, visit, job), default\_rate, archived\_at | Unique on lower(name) |
| agreement | property\_id, service\_type\_id, pricing\_model (per\_push, per\_visit, seasonal), rate, surcharge\_per\_inch, season\_fee, effective\_from, effective\_to, season\_billed\_line\_id | CHECK required fields per model (per\_push needs rate and surcharge\_per\_inch; seasonal needs season\_fee); EXCLUDE USING gist on property, service and daterange(effective\_from, effective\_to) so versions never overlap; unique season\_billed\_line\_id |
| snow\_event | event\_date, inches NUMERIC(4,1), notes | Index on event\_date |
| work\_entry | property\_id, service\_type\_id, agreement\_id, snow\_event\_id, work\_date, quantity, unit, unit\_rate, base\_amount, surcharge\_inches, surcharge\_amount, amount, original\_rate, override\_note, billed\_line\_id, created\_by | Unique (property, service, snow\_event) where snow\_event\_id is set; unique billed\_line\_id; partial index on (property\_id, work\_date) where unbilled |
| invoice | number, client\_id, kind (monthly, storm, single), period\_month (first day of the month billed), snow\_event\_id, status (ready, sent, partially\_paid, paid, void), render\_status (pending, ready, failed), issue\_date, total, amount\_paid, version, xlsx\_object, pdf\_object, sent\_at, voided\_at, void\_reason, billing\_run\_id | Unique number; unique (client\_id, period\_month) where kind = monthly and status ≠ void; CHECK amount\_paid ≤ total; index on (status, issue\_date) |
| invoice\_number\_sequence | client\_id, period\_month, last\_suffix | Primary key (client\_id, period\_month); row locked FOR UPDATE while numbering |
| invoice\_line | invoice\_id, position, property\_id, service\_type\_id, description, work\_date, quantity, unit, unit\_rate, amount, source\_work\_entry\_id, source\_agreement\_id (seasonal fee) | Unique (invoice\_id, position), deferrable for reordering |
| payment | invoice\_id, received\_on, amount, method (check, cash, zelle, card, ach, other), reference, note, recorded\_by | CHECK amount > 0; index on invoice\_id |
| email\_message | invoice\_id, to\_addresses text\[\], status (queued, sent, failed), attempts, sent\_at, error | Index on (invoice\_id, status) |
| billing\_run | kind (monthly, storm, single), period\_month, snow\_event\_id, status (generated, sending, sent, partial, failed), preview\_hash, excluded\_client\_ids, created\_by, generated\_at, sent\_at, invoices\_generated, invoices\_sent, errors jsonb | Index on period\_month |
| audit\_log | table\_name, row\_id, action (insert, update, delete), old\_row jsonb, new\_row jsonb, changed\_by, changed\_at | Written only by triggers; index on (table\_name, row\_id, changed\_at) |
| voice\_token | user\_id, name, token\_hash, created\_at, last\_used\_at, revoked\_at | Unique token\_hash; valid only for POST /voice-logs |
| voice\_log | user\_id, source (shortcut, in\_app), transcript, audio\_object, status (received, processing, drafted, failed), model, input\_tokens, output\_tokens, error, created\_at | Index on (status, created\_at); audio deleted after 30 days |
| voice\_draft | voice\_log\_id, property\_id, service\_type\_id, work\_date, quantity, snow\_event\_id, proposed\_storm\_inches, note, confidence, flagged\_reason, status (pending, confirmed, discarded), work\_entry\_id | Index on status; unique work\_entry\_id |

work\_entry.billed\_line\_id is the live billing pointer, cleared on void; invoice\_line.source\_work\_entry\_id is the permanent history link. invoice.amount\_paid is updated in the same transaction as each payment, with the invoice row locked.

## API specification

A versioned JSON API under /api/v1, built with FastAPI; its OpenAPI schema generates the frontend's TypeScript client, so the contract is enforced at build time.

Common rules:

- Authentication is the session cookie plus the starlette-csrf token header on every write; the exceptions are the Cloud Tasks endpoints, which verify Google's OIDC token, and POST /voice-logs, which also accepts a voice token.
- Lists take limit (default 50, max 200) and offset, and return items plus a total count.
- Errors return a JSON body of code, message and per-field errors, with 400 for validation, 403 for permissions, 404 for missing records and 409 for state conflicts.
- Unsent invoices carry a version number; a write with a stale version returns 409 instead of overwriting.
- OpenAPI docs are served at /api/v1/docs to Admin only.

| Method | Path | Purpose | Roles |
| --- | --- | --- | --- |
| GET, POST | /clients | Search and list (q, kind, archived), create | Owner, Admin |
| GET, PATCH | /clients/{id} | Detail with balance, update | Owner, Admin |
| POST | /clients/{id}/archive | Archive a client | Owner, Admin |
| GET, POST | /clients/{id}/properties | List, add properties | Owner, Admin |
| PATCH | /properties/{id} | Update address, notes, route order, active | Owner, Admin |
| GET, POST | /service-types | List, create | Owner, Admin |
| PATCH | /service-types/{id} | Update or archive | Owner, Admin |
| GET, POST | /properties/{id}/agreements | List versions, create | Owner, Admin |
| POST | /agreements/{id}/supersede | New version from an effective date | Owner, Admin |
| GET | /route | Active properties in route order for a service, for storm entry | Owner, Admin |
| GET, POST | /work-entries | List (unbilled, client, date range), create with prefill | Owner, Admin |
| PATCH, DELETE | /work-entries/{id} | Edit or delete while unbilled; 409 otherwise | Owner, Admin |
| GET, POST | /snow-events | List, create a storm | Owner, Admin |
| POST | /snow-events/{id}/entries | Bulk-create entries for selected properties | Owner, Admin |
| POST | /billing/preview | Calculate invoices without saving for one scope: a month (every account), a storm (per-event accounts) or selected entries of one account; returns lines, totals, warnings and a preview token | Owner, Admin |
| POST | /billing-runs | Generate invoices from a preview token, minus excluded accounts; 409 if work changed since the preview | Owner, Admin |
| GET | /billing-runs, /billing-runs/{id} | Run history; one run's invoices with PDF and send status (the second preview) | Owner, Admin |
| POST | /billing-runs/{id}/send | Send every ready invoice in the run | Owner, Admin |
| GET | /invoices | List (status, client, period, kind, days unpaid) | Owner, Admin |
| GET, PATCH | /invoices/{id} | Detail; edit an unsent invoice's header fields | Owner, Admin |
| POST | /invoices/{id}/lines | Add a line to an unsent invoice | Owner, Admin |
| PATCH, DELETE | /invoice-lines/{id} | Edit or remove a line on an unsent invoice | Owner, Admin |
| POST | /invoices/{id}/send | Send one ready invoice | Owner, Admin |
| POST | /invoices/{id}/void | Void with reason | Owner, Admin |
| POST | /invoices/{id}/resend | Re-email a sent invoice, optionally to another address | Owner, Admin |
| GET | /invoices/{id}/pdf | Redirect to a short-lived signed URL | Owner, Admin |
| GET, POST | /invoices/{id}/payments | List, record a payment | Owner, Admin |
| DELETE | /payments/{id} | Remove a payment entered in error | Owner, Admin |
| GET | /dashboard | Outstanding, aging buckets, unbilled total, month to date, failed sends, billing reminder | Owner, Admin |
| GET | /reports/revenue | Revenue by month or service for a date range | Owner, Admin |
| GET | /exports/{invoices, invoice-lines, payments}.csv | CSV for a date range | Owner, Admin |
| GET, PATCH | /settings | Business profile and invoice settings | Owner, Admin |
| GET | /health | Liveness and database check for the uptime monitor | Public, no data returned |
| POST | /internal/tasks/render-pdf | Cloud Tasks target that fills one invoice's Excel file, converts it to PDF through Gotenberg and stores both | Cloud Tasks OIDC token |
| POST | /internal/tasks/send-invoice | Cloud Tasks target that sends one invoice email | Cloud Tasks OIDC token |

Auth endpoints live under /api/v1/auth and come from the in-house auth module:

| Method | Path | Purpose | Roles |
| --- | --- | --- | --- |
| POST | /auth/login | Email and password; returns whether a TOTP code is still needed | Public, rate-limited |
| POST | /auth/login/totp | TOTP or recovery code, optional trust-this-device; starts the session | Public, after step one |
| POST | /auth/logout | Ends the session | Signed in |
| GET | /auth/session | Current user, role and whether re-authentication is fresh | Signed in |
| POST | /auth/totp/enroll, /auth/totp/confirm | Start and confirm authenticator setup; returns recovery codes once | Signed in |
| POST | /auth/reauthenticate | Password or code; marks the session fresh for 10 minutes | Signed in |
| POST | /auth/password/reset-request, /auth/password/reset | Email a signed reset link; set a new password | Public, rate-limited |
| POST | /auth/users | Create a user and email a set-password link | Admin |

## Authentication and authorization

Login is a small in-house auth module built only on vetted libraries (pwdlib with Argon2, pyotp, starlette-csrf), with mandatory TOTP two-factor for Owner and Admin; permissions are role-based and checked on every API route.

| Requirement | Specification |
| --- | --- |
| Accounts | Self sign-up disabled; Admin creates accounts and sends a set-password link |
| Login | Email and password, then an authenticator-app code; recovery codes issued at enrollment |
| Two-factor | Required for Owner and Admin; a user without it is sent to enrollment before any other page |
| Trusted device | A signed trusted-device cookie, recorded hashed in trusted\_device, skips the code on that device for 30 days |
| Session | Random session token in an HttpOnly cookie, stored hashed in auth\_session; 30-day sliding expiry; all sessions revoked on password change |
| Re-authentication | Password or code within the last 10 minutes before voiding, changing settings, password or two-factor |
| Lockout | login\_attempt table: 5 failures lock that email and IP for 15 minutes; client IP read from Cloud Run's X-Forwarded-For |
| Cookies | Secure; session cookie HttpOnly; SameSite=Lax; starlette-csrf double-submit token on every write; TrustedHostMiddleware limited to the app host; uvicorn --proxy-headers trusts Cloud Run's X-Forwarded-For and X-Forwarded-Proto |
| Passwords | Minimum 12 characters, checked against a common-password list; hashed with Argon2 (pwdlib) |

| Capability | Owner | Admin | Bookkeeper (P2) | Crew (P2) |
| --- | --- | --- | --- | --- |
| View clients and properties | Yes | Yes | Yes | Assigned only |
| Edit clients, properties, agreements, rates | Yes | Yes | No | No |
| Log work and storms | Yes | Yes | No | Assigned only |
| Generate, edit and send invoices | Yes | Yes | No | No |
| Void invoices | Yes, re-auth | Yes, re-auth | No | No |
| Record payments | Yes | Yes | Yes | No |
| Dashboard, reports, exports | Yes | Yes | Yes | No |
| Business settings | Yes, re-auth | Yes, re-auth | No | No |
| Manage users, admin console (sqladmin) | No | Yes | No | No |
| Log jobs by voice, review voice drafts | Yes | Yes | No | No |

Enforcement sits in a role dependency on each FastAPI router, and an automated test calls every endpoint as every role against this matrix.

## Frontend

A React + TypeScript single-page app built with Vite and React Router, served by FastAPI as static files with an index.html fallback for client-side routes, designed phone-first: every P0 screen is built at 375 px wide first, then widened for tablet and laptop.

| Route | Screen | Key elements | Priority |
| --- | --- | --- | --- |
| /login, /login/code | Sign in | Email and password, then the authenticator code with a trust-this-device checkbox | P0 |
| / | Dashboard | Outstanding with aging buckets, unbilled total, revenue by month and service, failed-send alerts, reminder to bill last month | P0 |
| /log | Log work | Recent properties first, then search; service buttons; prefilled rate; one-tap save | P0 |
| /storms/new, /storms/{id} | Storm entry | Date and inches, then the route as a checklist: a plow toggle per property, plus salting and shoveling toggles only where the account has them; "Bill this storm" for per-event accounts | P0 |
| /work | Work entries | Unbilled by default, filters by client and dates, "Bill selected" to invoice a single job | P0 |
| /clients, /clients/{id} | Clients | Search as you type; detail tabs for properties, agreements, work, invoices, payments | P0 |
| /billing, /billing/{run id} | Billing | Start billing with a month picker; preview with per-client lines, warnings and exclude toggles; Generate; then the generated invoices with PDF previews, edits, and Send all behind a recipient confirmation | P0 |
| /invoices, /invoices/{id} | Invoices | Status filters, PDF preview, send status, record payment, void, resend | P0 |
| /settings | Settings | Business profile, invoice settings, service catalog | P0 |
| /reports | Reports | Revenue by month and service, CSV exports | P1 |
| /voice-drafts | Voice drafts | Drafts from voice memos beside their transcripts; confirm all, edit or discard; a large mic button on /log for recording when parked | P1 |

| Concern | Requirement |
| --- | --- |
| Layout | Bottom tab bar on phones (Dashboard, Log, Storm, Billing, More); sidebar at 1024 px and up |
| Touch | Tap targets at least 48 px, sized for gloves; primary action reachable by thumb |
| Data | TanStack Query for server state; typed client from openapi-typescript and openapi-fetch, generated from the OpenAPI schema; optimistic update when logging work |
| Forms | React Hook Form with Zod schemas; server field errors shown inline |
| UI kit | Mantine components, including its date pickers and charts |
| Formatting | Money via Intl.NumberFormat in USD; dates shown in America/New\_York |
| Install | Web app manifest so it can be added to the home screen (P1); offline logging (P2) |
| Accessibility | WCAG 2.1 AA on P0 screens: labels, focus order, contrast |
| Browsers | Last two versions of iOS Safari, Chrome on Android, and desktop Chrome, Edge and Safari |

## Integrations

Generation commits numbered invoices first; Cloud Tasks then fills each Excel file and converts it to PDF, and emails go out only when the owner presses Send, so a slow converter or mail server never blocks billing.

```mermaid
sequenceDiagram
  participant O as Owner
  participant W as Cloud Run web
  participant DB as Postgres VM
  participant Q as Cloud Tasks
  participant G as Gotenberg (PDF)
  participant S as Cloud Storage
  participant M as AOL mailbox
  O->>W: Generate from preview
  W->>DB: Lock sequence, number invoices, freeze lines
  W->>Q: Enqueue one render task per invoice
  Q->>W: Render task
  W->>W: Fill Excel template (openpyxl)
  W->>G: Convert .xlsx to PDF
  W->>S: Store .xlsx and PDF
  O->>W: Send all, recipients confirmed
  W->>Q: Enqueue one send task per invoice
  Q->>W: Send task
  W->>M: Send email with PDF, BCC owner
  W->>DB: Record sent or failed
```

| Integration | Specification |
| --- | --- |
| Mail account | The API sends through the owner's AOL mailbox with aiosmtplib: smtp.aol.com, port 465 (SSL), his full AOL address as the username, and an AOL app password generated under Account Security. Mail must go through AOL's own server so it passes AOL's sender checks. Each invoice is BCC'd to him as his copy |
| Message format | Subject "Invoice {number} from {business}"; HTML and plain-text bodies; attachment {number}.pdf |
| Sending | One Cloud Tasks task per invoice, enqueued when the owner presses Send. The task endpoint sends and records the result; failures retry with backoff, up to 5 attempts; a message already sent is never re-sent. The queue sends one at a time, a few seconds apart, to stay under AOL's sending limits |
| Bounces | No delivery webhooks; bounce notices arrive in his AOL inbox. A send that fails outright is flagged on the invoice and dashboard |
| Invoice file | openpyxl fills the owner's Excel template (kept in the repo) with values computed by the billing module, never formulas, so totals can't come out blank or stale. The template has enough line rows for his busiest month (at least 25); an invoice with more lines is flagged instead of truncated |
| PDF conversion | The .xlsx is posted to a private Gotenberg service (LibreOffice behind an HTTP API) on Cloud Run, which returns the PDF. One Cloud Tasks task per invoice after generation and again after any edit before sending. The template sets its print area and fits to one page wide, and uses fonts the Gotenberg image already ships (change any Calibri to a metric-compatible font such as Carlito, or to Liberation Sans). Voided invoices re-render with VOID in a template cell |
| File storage | Private Cloud Storage bucket with uniform access; objects at invoices/{year}/{number}.xlsx and .pdf; served through V4 signed URLs valid for 15 minutes; google-cloud-storage client |
| URL signing on Cloud Run | No key files: signing uses the IAM signBlob API, so the runtime service account needs Service Account Token Creator on itself |
| Excel import | python -m app.cli import-clients \<file> --dry-run (Typer + openpyxl); matches existing clients on normalized name and address so re-runs update instead of duplicating; prints created, updated and skipped rows |
| Error monitoring | Sentry SDK in FastAPI and React on Sentry's free plan, with send\_default\_pii off |

## Voice logging (P1)

After launch, the owner can log jobs by voice while driving: a Gemini agent on Vertex AI turns each memo into draft work entries, and nothing is billable until he confirms them. The agent only extracts; the billing module still does all pricing.

```mermaid
sequenceDiagram
  participant O as Owner (hands-free)
  participant P as Phone (Siri Shortcut or app)
  participant W as Cloud Run web
  participant Q as Cloud Tasks
  participant V as Gemini on Vertex AI
  participant DB as Postgres VM
  O->>P: "Hey Siri, log a job" + memo
  P->>W: POST /voice-logs (transcript or audio)
  W->>DB: Save voice log
  W-->>P: "Got it"
  W->>Q: Enqueue processing task
  Q->>W: Process task
  W->>V: Memo + tool definitions
  V->>W: Tool calls (accounts, agreements, storm)
  W->>DB: Run tools, save draft entries
  O->>W: Later, when parked: review drafts
  W->>DB: Confirmed drafts become work entries
```

| Component | Specification |
| --- | --- |
| Capture on iPhone | Siri Shortcut "Log a job": Dictate Text (Apple's on-device dictation), then Get Contents of URL posting the transcript to /api/v1/voice-logs with the voice token. Fully hands-free |
| Capture on Android or in the app | A large mic button on /log records audio with the browser's MediaRecorder and uploads it; Gemini transcribes the audio in the same call that extracts the entries. Hands-free capture on Android depends on Google Assistant support on his phone (A-12) |
| Model | Gemini Flash on Vertex AI, called with the google-genai SDK in Vertex mode from a US region; temperature 0; function calling, then a structured output schema for the final drafts |
| Access to Vertex AI | run-web's service account holds the Vertex AI User role, so there is no API key. Under Google Cloud's terms, Vertex AI does not use the prompts or data to train its models |
| Agent tools | search\_properties(text), using the trigram search; get\_agreements(property\_id); find\_storm(date) and propose\_storm(date, inches); propose\_entries(list of property, service, date, quantity, note and confidence) |
| Guardrails | Tools accept only IDs returned by earlier tool calls; the agent never sets rates or amounts; at most 8 tool calls per memo; anything it cannot match confidently becomes a flagged draft holding the words it heard; one memo per voice log |
| Review | /voice-drafts lists drafts beside the transcript; confirm all, edit or discard. Confirming creates ordinary work entries, priced by the billing module and bound by every work-entry rule (one entry per property, service and storm; a note for any override) |
| Retention | The transcript stays with the voice log; uploaded audio is deleted after 30 days |
| Evaluation | 20–30 recorded memos with the entries each should produce, run on every prompt or model change; reports the match rate per memo and per entry |
| Optional | Build the agent with Google's Agent Development Kit (ADK), still running inside invoicing-web; Vertex AI Agent Engine is not used |
| Safety | Logging never requires looking at the screen; nothing asks for review while a memo is being recorded |
| Cost | Vertex AI charges per token: a few cents a month at this volume |

Voice endpoints, under /api/v1:

| Method | Path | Purpose | Roles |
| --- | --- | --- | --- |
| POST | /voice-logs | Accept a transcript or an audio clip; returns 202 at once | Voice token or Owner session |
| GET | /voice-drafts | Drafts waiting for review, with their transcripts | Owner, Admin |
| POST | /voice-drafts/confirm | Confirm selected drafts into work entries | Owner, Admin |
| PATCH, DELETE | /voice-drafts/{id} | Edit or discard a draft | Owner, Admin |
| GET, POST, DELETE | /voice-tokens | List, create (shown once) and revoke voice tokens | Owner, re-auth |
| POST | /internal/tasks/process-voice-log | Cloud Tasks target that runs the agent on one voice log | Cloud Tasks OIDC token |

## Infrastructure and deployment

One GCP project in us-east1 hosts staging and production side by side, separated by Cloud Run service, database, bucket, queue and secrets. Resources are defined in Terraform (P1); a documented gcloud bootstrap script is acceptable for the MVP.

| Resource | Names | Configuration |
| --- | --- | --- |
| Cloud Run service | invoicing-web, invoicing-web-staging | 1 vCPU, 1 GiB, concurrency 20, min 0, max 2 instances, 300 s request timeout, startup CPU boost, request-based billing; Direct VPC egress to the default subnet, private ranges only |
| Cloud Run service | invoicing-pdf (shared by both environments) | Public gotenberg/gotenberg:8 image deployed straight from Docker Hub, so nothing is stored in Artifact Registry; 2 GiB, min 0, max 1 instance; internal ingress and IAM-authenticated, invocable only by run-web |
| Cloud Run jobs | invoicing-migrate, invoicing-backup (per environment) | Same image as the service; the migrate job runs alembic upgrade head; 15-minute task timeout; 1 retry; the backup job runs pg\_dump and uploads to the backups bucket |
| Cloud Scheduler | db-backup-nightly | 02:00 America/New\_York runs the backup job; billing is never scheduled |
| Cloud Tasks | invoice-render, invoice-email, voice-log (per environment) | invoice-render up to 2 at a time; invoice-email 1 at a time, paced for AOL's limits; voice-log up to 2 at a time; 5 attempts; OIDC token to the task endpoint |
| Compute Engine | invoicing-db (e2-micro) | us-east1, Container-Optimized OS, 30 GB standard persistent disk, reserved internal IP; postgres:17 container with data on the disk; databases app\_prod and app\_staging with separate users; tuned for 1 GB of RAM |
| VPC firewall | allow-pg-from-run, allow-ssh-iap | Port 5432 only from the Cloud Run egress subnet; port 22 only from IAP's range 35.235.240.0/20; nothing else inbound |
| Domain mapping | invoices.mjduleba.com → invoicing-web | Google-managed certificate; staging stays on its run.app address |
| Cloud Storage | invoicing-files-prod, invoicing-files-staging, invoicing-db-backups | Uniform access, public access prevention, versioning; dumps deleted after 90 days; total under the 5 GB free |
| Secret Manager | app-secrets-prod, app-secrets-staging | One JSON secret per environment (session signing key, TOTP encryption key, database password, AOL app password, Sentry DSN), exposed as environment variables; two versions, under the six free |
| Artifact Registry | invoicing (Docker) | Images tagged with the git commit SHA; cleanup policy keeps the last few images to stay under the 0.5 GB free |
| Service accounts | run-web, run-jobs, scheduler-invoker, github-deployer | Least privilege: Secret Accessor, Object Admin on its own bucket, Cloud Tasks Enqueuer, Token Creator on itself, Run Invoker on invoicing-pdf and Vertex AI User (run-web only); deployer authenticates through Workload Identity Federation |
| Monitoring | Uptime check, alert policies, budget | /api/v1/health every 5 minutes, including a database check; alerts on 5xx spikes, failed tasks or jobs and missed backups; billing budget alert at $1 |

The container is a multi-stage build: Node builds the React app, then a python:3.15-slim image installs dependencies, copies in the built frontend and runs uvicorn on $PORT with proxy headers on. The API reaches Postgres at the VM's reserved internal IP over Direct VPC egress; /api/v1/health checks the database connection.

```mermaid
flowchart LR
  A[Pull request] --> B[CI checks<br/>lint, types, tests]
  B --> C[Merge to main]
  C --> D[Build image<br/>push to registry]
  D --> E[Migrate + deploy<br/>staging]
  E --> F[Smoke and E2E<br/>on staging]
  F --> G[Manual approval]
  G --> H[Migrate + deploy<br/>production]
```

GitHub Actions runs the pipeline; CI checks are ruff, mypy, pytest, ESLint, tsc, Vitest and gitleaks. Migrations run as a job before traffic shifts, so they must be backward compatible with the running revision. Rollback is a traffic switch to the previous Cloud Run revision.

## Non-functional requirements

Targets are sized for one business of about 100 clients; each has a measure that can be checked before go-live.

| ID | Category | Requirement | Measure |
| --- | --- | --- | --- |
| NFR-01 | Performance | Warm API responses | p95 under 500 ms |
| NFR-02 | Performance | Screens usable on a phone connection | Interactive under 2 s warm; under 5 s on a cold start |
| NFR-03 | Performance | Billing preview and generation | For 150 clients: preview under 10 s, generation under 30 s, all PDFs ready within 5 minutes |
| NFR-04 | Availability | Best effort; a single database VM has no SLA | Uptime check every 5 minutes with alerting |
| NFR-05 | Durability | Recovery from data loss or corruption | Recovery point of 24 hours via nightly dumps (WAL archiving can shrink it later); restored within 4 hours |
| NFR-06 | Correctness | Billing totals always reconcile | Invoice total = sum of lines on every invoice, checked by tests and a nightly query |
| NFR-07 | Security | Common web risks covered | OWASP ASVS level 1 checklist passed; Dependabot on; no secrets in the repo |
| NFR-08 | Privacy | Client personal data stays out of telemetry | No names, emails or addresses in logs or Sentry events |
| NFR-09 | Retention | Financial records never hard-deleted | Archive and void only; history kept for every audited model |
| NFR-10 | Accessibility | Core flows usable by everyone | WCAG 2.1 AA on P0 screens |
| NFR-11 | Cost | Hosting stays at $0 | $0 hosting within GCP free tiers, plus a few cents a month of Vertex AI usage; budget alert at $1 |
| NFR-12 | Maintainability | Code a second developer can pick up | Strict type checks on the billing module and frontend; README and runbook in the repo |
| NFR-13 | Observability | Every request traceable | JSON logs in Cloud Logging with a request ID and user ID on each line |

## Testing and release acceptance

The billing module carries the heaviest testing, because an invoice error costs real money and the owner's trust with his clients.

| Layer | Tooling | Scope | Gate |
| --- | --- | --- | --- |
| Billing unit tests | pytest, Hypothesis | Every pricing model, the snowfall surcharge at and around 3 inches, seasonal fees billed once, rounding, numbering suffixes; property-based checks that totals always reconcile | 100% branch coverage of the billing module; required in CI |
| API tests | pytest with httpx against real Postgres in CI | Every endpoint, validation, state conflicts, the full role-permission matrix, and auth attacks (lockout, CSRF, session expiry, 2FA bypass) | Required in CI |
| Concurrency tests | pytest with parallel transactions | Two simultaneous generations never share a number; generating the same month twice never duplicates invoices; preview and generated totals match | Required in CI |
| Frontend tests | Vitest, Testing Library | Forms, validation messages, money and date formatting | Required in CI |
| End-to-end | Playwright on staging | Login with 2FA, log work, storm entry, bill a storm, bill a single job, start billing, preview, generate, send all (to test inboxes), record payment, void | Required before production deploy |
| Device check | Owner's own phone | Log work and storm entry outdoors, gloves on | Before go-live |
| Voice agent eval | pytest against Vertex AI | 20–30 recorded memos with the entries each should produce; match rate per memo and per entry | Run on every prompt or model change; at least 90% of entries match before release |

Release acceptance for go-live:

- [ ] Every P0 requirement passes its acceptance criteria
- [ ] A parallel run reproduces one real month of Excel invoices to the cent for every client
- [ ] A restore from the latest nightly dump onto a fresh VM is rehearsed and verified
- [ ] Test invoices sent from his AOL account land in Gmail and Outlook inboxes, not spam
- [ ] A forced task failure and a missed backup each trigger an alert
- [ ] The billing budget alert is configured
- [ ] The owner completes log, storm, review, send and payment on his phone without help
- [ ] No open severity-1 bugs

## Assumptions and open decisions

The PRD is buildable now on the defaults below; the A-rows change only data and rules, not architecture, if the owner answers differently.

| ID | Topic | Decision or default | Settled by |
| --- | --- | --- | --- |
| A-01 | Snow pricing | Decided: seasonal contracts and per-push rates; a push over 3 inches adds a per-inch surcharge (BR-02) | Owner |
| A-02 | Invoice grouping | Decided: every account is separate, one property and one invoice per account | Owner |
| A-03 | Payment terms | Decided: no payment terms, no due dates, no late fees | Owner |
| A-04 | Sales tax | Decided: included in every rate; no tax line | Owner |
| A-05 | Invoice numbers | Decided: {client-slug}-{mon-yyyy}-invoice, with -2, -3 for later invoices in the same month (BR-10) | Owner |
| A-06 | Seasonal contracts | Decided: one fixed fee for the whole season, billed once | Owner |
| A-07 | Voiding | Only when no payment is recorded | First real refund case |
| A-08 | What Send all sends | Only the invoices generated in that run; past-due invoices are not re-sent (reminders are P2) | Owner |
| A-09 | Mail provider | Decided: owner's personal AOL account over SMTP with an app password | Owner |
| A-10 | Surcharge inches | Extra inches use the storm's recorded depth to one decimal: 4.5 inches charges 1.5 inches | Owner, to confirm |
| A-11 | When the seasonal fee is billed | Included automatically in the first billing that covers the account after the contract starts | Owner, to confirm |
| D-01 | Email delivery | Sent from the owner's AOL account; no email provider, no delivery webhooks; BCC copy to him | Decided |
| D-02 | App URL | invoices.mjduleba.com through Cloud Run domain mapping; run.app as the fallback. If the business later wants its own domain, the address changes once | Decided |
| D-03 | Background work | Cloud Tasks renders invoices and sends emails; request-based Cloud Run cannot work in the background, so FastAPI BackgroundTasks are not used | Decided |
| D-04 | Project layout | One GCP project; staging and production share the database VM with separate databases | Revisit if outside users or compliance need isolation |
| D-05 | Infrastructure as code | gcloud bootstrap script for the MVP, Terraform as P1 | Developer |
| D-06 | Billing trigger | Owner-started only: preview, generate, send; nothing is scheduled | Decided |
| D-07 | Database hosting | PostgreSQL 17 in Docker on the free e2-micro VM instead of Cloud SQL; nightly dumps now, WAL archiving later | Decided |
| D-08 | Cost target | $0 hosting within GCP free tiers; voice logging on Vertex AI adds a few cents a month; $1 budget alert | Decided |
| D-09 | Application stack | FastAPI + SQLAlchemy + Alembic and React instead of Django and Svelte; auth, admin console and audit trail assembled from libraries, with auth as a small in-house module | Decided |
| D-10 | Invoice rendering | openpyxl fills the owner's Excel template; a Gotenberg (LibreOffice) service on Cloud Run converts it to PDF. Replaces WeasyPrint | Decided |
| D-11 | Billing scopes | Each account bills monthly or per event; the owner can bill a month, a storm or a single job | Decided |
| A-12 | Owner's phone | iPhone, for hands-free capture through a Siri Shortcut; on Android, the in-app mic button, plus Google Assistant where the phone allows | Owner |
| D-12 | Voice agent | Gemini on Vertex AI with function calling and structured output; drafts always need the owner's confirmation; Google's Agent Development Kit is optional | Decided |
| D-13 | Health check path | /api/v1/health instead of /healthz: Cloud Run reserves some paths ending in z, so /healthz never reaches the container | Decided |
