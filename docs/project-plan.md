# Service Invoicing & Client Management App — Project Plan

Sep 23, 2026 · @Michael

## Overview

Replace the monthly Excel-and-email routine with a web app that turns logged work into reviewed, emailed invoices, backed by one database of clients, properties, rates and payments. The client is a single-owner LLC whose main line is snow plowing, plus gutter cleaning, roof repair and other quoted jobs.

Today each invoice is built by hand from an Excel template, services are typed in per client, and the file is emailed manually. Nothing ties a completed job to a bill, so missed charges and late payments are easy to lose track of.

| Objective | Success looks like |
| --- | --- |
| Make monthly billing a few clicks | Bill a whole month, one storm or a single job in three steps: preview, generate, send |
| One source of truth | Every client, property, rate, invoice and payment lives in Postgres, not spreadsheets |
| No unbilled work | Every logged job lands on exactly one invoice or shows up as unbilled |
| Know who owes what | Outstanding balances and aging visible at a glance |
| Usable from the truck | Logging a completed plow visit takes under 30 seconds on a phone |

Off-the-shelf tools (Jobber, QuickBooks invoicing, Invoice Ninja) cover parts of this; a custom build earns its keep through snow-specific workflows, no per-user fees and full data ownership.

## Scope

The MVP covers the full loop from logging work to getting paid, with nothing else; everything that is not needed to send the first real invoice waits for a later phase.

| Area | MVP (before first plow-season billing) | Later |
| --- | --- | --- |
| Access | Login, 2FA, password reset | Bookkeeper and crew roles |
| Clients | Clients, multiple properties per client, notes, import from Excel | Client self-service portal |
| Services | Service catalog, per-client pricing agreements | Quotes/estimates that convert to jobs |
| Work logging | Quick-add from phone, storm bulk check-off, unbilled list | Voice logging while driving (Gemini on Vertex AI), photo proof of service, weather-API storm detection, offline mode (PWA) |
| Invoicing | Owner-started billing for a month, a storm or a single job (preview, generate, send); invoices filled into his Excel template and emailed as PDF | Automated reminders for unpaid invoices |
| Payments | Manual recording (check, cash, Zelle), paid/partial status | Online card/ACH pay link (e.g. Stripe) |
| Reporting | Home dashboard, CSV export for the accountant | Season and per-storm analytics, QuickBooks export |

Out of scope entirely: payroll, expense and materials tracking, general-ledger bookkeeping and tax filing. The app exports clean data for the accountant instead.

## Users, roles and login

Launch with two accounts (owner and developer/admin) behind email-and-password login plus two-factor authentication. Roles are modeled from day one so a bookkeeper or crew member can be added later without a rewrite.

| Role | Who | Can do | Phase |
| --- | --- | --- | --- |
| Owner | The business owner | Everything in the app, including sending invoices and editing settings | MVP |
| Admin | Developer | Everything, plus the admin console (sqladmin) and user management | MVP |
| Bookkeeper | TBD (spouse or accountant) | View clients and invoices, record payments, run reports | Later |
| Crew | TBD (helpers or subcontractors) | Log work on assigned properties only; no rates or billing | Later |

Login uses server-side sessions in HttpOnly, Secure, SameSite cookies rather than JWTs, which is simpler and safer for a browser app on one domain. Two-factor uses an authenticator app (TOTP) with a 30-day trusted-device option so phone logins stay quick. Failed logins are rate-limited, and password reset goes through email.

## Core workflows

Work is logged as it happens, and nothing is billed until the owner chooses what to bill: a whole month, one storm for per-event accounts, or a single job. Each runs the same three steps: preview, generate, send.

```mermaid
flowchart TD
  A[Log a job<br/>phone or laptop] --> U[Unbilled work]
  S[Storm event<br/>bulk check-off] --> U
  C[Seasonal contract<br/>one fee per season] --> U
  U --> M[Bill a month<br/>every account]
  U --> T[Bill a storm<br/>per-event accounts]
  U --> J[Bill a single job<br/>one account]
  M --> P[Preview<br/>nothing saved yet]
  T --> P
  J --> P
  P --> G[Generate<br/>numbered invoices + PDFs]
  G --> R[Review generated invoices<br/>edit if needed]
  R --> E[Send all<br/>email each client]
  E --> Y[Record payment<br/>Paid or Partial]
```

Each account is set to monthly or per-event billing. Per-event accounts are usually billed right after a storm; monthly accounts wait for the month-end run, which also sweeps up anything left unbilled. From the 1st of each month, the dashboard shows a reminder card until the previous month is billed.

| Workflow | Trigger | What happens | Key requirement |
| --- | --- | --- | --- |
| Log a job | Owner finishes a job | Pick property and service; rate and amount fill in from the account's agreement | Under 30 seconds on a phone, large tap targets for gloves |
| Storm entry | After a snowfall | Create one storm (date, inches), then check off every property plowed, plus salting or shoveling where the account has them; pushes over 3 inches get the per-inch surcharge | One screen for the whole route, sorted by route order |
| One-off job | Quoted work is done | Enter custom line items, then bill it as a single job or hold it for the month | Free-text lines with quantity and rate |
| Bill a storm | After a storm | Preview, generate and send invoices for every per-event account plowed in that storm | Monthly accounts are left for the month-end run |
| Bill a single job | Any time, from an account | Preview, generate and send an invoice for selected unbilled entries | Same steps as the monthly run |
| Start billing and preview | Owner presses Start billing and picks a month | Each account's invoice is calculated from unbilled work and any unbilled seasonal fee, with warnings; nothing is saved | Exclude accounts, fix entries and refresh before confirming |
| Generate | Owner confirms the preview | Numbered invoices are filled into his Excel template and converted to PDF | A second preview shows every invoice; edits allowed until sent |
| Send | Owner presses Send all | Each invoice goes out from his AOL address | A confirmation lists recipients and totals before anything goes out |
| Record payment | Check or transfer arrives | Enter amount, date, method, reference; balance updates | Partial payments supported |

After launch, the owner can also log work by voice while driving: "Hey Siri, log a job" sends a memo to a Gemini agent on Vertex AI, which drafts the entries. He confirms the drafts once parked, and nothing becomes billable until he does.

## Tech stack

Decision: FastAPI for the API, React + TypeScript on Vite for the frontend, and PostgreSQL. FastAPI gives typed routes and OpenAPI out of the box; the cost is that login, two-factor, migrations, an admin console and an audit trail, which Django would have bundled, are assembled from focused libraries.

| Need | How the FastAPI stack covers it |
| --- | --- |
| Login, sessions, password reset | Small in-house auth module: pwdlib (Argon2) for passwords, server-side sessions stored in Postgres, signed reset links |
| Two-factor auth | pyotp TOTP, hashed recovery codes, 30-day trusted-device cookie |
| CSRF | starlette-csrf double-submit cookie |
| ORM and migrations | SQLAlchemy 2.0 + Alembic |
| Back-office data editing | sqladmin, Admin role only |
| Audit trail | Postgres trigger writing every change on audited tables to an audit\_log table |
| Typed routes, Pydantic, OpenAPI docs | Native |

Auth is the one piece built in-house. It uses only vetted primitives, no custom crypto, and gets its own security tests. FastAPI's OpenAPI schema feeds a generated TypeScript client, so React's types always match the backend.

| Layer | Choice | Why |
| --- | --- | --- |
| Backend | Python 3.15, FastAPI + Pydantic v2, uvicorn | Typed async routes, OpenAPI docs out of the box |
| Data access | SQLAlchemy 2.0 (async, asyncpg) + Alembic | Typed models, row locks for invoice numbers, versioned migrations |
| Auth | pwdlib (Argon2), pyotp, starlette-csrf, server-side sessions | Session login, TOTP and password reset for a browser app on one domain |
| Settings | pydantic-settings | Config from environment variables, filled from Secret Manager |
| API types | openapi-typescript + openapi-fetch from FastAPI's schema | End-to-end typed contract |
| Frontend | React + TypeScript + Vite, React Router | Requested stack; fast dev builds; served by FastAPI as static files |
| UI kit | Mantine (core, dates, charts) | Responsive tables, forms, date pickers and charts out of the box |
| Server state and forms | TanStack Query, React Hook Form + Zod | Caching, optimistic updates, validated forms |
| Database | PostgreSQL 17 in Docker on a free-tier e2-micro VM | NUMERIC money columns, row locking for invoice numbers |
| PDF | openpyxl fills his Excel template; Gotenberg (LibreOffice) on Cloud Run converts it to PDF | Invoices look exactly like his current Excel template; the converter scales to zero |
| Email | aiosmtplib through the owner's AOL account (smtp.aol.com, app password) | Invoices come from the address clients already know, with a BCC copy to him; no email provider to pay for |
| Background work | Cloud Tasks for PDF rendering and email sending; Cloud Scheduler only for the nightly database backup | Not FastAPI BackgroundTasks: Cloud Run stops the CPU once a response is sent |
| Admin console | sqladmin | Fallback UI for fixing data, Admin role only |
| Audit trail | Postgres trigger into audit\_log | Who changed a rate or invoice, and when, whatever code made the change |
| CLI | Typer | Excel import and maintenance commands |
| Testing | pytest + httpx, Hypothesis, Vitest, Playwright | Billing math unit tests plus an end-to-end monthly run |
| Monitoring | Sentry | Error alerts from backend and frontend, on Sentry's free plan |
| Local dev | Docker Compose (API, Postgres, Vite, Mailpit) | One-command setup; Mailpit catches test emails |
| CI/CD | GitHub Actions | Tests, type checks and Cloud Run deploy on merge, authenticated with Workload Identity Federation (no stored keys) |
| AI agent (voice logging) | Gemini on Vertex AI through the google-genai SDK, with function calling; Agent Development Kit optional | Turns voice memos into draft entries; no API key, and Vertex AI does not train on the data |

## Architecture and hosting

Everything runs on Google Cloud in us-east1 at $0 a month: Cloud Run for the app, Cloud Tasks for background PDF and email work, and PostgreSQL in Docker on a free-tier e2-micro VM. Cloud Run scales to zero between uses; the database VM runs around the clock inside the free tier.

```mermaid
flowchart LR
  B[Browser<br/>invoices.mjduleba.com] -->|HTTPS| R[Cloud Run service<br/>FastAPI + React build]
  S[Siri Shortcut<br/>voice memo] -->|transcript| R
  R -->|enqueue| Q[Cloud Tasks<br/>render, email, voice jobs]
  Q -->|run task| R
  R -->|Direct VPC egress| P[(Postgres in Docker<br/>e2-micro VM)]
  R -->|.xlsx in, PDF out| X[Gotenberg service<br/>Excel to PDF]
  R -->|memo + tools| V[Vertex AI<br/>Gemini voice agent]
  R --> G[Cloud Storage<br/>invoices and backups]
  R --> M[Owner's AOL<br/>mail account]
  K[Cloud Scheduler<br/>nightly] --> J[Backup job<br/>pg_dump]
  J --> P
  J --> G
```

The React build ships inside the API container and FastAPI serves it as static files, with the API under /api/. Billing runs only when the owner presses a button; Cloud Tasks then fills each Excel invoice, converts it to PDF and sends each email as its own retryable request.

| GCP service | Role | Configuration | Monthly cost |
| --- | --- | --- | --- |
| Cloud Run service | FastAPI API and React app | Request-based billing, min instances 0, startup CPU boost on | $0, free tier |
| Cloud Run service (Gotenberg) | Converts filled Excel invoices to PDF | Public gotenberg/gotenberg:8 image from Docker Hub, 2 GiB, min 0; private, only the app may call it | $0, free tier |
| Cloud Run jobs | Migrations on deploy, nightly database backup | Same image, different command (Alembic upgrade, backup script) | $0, free tier |
| Cloud Tasks | Renders invoices, sends invoice emails | One task per invoice, retries with backoff; emails paced for AOL's limits | $0, first million operations free |
| Compute Engine e2-micro | PostgreSQL 17 in Docker on Container-Optimized OS | us-east1, 30 GB standard persistent disk, reserved internal IP, no public database port | $0, free tier |
| Cloud Scheduler | Starts the nightly backup job | One job of the three free | $0 |
| Cloud Storage | Invoice files (.xlsx and PDF) and database dumps | Private buckets with versioning; dumps kept 90 days; files served through signed URLs | $0, within 5 GB free |
| Secret Manager | One JSON secret per environment: session signing key, database password, AOL app password, Sentry DSN | Two secret versions, under the six free | $0 |
| Artifact Registry | App container images | Cleanup policy keeps the last few images, under the 0.5 GB free; Gotenberg is pulled from Docker Hub, not stored here | $0 |
| Cloud Monitoring and Logging | Uptime check, logs, alerts | Billing budget alert at $1 | $0 |
| Vertex AI (Gemini) | Voice memo agent | Called by the app's service account with the Vertex AI User role; no API key | A few cents a month |

### Why a free VM for the database instead of Cloud SQL

The app sees a handful of requests a day plus one owner-started billing batch a month, which suits Cloud Run's scale-to-zero. Postgres must stay reachable, so it runs on Google's one always-free VM rather than Cloud SQL, saving about $10 a month.

| Factor | Cloud SQL (db-f1-micro) | Postgres on the e2-micro VM |
| --- | --- | --- |
| Monthly cost | About $10 including storage | $0 |
| Backups | Automatic, with point-in-time recovery | Nightly pg\_dump to Cloud Storage; up to a day of entries at risk |
| Patching and upgrades | Google | Container-Optimized OS updates itself; Postgres minor upgrades by bumping the image tag |
| If it breaks | Google repairs it | Rebuild the VM from the latest dump |
| Memory | 0.6 GiB | 1 GB, shared with the OS and Docker |

### Constraints to design for

- Request-based billing allocates CPU only while a request is in flight, so nothing runs in a background thread after the response. PDF rendering and email sending run as Cloud Tasks requests.
- The first request after an idle stretch takes a few seconds. A slim image and startup CPU boost trim it; if the morning's first tap still feels slow, set min instances to 1 during plow season.
- The free tier covers only an e2-micro in us-east1, us-central1 or us-west1 with a standard persistent disk. The console defaults to a Balanced disk, which is not free.
- Cloud Run reaches the VM over Direct VPC egress set to private ranges only, so mail traffic still goes straight out. Firewall rules allow port 5432 only from the Cloud Run subnet and SSH only through IAP.
- Postgres is tuned for 1 GB of RAM: shared\_buffers around 128 MB, max\_connections around 20.

### Domain, email, environments and cost

The app lives at invoices.mjduleba.com through Cloud Run domain mapping, which is free, includes a Google-managed certificate and is available in us-east1. Google still labels domain mapping Preview and not recommended for production; for one user near the region that is acceptable, and the default run.app address is the fallback. The owner adds the address to his phone's home screen.

Setup: verify mjduleba.com in Google Search Console with the account that owns the project, add the mapping, then add the DNS records Cloud Run shows. FastAPI's TrustedHostMiddleware and the CSRF origin check name the subdomain, and cookies stay host-only so the portfolio site is untouched. If the domain has CAA records, they must allow pki.goog and letsencrypt.org.

Invoices go out from the owner's existing AOL email account, so the app's domain needs no mail setup and there is no email provider.

Staging and production are two Cloud Run services and two databases on the same VM; staging keeps its run.app address. Local development stays on Docker Compose.

Hosting is expected to cost $0 a month and voice logging on Vertex AI a few cents, with at most pennies for traffic between zones or images above 0.5 GB. A $1 budget alert catches surprises.

Sources: [Cloud Run pricing](https://cloud.google.com/run/pricing) · [Cloud SQL pricing](https://cloud.google.com/sql/pricing) · [Compute Engine free tier](https://cloud.google.com/free/docs/compute-getting-started) · [Direct VPC egress](https://docs.cloud.google.com/run/docs/configuring/connecting-vpc) · [Map custom domains](https://docs.cloud.google.com/run/docs/mapping-custom-domains) · [Cloud Tasks pricing](https://cloud.google.com/tasks/pricing)

## Data model

The billable fact is the WorkEntry: every invoice line traces back to one, and every WorkEntry is either on exactly one invoice or shows as unbilled.

```mermaid
flowchart LR
  CL[Client] --> PR[Property]
  PR --> AG[Agreement<br/>pricing per service]
  PR --> WE[WorkEntry]
  SE[SnowEvent] --> WE
  WE --> IL[InvoiceLine]
  IL --> IN[Invoice]
  IN --> PA[Payment]
```

| Entity | Purpose | Key fields |
| --- | --- | --- |
| BusinessSettings | The LLC's details printed on every invoice | Legal name, address, phone, email, logo, snowfall surcharge threshold (3 inches), remittance instructions |
| Client | Who gets billed | Name, type (residential or commercial), billing emails, phone, billing address, billing mode (monthly or per event), notes, active |
| Property | Where work happens; a client can have several | Client, service address, access notes, route order, active |
| ServiceType | Catalog of what the business sells | Name (plowing, salting, shoveling, one-off), default unit (push, visit, job), default rate |
| Agreement | Negotiated pricing for a property and service | Property, service type, pricing model (per push with snowfall surcharge, per visit, seasonal contract), rate, surcharge per inch, season fee |
| SnowEvent | One storm, logged once | Date, inches, notes |
| WorkEntry | One completed unit of work | Property, service type, date, quantity, rate, amount, snow event, notes, invoice line (null until billed) |
| Invoice | The bill | Number, client, kind (month, storm, single job), period, issue date, status, total, balance, Excel and PDF files, sent at |
| InvoiceLine | Frozen copy of what was billed | Invoice, property, description, quantity, unit, rate, amount, source work entry |
| Payment | Money received | Invoice, date, amount, method (check, cash, Zelle, card), reference |
| EmailLog | Record of each send | Invoice, recipients, sent at, status (sent, failed), error |
| Quote (later) | Estimate for one-off work | Client, property, lines, status, valid until; converts to WorkEntries |

Money is stored as NUMERIC(12,2) and handled as Python Decimal, never float. Invoice lines copy the description and rate at billing time, so a later rate change never alters a sent invoice. Sent invoices are never edited or deleted; they are voided and reissued.

## Invoicing engine

Invoices are built only when the owner starts billing: a preview first, then numbered invoices with PDFs, then email when he presses Send. Once sent, an invoice is immutable.

```mermaid
stateDiagram-v2
  [*] --> Ready: owner generates
  Ready --> Sent: owner sends
  Ready --> Void: removed before sending
  Sent --> PartiallyPaid: payment below balance
  Sent --> Paid: payment clears balance
  PartiallyPaid --> Paid: remaining balance paid
  Sent --> Void: voided and reissued
```

The preview is never stored, so it creates no invoices and uses no numbers. There are no payment terms or due dates; unpaid invoices age from their issue date.

| Rule | Decision |
| --- | --- |
| Billing scopes | A month (every account with unbilled work, whatever its billing mode), a storm (per-event accounts plowed in it) or a single job (selected entries of one account). All three use preview, generate, send |
| Start | Nothing bills automatically. From the 1st, a dashboard card reminds the owner to bill last month |
| Preview | Calculates each invoice from unbilled work and any unbilled seasonal fee without saving; flags missing emails, $0 invoices and rate overrides; any account can be excluded |
| Generate | Confirming the preview creates one numbered invoice per included account. If work changed since the preview, generation stops and asks for a fresh preview |
| Grouping | Every account is separate: one property, one invoice |
| Idempotency | Running the same month or storm again picks up only work not yet invoiced; it never duplicates |
| Per-push pricing | Push rate plus a surcharge for every inch over 3, at the account's per-inch rate; the surcharge prints as its own line |
| Salting and shoveling | Extra per-visit charges, only on accounts that have them |
| Seasonal contracts | One fixed fee for the whole season, billed once in the first billing that covers the account; pushes under the contract are logged at $0 |
| Numbering | {client}-{mon-yyyy}-invoice, for example smith-dec-2026-invoice; a second invoice for the same account and month gets -2. Assigned at generation under a row lock; never reused |
| Invoice file | openpyxl fills his Excel template with computed values, never formulas; a Gotenberg (LibreOffice) service converts it to PDF |
| Send | Send all emails each ready invoice from the run after a confirmation listing recipients and totals; single invoices can also be sent one at a time |
| Email | Sent from the owner's AOL address over SMTP with an app password; a BCC copy goes to him |
| Delivery tracking | No delivery webhooks: a failed send is flagged on the invoice, and bounce notices arrive in his inbox |
| Sales tax | Included in every rate; invoices show no tax line |
| Corrections | Ready invoices stay editable until sent and re-render after each edit. One removed before sending is voided and keeps its number; sent invoices are voided and reissued with a new number |

Payment terms, due dates and late fees are out of scope; the dashboard shows how long each invoice has gone unpaid instead.

## Dashboards and reporting

The MVP home screen answers three questions: who owes money, what work hasn't been billed, and how the season is going.

| Widget | Question it answers | Phase |
| --- | --- | --- |
| Outstanding balance with aging (0–30, 31–60, 61–90, 90+ days since issue) | Who owes money and how late | MVP |
| Unbilled work | What is done but not yet invoiced | MVP |
| Revenue by month, this season vs last | How the business is trending | MVP |
| Revenue by service type | Which lines of work earn the most | MVP |
| Client detail page | A client's properties, history, balance and invoices in one place | MVP |
| Season snow summary | Storms, pushes and revenue per storm | Later |
| Top clients by revenue | Where to focus renewals | Later |

A year-end CSV export of invoices and payments goes to the accountant, so no one retypes numbers into another system.

## Security, backups and non-functional requirements

This app holds a business's financial records and client personal data, so backups and access control are launch blockers, not polish.

| Area | Requirement |
| --- | --- |
| Transport | HTTPS only, HSTS enabled |
| Authentication | TOTP 2FA required for Owner and Admin; login throttling (5 failures lock for 15 minutes); CSRF on; secure session cookies |
| Secrets | One Secret Manager secret per environment, exposed to Cloud Run as environment variables; nothing in git |
| Backups | Nightly pg\_dump to a versioned Cloud Storage bucket, kept 90 days; WAL archiving can add point-in-time recovery later |
| Restore test | Restore from the latest dump onto a fresh VM, rehearsed before go-live and monthly |
| Record retention | Invoices and payments kept for years, never hard-deleted; period confirmed with the accountant |
| Audit trail | Change history on clients, agreements, invoices and payments |
| Privacy | Client names, addresses and emails kept out of logs and error reports |
| Monitoring | Sentry errors, a Cloud Monitoring uptime check, a $1 billing budget alert, and alerts on missed backups and failed PDF or email tasks |
| Responsiveness | Tested at phone (375 px), tablet and laptop widths; primary actions reachable with one thumb |
| Performance | Pages load in under 2 seconds on a phone connection at a scale of roughly 100 clients, apart from a few seconds of cold start after idle |
| Testing | Unit tests for every pricing model, the snowfall surcharge and rounding; one end-to-end test of a full monthly run |

## Phases and timeline

Target: work logging live by Nov 15, 2026 so November plowing is captured in the app, and the first real invoice run on Dec 1, 2026 for November services, with Excel built in parallel as a check. Dates assume roughly 10–12 development hours per week.

| Phase | Target date | Deliverables | Exit criteria | Status |
| --- | --- | --- | --- | --- |
| 0. Discovery and design | Oct 4, 2026 | Open questions answered; Excel template, sample invoices and client list collected; wireframes for login, log work, storm entry, invoice review and dashboard | Owner signs off on pricing models and wireframes | Not started |
| 1. Foundation | Oct 18, 2026 | Repo, Docker Compose, FastAPI + SQLAlchemy + Alembic, auth module, React shell with login and 2FA, CI, Cloud Run staging deploy, database VM, invoices.mjduleba.com domain mapping, mail account connection | Owner logs in with 2FA on his phone in staging | Not started |
| 2. Core data | Nov 1, 2026 | Clients, properties, service catalog, agreements; import of current clients and rates from Excel | All current clients and rates in the database, verified by the owner | Not started |
| 3. Work logging (goes live) | Nov 15, 2026 | Quick-add work entry, storm bulk check-off, unbilled list; Cloud Run production deploy with nightly database backups | Owner logs real November work from the truck | Not started |
| 4. Invoicing | Nov 29, 2026 | Month, storm and single-job billing (preview, generate, send); numbering, PDF, email, payment recording | Test-month invoices match hand-built Excel invoices to the cent | Not started |
| First live billing run | Dec 1, 2026 | November invoices sent from the app, Excel built in parallel | Every client billed correctly, no bounces | Not started |
| 5. Dashboards and hardening | Dec 20, 2026 | Home dashboard, CSV export, restore rehearsal, monitoring and alerts | Owner stops using the Excel template | Not started |
| 5b. Voice logging | After launch | Siri Shortcut, voice-log endpoint and token, Gemini agent on Vertex AI, voice drafts inbox, eval set of recorded memos | Owner logs a real day's work by voice and confirms the drafts; at least 90% of eval entries match | Not started |
| 6. Post-season features | Apr 30, 2027 | Quotes, online payments, reminders, photos, crew role, prioritized with the owner | Backlog ordered for next season | Not started |

Fallback: if invoicing slips, bill December 1 from Excel and go live January 1; the work already logged in the app still feeds that run.

## Risks and mitigations

The biggest risk is the calendar: snow season will not wait for the invoicing module, so work logging ships first and Excel stays available as a fallback.

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Snow season starts before invoicing is ready | Delayed billing | Ship work logging first; parallel-run Excel for the first cycle; January fallback date |
| Pricing is more complex than modeled (snowfall surcharge, seasonal contracts, salting and shoveling) | Wrong invoices | Settle every rule in Phase 0 with real examples; unit-test each; owner previews every invoice before it is sent |
| Excel-to-PDF output drifts from his layout | Invoices look wrong | Use fonts the converter ships, set the print area and fit to page, test a 25-line invoice, owner signs off side by side |
| Invoice emails land in spam or hit AOL's sending limits | Late or missed payments | Sent through AOL's own server from his established address; one send at a time, paced; test sends to Gmail and Outlook before go-live |
| Phone entry feels slower than a notepad | Unlogged, unbilled work | Storm bulk check-off, rates auto-filled from agreements; test with the owner in the truck, gloves on |
| Data loss | Lost financial records | Nightly dumps to versioned Cloud Storage, monthly restore test, WAL archiving as a later upgrade |
| Hand-built auth has a gap | Account takeover, exposed client data | Vetted libraries only (pwdlib, pyotp, starlette-csrf), no custom crypto; tests for lockout, CSRF, session expiry and 2FA bypass; 2FA required on every account |
| Side-project time and a single developer | Slipped dates, hard to maintain | Conventional stack, sqladmin as a fallback UI, README and runbook in the repo |
| Ramp-up on React | Slower frontend phases | FastAPI is already familiar; Mantine supplies ready components; AI-assisted scaffolding |
| Voice agent logs the wrong account or service | Wrong invoices | Drafts always need the owner's confirmation; the agent cannot set prices; unmatched names are flagged; the eval set runs on every prompt or model change |

## Open questions

The owner has answered the questions that shape the data model; the rest use the defaults below until he decides. The roadmap's Decisions section tracks the same questions.

| # | Question | Answer or default |
| --- | --- | --- |
| 1 | How is snow plowing priced? | Decided: seasonal contracts and per-push rates; a push over 3 inches adds a surcharge per extra inch. Salting and shoveling are per-visit extras on some accounts |
| 2 | Are clients billed monthly, or per job? | Decided: each account is billed monthly or per event (after each storm); the owner can also bill a single job at any time |
| 3 | For clients with several properties, one invoice or one per property? | Decided: every account is separate, one property and one invoice each |
| 4 | How do clients pay, and is online payment wanted? | Default: payments recorded by hand; online payment later |
| 5 | What email address sends invoices? | Decided: his personal AOL account, over SMTP with an app password. The app lives at invoices.mjduleba.com |
| 6 | Who else needs access: spouse, bookkeeper, crew? | Default: owner and admin only |
| 7 | Roughly how many clients, properties and invoices per month? | Default: under 100 clients and 150 invoices a month |
| 8 | Is sales tax charged? | Decided: included in the rate; no tax line |
| 9 | What are the payment terms, and is there a late fee? | Decided: none |
| 10 | Is QuickBooks or other accounting software in use? | Default: CSV export for the accountant only |
| 11 | How are invoices numbered? | Decided: {client}-{mon-yyyy}-invoice, with -2 for a second invoice in the same month |
| 12 | Import past invoices, or only clients and current rates? | Default: clients and rates only |
| 13 | Would photo proof of service help? | Default: later phase |
| 14 | Is work entered mostly from the phone or a laptop? | Default: phone first |
| 15 | Should invoices ever send without review? | Decided: never; the owner previews and sends every billing |
| 16 | Is the owner's phone an iPhone or Android? | Default: iPhone, for hands-free voice logging through a Siri Shortcut; on Android, the in-app mic button |
