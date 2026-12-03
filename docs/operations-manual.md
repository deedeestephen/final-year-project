# PCa mHealth: how it was built, and how to run it yourself

This manual explains every part of the system (the backend, the databases, Docker, the AI service, the chatbot, the phone app and the admin website): how each was made, and how to start, stop, check, change and repair it **without an AI assistant**.

- **Who it is for:** the project owner, and anyone who takes the project over.
- **What you need to know already:** how to open PowerShell and how to open a file in an editor. Everything else is written out.
- **Where commands are run:** in PowerShell, from the project folder `D:\Final Year Project\pca-mhealth`, unless a step says otherwise.
- **The pictures are made from the project itself** (section 17). The code pictures show the real files, each with its file name and line numbers, so you can open the same place yourself; the cover of the PDF says from which commit they were taken. The terminal and database pictures show the real output of the commands. The phone pictures are screenshots of the real app on the emulator, or are drawn by the app's own code. The charts are drawn from the stored test results. Everything uses synthetic data.
- **All data is synthetic.** The system is a research prototype, not a medical device.

**New in this edition (3 December 2026)**

| What | Where |
|---|---|
| The owner's five trained AI models in place of the mocks, with their accuracy figures | [8](#8-the-ai-service) |
| The clinician's screens: screening form with symptoms, consent, MRI and slide uploads, and the AI report | [10.5](#105-what-it-looks-like) |
| The databases and one request through the backend pipeline, from the command line | [5.9](#59-one-ai-analysis-through-the-pipeline), [6.7](#67-the-databases-from-the-command-line) |
| Two fixes from the attack and load tests: deeply nested JSON, and sign-ins in a crowd | [5.5](#55-security-that-is-built-in) |
| Testing the API with Postman and Insomnia | [5.10](#510-testing-the-api-with-postman-and-insomnia) |
| Speed, load and the 1,000-user rush, as charts | [12](#12-tests-and-the-quality-gate) |
| Demo data and the user survey | [19](#19-demo-data-and-the-survey) |

**Contents**

1. [The system on one page](#1-the-system-on-one-page)
2. [What is installed on this PC](#2-what-is-installed-on-this-pc)
3. [Starting and stopping](#3-starting-and-stopping)
4. [The settings file (.env)](#4-the-settings-file-env)
5. [The backend](#5-the-backend)
6. [The databases](#6-the-databases)
7. [Docker](#7-docker)
8. [The AI service](#8-the-ai-service)
9. [The chatbot, end to end](#9-the-chatbot-end-to-end)
10. [The phone app](#10-the-phone-app)
11. [The admin website](#11-the-admin-website)
12. [Tests and the quality gate](#12-tests-and-the-quality-gate)
13. [Git and GitHub](#13-git-and-github)
14. [When something goes wrong](#14-when-something-goes-wrong)
15. [Before real patients](#15-before-real-patients)
16. [Where to read more](#16-where-to-read-more)
17. [Updating this manual](#17-updating-this-manual)
18. [Push notifications (switching them on)](#18-push-notifications-switching-them-on)
19. [Demo data and the survey](#19-demo-data-and-the-survey)

---

## 1. The system on one page

PCa mHealth helps clinics in Zambia screen for prostate cancer. Clinicians register patients and record screenings on a phone, also without internet. Pathologists review slides. Patients see their own results, read or listen to health information, and ask an assistant questions. Administrators manage accounts on a website.

**The pieces**

| Piece | What it does | Built with | Folder | Address on this PC |
|---|---|---|---|---|
| Phone app | Screens for patients, clinicians and pathologists; works offline | Flutter 3.35 (Dart) | `1-presentation-layer/mobile-app` | runs on the emulator or a phone |
| Admin website | Accounts, roles, patient links, audit log, dashboard | React 19 + Vite 8 (TypeScript) | `1-presentation-layer/admin-panel-web` | http://localhost:5173 |
| Backend (the API) | Every rule of the system: sign-in, permissions, patients, consent, uploads, sync, chat, audit | NestJS 11 (TypeScript) on Node 24 | `3-application-logic/backend` | http://localhost:3000 |
| AI service | The owner's five trained AI models (MRI, clinical values, biopsy slides, and their combination) and the chatbot's search | FastAPI (Python 3.14); Keras 3 on PyTorch (CPU), XGBoost, SimpleITK | `4-ai-intelligence-layer/ai-services` | http://127.0.0.1:8000 |
| PostgreSQL | Accounts, patients, screenings, consents, audit log | PostgreSQL 18, installed on the PC | schema in `3-application-logic/backend/prisma`, history in `5-data-persistence/postgresql/migrations` | localhost:5432 |
| MongoDB | AI reports, chats, scan details | MongoDB 8.3, installed on the PC | `3-application-logic/backend/src/persistence/mongo` | localhost:27017 |
| Redis, MinIO, Qdrant | Shared rate limits; S3 file storage; vector search (planned) | Docker containers | `6-infrastructure/docker` | 6379; 9000 and 9001; 6333 |

**How a request travels**

```
Phone app / admin website
        |   HTTPS in production; http://localhost:3000 on this PC
        v
Backend (NestJS)
  1. rate limit per network address
  2. who are you?  (JWT access token)
  3. rate limit per account
  4. may you do this?  (role permissions)
  5. is the request well-formed?  (validation)
  6. the service does the work and writes an audit entry
        |                    |                     |
        v                    v                     v
  PostgreSQL 18         MongoDB 8.3          AI service (FastAPI)
  (records)             (documents)          (models, chatbot search)
```

The phone app never talks to a database or to the AI service. Everything goes through the backend, so every rule is enforced in one place.

**Why these choices** (each has a decision record in `docs/decisions/`):
- Flutter, because one codebase gives Android and iPhone apps with good offline support (ADR-001).
- NestJS with PostgreSQL and MongoDB, and a separate Python service for AI, because AI libraries live in Python while the rest benefits from TypeScript's type checks (ADR-003).
- A website for administrators instead of phone screens, because administration is desk work (ADR-005).
- A chatbot that only answers from reviewed documents, because a health assistant must never invent medical text (ADR-009, ADR-010).
- The owner's own trained models behind the same AI contract as the mocks, so the backend and the app did not change when they arrived (ADR-015).

**The architecture in one sentence:** a client–server system in six layers (presentation, API gateway, application logic, AI, data, infrastructure). The phone app works offline first; the backend is one NestJS application divided into modules (a modular monolith); the AI runs as a separate Python service behind a job queue (the backend answers 202 at once and the app asks for the result); and each kind of data goes to the store that suits it (PostgreSQL for records, MongoDB for documents, files on disk). The diagram is [Figure 3.21 in report-figures.md](report-figures.md).

## 2. What is installed on this PC

Checked on 30 September 2026:

| Tool | Version | Used for | How to check |
|---|---|---|---|
| Node.js / npm | 24.15.0 / 11.12.1 | backend, admin website, scripts | `node -v` |
| Python | 3.14.5 | AI service | `python --version` |
| Flutter / Dart SDK | 3.35.2 / 3.9 | phone app | `flutter --version` |
| Android Studio + SDK | emulator `Galaxy_S9_Plus_API_29` | running the app | Android Studio › Device Manager |
| PostgreSQL | 18.6 (service `postgresql-x64-18`), with pgAdmin 4 | main database | `& "C:\Program Files\PostgreSQL\18\bin\psql.exe" --version` |
| MongoDB | 8.3.2 (service `MongoDB`), with Compass | document database | Services (`services.msc`) |
| Docker Desktop | 29.8.0 | Redis, MinIO, Qdrant | `docker --version` |
| Git | 2.51 | version control | `git --version` |
| Google Chrome | | admin website | |

On a new PC, install the same tools, then follow [section 3.5](#35-setting-up-on-a-new-pc).

## 3. Starting and stopping

### 3.1 Start everything with one command

```powershell
cd "D:\Final Year Project\pca-mhealth"
powershell -ExecutionPolicy Bypass -File 6-infrastructure\scripts\dev-up.ps1
```

The script does this, in order:

1. Checks that the `.env` settings file exists.
2. Checks that the two database services (**postgresql-x64-18** and **MongoDB**) are running, and starts them if not.
3. Starts Docker Desktop if needed, then Redis, MinIO and Qdrant.
4. Stops an old backend if one is still running.
5. Applies any new database changes (`prisma migrate deploy`) and makes sure the synthetic demo data exists (`db:seed`).
6. Builds the backend and starts it in its own window.
7. Waits until the backend answers.
8. Starts the admin website in its own window.
9. Starts the AI service in its own window.

**Keep the three windows open.** Closing a window stops that piece.

This is the part of the script that looks after the databases:

![dev-up.ps1: the database services](report/img/code-dev-up-databases.png)

### 3.2 Check that everything is up

| Open this | You should see |
|---|---|
| http://localhost:3000/api/v1/health | `"status":"ok"` |
| http://127.0.0.1:8000/v1/health | `"status":"ok"`; `mode` says `research-model` when the trained models are in use (section 8); `chat_writer` says `quotes` (or `claude:…` when Claude is switched on); `chat_retrieval` says `keywords+meaning (MedCPT)` a few seconds after start-up (section 9.4) |
| http://localhost:5173 | the admin sign-in page |
| http://localhost:3000/api/docs | the API explorer, listing every route |

![Health checks](report/img/term-health.png)

### 3.3 Stop everything

```powershell
powershell -ExecutionPolicy Bypass -File 6-infrastructure\scripts\dev-down.ps1
```

It stops the backend, the admin website, the AI service and the Docker containers. **No data is lost.** PostgreSQL and MongoDB keep running as Windows services, which is normal.

### 3.4 Start each piece by hand

Use this when you want to see one piece's messages, or when the script fails.

**Databases** (usually already running):
```powershell
Get-Service postgresql-x64-18, MongoDB          # both should say Running
Start-Service postgresql-x64-18                 # needs PowerShell "Run as administrator"
Start-Service MongoDB
```

**Docker services:**
```powershell
docker compose -f 6-infrastructure\docker\docker-compose.yml --env-file .env up -d
```

**Backend:**
```powershell
cd 3-application-logic\backend
npm ci                      # only the first time, or after package.json changed
npx prisma migrate deploy   # apply database changes
npm run db:seed             # synthetic demo data (safe to repeat)
npm run build
npm run start:prod          # or: npm run start:dev  (restarts when you save a file)
```

**AI service:**
```powershell
cd 4-ai-intelligence-layer\ai-services
py -3 -m venv .venv                                  # only the first time
.venv\Scripts\python -m pip install -e ".[dev]"      # only the first time
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Admin website:**
```powershell
cd 1-presentation-layer\admin-panel-web
npm ci          # only the first time
npm run dev     # then open http://localhost:5173
```

**Phone app:** see [section 10.2](#102-running-the-app).

### 3.5 Setting up on a new PC

1. Install the tools in section 2.
2. Get the code: `git clone https://github.com/deedeestephen/final-year-project.git`
3. Create the settings file with fresh random secrets: `node 6-infrastructure\scripts\gen-keys.mjs --init-env`
4. Create the database login and database: follow steps 1 and 3 of [local-databases.md](local-databases.md#how-the-databases-were-set-up-2026-09-29), and put the same passwords in `.env`.
5. Install the AI service (the two "only the first time" lines above).
6. Run `dev-up.ps1`. It installs the other packages, creates the tables and adds the demo data.

### 3.6 Signing in

The seed creates four synthetic demo accounts:

| Account | Role | Where it signs in |
|---|---|---|
| `admin@demo.pca-mhealth.test` | Administrator | admin website |
| `clinician@demo.pca-mhealth.test` | Clinician | phone app |
| `pathologist@demo.pca-mhealth.test` | Pathologist | phone app |
| `patient@demo.pca-mhealth.test` | Patient | phone app |

- **The password** of all four is the value of `SEED_DEMO_PASSWORD` in `.env`.
- The first time an account signs in, it may be asked to choose its own password (12 or more characters).
- **Forgot it, or locked out?** Five wrong tries lock an account for 15 minutes. This command puts all four back to the password in `.env` and removes the lock:

```powershell
powershell -ExecutionPolicy Bypass -File 6-infrastructure\scripts\dev-up.ps1 -ResetDemoPasswords
```

**Throwaway test accounts.** Automated tests (and the API collections in section 5.10) never use the demo accounts, because those ask for a new password at their first sign-in. In `3-application-logic\backend`, `npm run e2e:user` makes a synthetic clinician in the demo clinic and prints its e-mail and password; add `-- --role patient`, `-- --role pathologist` or `-- --role admin` for the other roles. The patient comes linked to a synthetic clinic record with one screening, one consent and one message.

## 4. The settings file (.env)

`.env` sits in the project folder. It holds every setting and every secret: database passwords, the keys that sign sessions, the key that encrypts personal fields.

- **It is never committed to Git.** `.gitignore` excludes it, and a secret scanner checks every commit.
- **`.env.example` is not the settings file.** It is a template with empty or placeholder values, which *is* in Git, so a new developer knows which settings exist.
- **How it was made:** `node 6-infrastructure\scripts\gen-keys.mjs --init-env` copies the template and fills every secret with random values.
- **After changing `.env`, restart the piece that reads it** (the backend or the AI service).
- **A value that contains `$` must be in single quotes**, for example `SEED_DEMO_PASSWORD='$example'`. Otherwise Docker reads `$example` as a variable and prints a warning.

![.env.example: the database settings](report/img/code-env-example.png)

**The settings in groups**

| Group | Settings | Meaning |
|---|---|---|
| Backend | `PORT`, `CORS_ORIGINS`, `RATE_LIMIT_MAX`, `USER_RATE_LIMIT_MAX` | port 3000; which website may call the API; 600 requests a minute per address, 120 per account |
| PostgreSQL | `DATABASE_URL`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `LOCAL_POSTGRES_ADMIN_PASSWORD` | where the main database is; the app's login; the admin login, used only for set-up |
| MongoDB | `MONGO_URL`, `MONGO_USER`, `MONGO_PASSWORD` | where the document database is |
| Redis | `REDIS_URL`, `REDIS_PASSWORD` | shared rate-limit counters; without it each backend counts alone |
| Files | `STORAGE_DRIVER`, `LOCAL_STORAGE_ROOT`, `S3_*`, `MINIO_*` | `local` (now): files go to `backend/var/objects`; `s3`: files go to MinIO |
| Sign-in | `JWT_PRIVATE_KEY_BASE64`, `JWT_PUBLIC_KEY_BASE64` | the key pair that signs sessions |
| Encryption | `FIELD_ENCRYPTION_KEY_BASE64`, `FIELD_HMAC_KEY_BASE64` | encrypt names, phone and NRC numbers. **If these are lost, those fields cannot be read again: back up `.env` safely** |
| AI | `AI_SERVICE_URL`, `AI_SERVICE_TOKEN`, `ANTHROPIC_API_KEY`, `CHAT_LLM_MODEL`, `CHAT_LLM_DAILY_LIMIT` | where the AI service is; the shared token; Claude is off while the key is empty |
| Push | `FCM_SERVICE_ACCOUNT_FILE`, `PUSH_POLL_MS`, `PUSH_MAX_AGE_MIN` | the Firebase key file (empty: push is off, section 18); how often new notifications are looked for; how old one may be and still be pushed |
| Chatbot search | `CHAT_RETRIEVAL`, `CHAT_MODELS_DIR`, `CHAT_MEANING_SLOTS`, `CHAT_MEANING_WAIT_MS` | `auto`: the meaning search is used when its models are downloaded (`keywords` switches it off); where the models are; how many questions it handles at once, and how long one waits before keywords alone answer (section 9.4) |
| Demo | `SEED_DEMO_PASSWORD` | the password of the four demo accounts |

## 5. The backend

### 5.1 What it is and how it is organised

The backend is a NestJS application: a web server that answers requests under `http://localhost:3000/api/v1/…`. Its source is in `3-application-logic/backend/src`, in three folders that match the architecture:

| Folder | What is inside |
|---|---|
| `gateway/` | What every request passes through: sign-in check, permissions, rate limits, validation, error format, logging, upload checks |
| `services/` | One folder per feature: `auth`, `users`, `patients`, `clinical`, `imaging`, `ai`, `chatbot`, `sync`, `notifications`, `fhir`, `admin`, `audit` |
| `persistence/` | Talking to stores: `database` (PostgreSQL through Prisma, and MongoDB), `storage` (files), `crypto` (field encryption), `mongo` (collection rules), `seed.ts` (demo data) |

Each feature folder has the same three kinds of file:
- a **controller** (`*.controller.ts`): the routes, and the permission each one needs;
- a **service** (`*.service.ts`): the rules and the database work;
- a **DTO** file (`*.dto.ts`): the exact shape of what may be sent and what comes back.

### 5.2 How it starts

`main.ts` is the first file that runs. It reads `.env`, builds the application, applies the security settings and starts listening on the port.

![main.ts](report/img/code-backend-main.png)

`main.ts` calls `configureApp`, which sets up the web layer in the order a request meets it: a request number for the logs, the `/api/v1` prefix, security headers (Helmet), which websites may call the API (CORS), and the body reader with its size limit and its depth check (section 5.5). The end-to-end tests call the same function, so they test exactly what runs.

![configure-app.ts](report/img/code-backend-configure-app.png)

### 5.3 Four guards on every request

`app.module.ts` registers four guards that run on **every** route, in this order. A route is closed unless the code says otherwise ("deny by default").

![The guards in app.module.ts](report/img/code-backend-guards.png)

1. **AppThrottlerGuard:** at most 600 requests a minute from one network address.
2. **JwtAuthGuard:** the request must carry a valid session token. Only routes marked `@Public()` (sign-in, health) skip this.
3. **UserRateLimitGuard:** at most 120 requests a minute per account.
4. **PermissionsGuard:** the account's roles must include the permission the route asks for.

The permissions guard compares what the route needs with what the user has, and writes an audit entry when it refuses:

![permissions.guard.ts](report/img/code-backend-permissions-guard.png)

- **Roles:** `PATIENT`, `CLINICIAN`, `PATHOLOGIST`, `ADMIN`.
- **Permissions** are codes such as `patient:read` or `user:manage`. Roles hold permissions, and users hold roles.
- **Every route and who may use it** is listed in [access-matrix.md](access-matrix.md) (73 routes). That file is generated from the code with `npm run access:matrix`, and the quality gate fails if it is out of date.

### 5.4 One feature from top to bottom: deleting an account

The **route** says which address it answers, which permission it needs, and what it returns:

![users.controller.ts: the delete route](report/img/code-backend-delete-route.png)

The **service** holds the rules. It refuses the administrator's own account and any account named in the clinical record. Otherwise it deletes the account and writes the audit entry in one database transaction (both happen or neither does). Last, it removes the account's chats from MongoDB.

![users.service.ts: delete](report/img/code-backend-delete-service.png)

Every feature follows this pattern: controller → service → Prisma (database) → audit.

### 5.5 Security that is built in

| Protection | How |
|---|---|
| Passwords | Stored only as Argon2id hashes (64 MB memory, 3 passes). Nobody, including an administrator, can read a password. At least 12 characters |
| Sessions | A short access token (15 minutes), signed with an Ed25519 key pair, plus a refresh token (14 days) that is replaced on every use. A stolen, reused refresh token ends the whole session family |
| Lockout | 5 wrong passwords lock the account for 15 minutes |
| Personal fields | Names, phone and NRC numbers are encrypted in the database (AES-256-GCM). The NRC can still be matched exactly through a keyed hash |
| Audit log | Every important action is recorded. The table only accepts new rows, and each row carries a hash of the row before it, so any later change is detected |
| Input | Every request body is validated against its DTO; unknown fields are rejected |
| Deeply nested JSON | Refused with `400 JSON_TOO_DEEP` before it is read, when it is nested more than 32 levels (added 2 December 2026) |
| Uploads | Size limits, file-type checks by content, DICOM header checks; slides lose their label pictures and identifying tags before the AI sees them |
| A crowd signing in | Password checks use at most 3 of Node's 4 worker threads, so signed-in people are never held up (added 2 December 2026) |

The audit chain is enforced by the database itself, not only by the application:

![The audit log trigger](report/img/code-db-audit-chain.png)

On the admin website, **Audit log › Check integrity** re-computes the whole chain. The newest rows, and how each one carries the hash of the row before it, are in section 6.7.

**What the attack tests found (2 December 2026).** 61 attacks were run against a second copy of the backend (port 3100, same database), so the running system was not slowed down. They tried SQL injection in sign-in, searches, ids, paging and the sync cursor (including `UNION SELECT`, `DROP TABLE` and the time-based `pg_sleep`); SQL stored in names and notes; MongoDB operators such as `$where`; extra fields; forged and tampered tokens; wrong roles; very large, malformed and deeply nested bodies; an `.exe` renamed `.dcm`; 400 requests at once from one account; and 15 password guesses. SQL injection cannot work here, because every query is parameterised by Prisma. Every attack was refused or harmless, except one kind: a body nested 20,000 or more levels deep made the validation step run out of stack and answer 500. The server kept working, but a refusal is right, so a depth check now runs before the body is read. After the fix: 61 of 61. The list is in [security.md](security.md).

![http-middleware.ts: the depth check](report/img/code-backend-deep-json.png)

The second fix came from the 1,000-user test (section 12.3). Checking a password with Argon2 is slow on purpose, and it runs on Node's small pool of 4 worker threads, which also signs every token. In a crowd, the password checks filled the pool and everyone waited. A small gate now lets password checks use at most 3 threads at a time; the others wait their turn in order:

![password.ts: ConcurrencyGate](report/img/code-backend-password-gate.png)

### 5.6 Backend commands

Run these in `3-application-logic\backend`:

| Task | Command |
|---|---|
| Install packages | `npm ci` |
| Build | `npm run build` |
| Start (built code) | `npm run start:prod` |
| Start and restart on every save | `npm run start:dev` |
| Unit tests | `npm test` |
| End-to-end tests (no database needed) | `npm run test:e2e` |
| Database tests (need PostgreSQL, MongoDB and Docker's MinIO) | `npm run test:db` |
| Whole workflows on the live system | `npm run test:workflows` |
| Format and lint | `npx prettier --write src test` and `npm run lint` |
| Rebuild the API description | `npm run openapi:export` |
| Rebuild the route list | `npm run access:matrix` |
| Reset the demo passwords | `npm run db:reset-demo` |

### 5.7 The API explorer

http://localhost:3000/api/docs lists every route with its inputs and outputs. To try one: sign in through `POST /api/v1/auth/login`, copy the `accessToken`, click **Authorize** and paste it. The same description is saved in `2-api-gateway/openapi/openapi.json`, which Postman and Insomnia import directly. To test by hand, `2-api-gateway/api-endpoints.txt` lists every request (and the AI service's) with who may call it and an example body; `npm run openapi:export` writes both files, and the quality gate fails when either is out of date.

### 5.8 Adding a new route

1. Pick the feature folder in `src/services/` (or create one with a module, controller and service).
2. Describe the input and output in the `*.dto.ts` file.
3. Add the method to the service. Record an audit entry for anything that changes data.
4. Add the route to the controller with `@RequirePermissions('…')`.
5. Write a test: a unit test next to the file (`*.spec.ts`), or a database test in `test/db/`.
6. Run `npm run openapi:export` and `npm run access:matrix`.
7. Run the gate: `powershell -ExecutionPolicy Bypass -File 6-infrastructure\scripts\quality-gate.ps1 backend`.

### 5.9 One AI analysis through the pipeline

This picture is one real run of `node docs\report\tools\pipeline-run.mjs` against the running system. It makes a throwaway clinician, registers a synthetic patient and follows one analysis from start to finish. Every call goes through the same steps as the phone app's: the web layer (5.2), the four guards (5.3), validation, the service, the databases and the audit log.

![The backend pipeline, step by step](report/img/term-pipeline.png)

What happens in order:

1. **Ready?** `/health/ready` checks PostgreSQL, MongoDB and the AI service.
2. **Sign-in** returns a 15-minute access token.
3. **The patient and the screening record** are saved in PostgreSQL. The name is encrypted, and the server works out the PSA density itself.
4. **No consent, no analysis:** the first request is refused with `409 CONSENT_REQUIRED`.
5. **With consent,** the request is accepted at once with `202` and a job in the state `QUEUED`. The backend does not make the phone wait for the AI.
6. **The job runner** claims the job (`RUNNING`), sends the inputs to the AI service, stores the report in MongoDB, and marks the job `SUCCEEDED` with an audit entry, in one transaction. Clinical values alone take well under a second; an MRI exam with a slide takes about 2 to 3 minutes on this laptop.
7. **The report** says which models ran, which did not and why, and the accuracy figures of the versions that ran.

The job runner is this function in `ai.service.ts`:

![ai.service.ts: run()](report/img/code-backend-ai-run.png)

### 5.10 Testing the API with Postman and Insomnia

`2-api-gateway/collections` has ready-made requests for both programs: **48 requests in 10 folders**, in the order a real session uses them, each with checks on the answer. Its [README](../2-api-gateway/collections/README.md) gives the import steps.

| Folder | What it checks |
|---|---|
| 0. Health | the server, its databases and the AI service answer |
| 1. Sign in and tokens | an unknown e-mail is refused; sign-in; *who am I*; the session is renewed |
| 2. Patients and screening records | register, list, open, update with the version last seen, a record (PSA density worked out), a free PSA above the total refused |
| 3. Consent and AI analysis | refused without consent (409); consent; the analysis; the model list and accuracy; the result (Postman repeats it until it is ready); the explanations |
| 4. Assistant | an answer with its sources; an emergency sent to urgent care |
| 5. Sync and notifications | the phone's pull and the message list |
| 6. Patient app | the patient's own record; another patient's list refused (403) |
| 7. Administrator | users, roles, the audit chain check, activity, the FHIR summary |
| 8. Security checks | no token (401), wrong role (403), SQL injection in sign-in and search, an extra field, a bad id, JSON nested too deeply |
| 9. Sign out | the signed-out token no longer works |

**In Postman:** import the two Postman files, choose the environment *PCa mHealth - local*, type the three passwords into it (throwaway accounts, section 3.6), and click **Run collection**. **In Insomnia:** import `PCa-mHealth.insomnia.json` and use the Collection Runner. The three files are written by `build.mjs` from one list, so the two programs always test the same thing. No password is ever written into them.

This is part of that list, the security folder:

![build.mjs: the security checks](report/img/code-api-collection.png)

**The latest run.** `report.ps1 api` runs the same collection with **Newman**, Postman's own command-line runner, against the running system. On 3 December 2026: **48 of 48 requests and 86 of 86 checks passed in 8.0 seconds**, with the trained models answering.

![Newman's summary](report/img/api-run-summary.png)

![Every request and its checks](report/img/api-run-requests.png)

![How long each request took](report/img/chart-api.png)

Sign-ins take 200 to 300 ms because passwords are checked with Argon2id, which is slow on purpose. The chat question takes the longest because the meaning search runs a language model. Everything else answers in under 50 ms.

The AI result that Postman received, word for word (only the first 80 lines):

![The AI analysis result in the API](report/img/api-ai-result.png)

## 6. The databases

### 6.1 What is stored where

| Data | Where | Why there |
|---|---|---|
| Accounts, roles, patients, screenings, consents, scans and slides (the records), AI jobs, notifications and the phones they are pushed to, sync history, audit log | PostgreSQL 18, database `pca_mhealth`, 21 tables | Structured records with strict rules and links between them |
| AI reports, AI logs, scan technical details, chatbot conversations | MongoDB 8.3, database `pca_mhealth`, 4 collections | Documents whose shape varies |
| Uploaded scan and slide files | the folder `3-application-logic/backend/var/objects` | Large files do not belong in a database |
| Rate-limit counters | Redis (Docker) | Fast, shared, temporary |

![The 21 tables](report/img/term-tables.png)

### 6.2 PostgreSQL: how the tables were made

The tables are **not** created by hand. They are described in one file, `3-application-logic/backend/prisma/schema.prisma`. This is the part that describes a user account:

![schema.prisma: the User model](report/img/code-backend-prisma-user.png)

From that file, the tool **Prisma** generates:
- **migrations:** SQL files in `5-data-persistence/postgresql/migrations/`, one folder per change, in date order. They are the history of the database, and they are in Git.
- **the Prisma client:** the typed code the backend uses to read and write (`this.prisma.user.findUnique(…)`).

**To change the database:**

1. Edit `schema.prisma`.
2. Create the migration and apply it to your database:
   ```powershell
   cd 3-application-logic\backend
   npm run db:migrate:dev -- --name describe_the_change
   ```
3. Read the new SQL file in the migrations folder. Special rules (such as the audit triggers) are written into it by hand.
4. Commit the schema and the migration together.

**To apply existing migrations** (done by `dev-up.ps1`): `npx prisma migrate deploy`. It only ever adds what is missing.

**To check:**

![prisma migrate status](report/img/term-migrate.png)

> **Never run `prisma migrate reset`.** It deletes every table and all data.

### 6.3 MongoDB: collections with rules

MongoDB would accept anything, so each collection has a validator: a rule the server checks on every write. They are defined in `src/persistence/mongo/collections.ts` and applied with:

```powershell
npm run db:mongo:migrate
```

| Collection | Holds |
|---|---|
| `ai_reports` | the result of each AI analysis, with its "MOCK" or "RESEARCH_MODEL" label |
| `ai_inference_logs` | a technical log of each model run |
| `imaging_metadata` | technical fields of uploaded scans (never the patient's name) |
| `chatbot_conversations` | chats; deleted automatically 180 days after the last message |

### 6.4 Looking at the data

- **PostgreSQL:** open **pgAdmin 4** › Servers › PostgreSQL 18 › Databases › `pca_mhealth` › Schemas › public › Tables. Right-click a table › View/Edit Data › All Rows.
- **MongoDB:** open **MongoDB Compass**, connect to `mongodb://localhost:27017`, open `pca_mhealth`.

Reading is always safe. **Do not add, change or delete rows by hand:**
- A typed-in account cannot sign in, because passwords are stored as hashes and some fields are encrypted.
- A hand-deleted row breaks links between records.
- A hand-edited audit log fails its integrity check.

Use the admin website or the API instead. The full guide is [local-databases.md](local-databases.md).

### 6.5 Backups

```powershell
# PostgreSQL: one file
& "C:\Program Files\PostgreSQL\18\bin\pg_dump.exe" -h localhost -U pca -d pca_mhealth -Fc -f D:\backups\pca_mhealth.dump

# Restore into an empty database
& "C:\Program Files\PostgreSQL\18\bin\pg_restore.exe" -h localhost -U pca -d pca_mhealth --no-owner --no-privileges D:\backups\pca_mhealth.dump
```

- **MongoDB:** copy it to another server or database name with the project's tool (below), or install the free *MongoDB Database Tools* for `mongodump` and `mongorestore`.
- **Files:** copy the folder `3-application-logic/backend/var/objects`.
- **`.env`:** keep a copy somewhere safe. Without its encryption keys, the encrypted fields in a backup cannot be read.

The copy tool walks through every collection and copies its rules, its indexes and its documents:

![copy-mongo.ts](report/img/code-db-copy-mongo.png)

### 6.6 How the databases were moved onto this PC

Until 29 September 2026 PostgreSQL and MongoDB ran inside Docker. They were moved to the servers installed on the PC in six steps: create the login and database, dump and restore PostgreSQL, create the MongoDB login, copy the collections, change two lines in `.env`, and switch the Docker copies off. Every table had the same number of rows afterwards, and the audit chain still verified. The exact commands, and how to switch back, are in [local-databases.md](local-databases.md). The move also made the system faster under load (section 12.2).

### 6.7 The databases from the command line

These pictures are the real databases on this PC on 3 December 2026, read with `psql` (it comes with PostgreSQL 18) and a small read-only Node script. The queries are in `docs/report/tools/sql`. They read counts, model versions and hashes only, never names or results. Every row comes from the synthetic demo data and from test runs.

**How much is stored:**

![PostgreSQL: rows per table](report/img/term-db-counts.png)

**The AI model registry and the newest analyses.** Only the versions the AI service runs now are `ACTIVE`; older and mock versions are `REGISTERED`. The newest analysis used all five models (an MRI exam and a slide) and took about two minutes; clinical values alone take a fraction of a second.

![PostgreSQL: ai_models and ai_jobs](report/img/term-db-ai.png)

**The audit log.** Each row's `prev_hash` is the `row_hash` of the row before it, so a row that is changed or removed breaks the chain, and **Check integrity** on the admin website finds it. (The numbers in `seq` go up by two because both the table's default and the trigger take a number from the same sequence; the chain does not depend on them.)

![PostgreSQL: the newest audit rows](report/img/term-db-audit.png)

**MongoDB.** All four collections have a validator that the server checks on every write (section 6.3). The newest AI report is shown without its patient reference:

![MongoDB: collections and the newest AI report](report/img/term-db-mongo.png)

To look yourself: `node docs\report\tools\db-peek.mjs` for MongoDB, and for PostgreSQL:

```powershell
$env:PGPASSWORD = "<the pca password from .env>"
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -h localhost -U pca -d pca_mhealth -X -f docs\report\tools\sql\counts.sql
```

## 7. Docker

Docker runs a program in a sealed box called a **container**, with its data in a **volume** that survives restarts. This project uses Docker only for helper services, so nothing has to be installed for them.

`6-infrastructure/docker/docker-compose.yml` lists the containers:

![docker-compose.yml](report/img/code-docker-compose.png)

| Service | What it is | Port | Used now? |
|---|---|---|---|
| `redis` | fast counters for rate limits | 6379 | yes |
| `minio` | S3-style file storage, with a web console on 9001 | 9000, 9001 | by the database tests; by the app only when `STORAGE_DRIVER=s3` |
| `qdrant` | vector search | 6333 | not yet (`VECTOR_STORE=memory`) |
| `postgres`, `mongo` | the old Docker databases, kept as a backup | 5433, 27018 | no: they are in the optional `docker-db` profile and stay off |

**Commands** (Docker Desktop must be running; wait for "Engine running"):

```powershell
$compose = "6-infrastructure\docker\docker-compose.yml"

docker compose -f $compose --env-file .env up -d        # start
docker compose -f $compose --env-file .env ps           # what is running
docker compose -f $compose --env-file .env logs redis   # one service's messages
docker compose -f $compose --env-file .env restart minio
docker compose -f $compose --env-file .env stop         # stop, keep the data
```

![docker compose ps](report/img/term-docker.png)

- **`stop` keeps everything.** `down` removes the containers but keeps the volumes. **`down -v` deletes the volumes and their data: do not use it** unless you mean to.
- **To use the Docker databases again:** set the ports in `DATABASE_URL` and `MONGO_URL` to 5433 and 27018, then run `dev-up.ps1 -DockerDatabases`.
- **A password change** for Redis or MinIO needs the container recreated: `docker compose -f $compose --env-file .env up -d --force-recreate redis minio`.

## 8. The AI service

A separate Python program (FastAPI) in `4-ai-intelligence-layer/ai-services`. Only the backend may call it, with the shared `AI_SERVICE_TOKEN`.

| Route | What it does |
|---|---|
| `GET /v1/health` | says it is up, whether the models are your **trained research models** or **development mocks**, whether Claude writes chat answers, and how chat passages are found |
| `GET /v1/models` | the list of models and their versions |
| `POST /v1/infer` | runs an analysis; the MRI volumes come as multipart parts (contract v0.7) |
| `POST /v1/chat/answer` | finds the reviewed passages for a question and returns the answer |

### 8.1 The five trained models

The owner trained five models on Kaggle, on public data, and the AI service runs them ([ADR-015](decisions/ADR-015-owner-trained-research-models.md)). The backend sends what the patient has; the service's model router runs every model whose inputs are there, and the combination model joins their results:

![The five models and what each needs](report/figures/component-ai-models.png)

| Model | What it reads | What it gives | Explanation |
|---|---|---|---|
| 1. U-Net | the MRI exam: three volume files (T2W, ADC, high b-value DWI) | the prostate's outline and volume; the lesion outline (5 fold models averaged): its highest probability and its volume | none |
| 2. ResNet-50 | the same MRI exam, slice by slice | a score: the mean of the 3 most suspicious slices, averaged over 5 fold models | Grad-CAM heatmap on the slice |
| 3. ANN | age, PSA, prostate volume, PSA density and, when known, PI-RADS | a score, with and without PI-RADS | SHAP: how much each value moved the score |
| 4. Patch-CNN + MIL | up to 2 H&E biopsy slides, de-identified by the backend | the ISUP grade group from the 16 tiles with the most tissue, and the chance of grade group 2 or higher (5 fold models averaged) | none: this version gives every tile the same weight |
| 5. XGBoost fusion | the clinical values and the results of models 1 to 3 | a combined score, with or without MRI | SHAP |

- A model runs only when it has its inputs. The report lists the others, each with its reason, for example *"Needs a whole MRI exam as three volume files"*.
- Without the model files, or with `AI_MODELS=mock` in `.env`, the service uses labelled development mocks (*"DEVELOPMENT MOCK DATA — NOT A CLINICAL RESULT"*).
- **Model 5 gives no percentage for now.** The saved file stopped training after 18 trees, so its scores are squeezed into a narrow band (0.44 to 0.57 without MRI). The report gives it as *"Combined score 0.56"*, says to compare patients by it, and applies no cut-off. The owner's version 2 notebook re-saves the model; once it is installed again, the percentage and the cut-off come back.
- DRE, free PSA, biopsy history, family history and symptoms are recorded and sent, but the models do not use them, because they are not in the PI-CAI data the models learnt from. The report says so.

How the fusion decides what it may say (`app/research/providers.py`):

![providers.py: the fusion's score](report/img/code-ai-fusion-score.png)

Model 4 prepares a slide exactly as the owner's notebook did (level 1 of the slide, 16 tiles of 256 × 256 pixels with the most tissue, stain normalisation), then its five fold models grade it:

![histopathology.py](report/img/code-ai-slide-grade.png)

Before a slide goes to the AI, the backend makes a copy without the label and macro pictures and without identifying tags (security review item R-1). A slide that cannot be cleaned is not sent, and the app says *Not sent to the AI* with the reason:

![deidentify-slides.ts](report/img/code-backend-slide-deidentify.png)

The models were tested one by one and together; the results are in [ai-model-test-report.md](ai-model-test-report.md).

### 8.2 How accurate they are

The accuracy figures are never typed in. They come from the owner's notebooks' stored results: every exam or slide was scored by a fold model that had not seen it in training (out-of-fold cross-validation). `python -m app.research.evaluation` writes them into `4-ai-intelligence-layer/model-registry/evaluations`, `npm run ai:evaluation` stores them with each model version (audited), and the report shows the figures of the versions that ran.

**AUC** says how well a model's score separates people with clinically significant cancer from people without it (for the slides: grade group 2 or higher). 0.5 is chance and 1.0 is perfect.

![Accuracy of the five models](report/img/chart-model-auc.png)

| Model | AUC (95% range) | Tested on |
|---|---|---|
| U-Net (lesion outline) | 0.69 (0.65–0.72) | 1,500 MRI exams, PI-CAI |
| ResNet-50 | 0.79 (0.77–0.82) | 1,500 MRI exams, PI-CAI |
| ANN, with PI-RADS | 0.87 (0.85–0.89) | 1,500 exams, PI-CAI |
| ANN, without PI-RADS | 0.71 (0.68–0.74) | 1,500 exams, PI-CAI |
| Patch-CNN + MIL | 0.90 (0.90–0.91); quadratic weighted kappa 0.80 | 10,614 biopsy slides, PANDA |
| XGBoost, with MRI | 0.87 (0.85–0.88) | 1,500 exams, PI-CAI |
| XGBoost, without MRI | 0.74 (0.71–0.77) | 1,500 exams, PI-CAI |

The same models, hospital by hospital. When the spread is more than 0.05, the report adds *"interpret with care"*:

![Accuracy by hospital](report/img/chart-model-hospitals.png)

| Model | PCNN (350 exams) | RUMC (800) | ZGT (350) |
|---|---|---|---|
| U-Net | 0.63 | 0.69 | 0.76 |
| ResNet-50 | 0.68 | 0.82 | 0.84 |
| ANN, with PI-RADS | 0.79 | 0.89 | 0.90 |
| XGBoost, with MRI | 0.77 | 0.89 | 0.91 |

**What these figures do not say.** They are internal figures from three Dutch hospitals and two laboratories, with the settings chosen on the same data, so they may be slightly optimistic. Nobody knows yet how the models do on Zambian patients and scanners (section 15).

When a model ran its version without MRI, the report shows that version's figures, not the better ones of the full model (fixed on 1 December 2026):

![ai.service.ts: the figures of the version that ran](report/img/code-backend-accuracy-without-mri.png)

### 8.3 Installing, running and testing

| What | How |
|---|---|
| Install the libraries (once, about 1 GB) | `.venv\Scripts\python -m pip install -e ".[dev,research]"` |
| Install the models (once, about 1.2 GB, from `Downloads\AI Models`) | `.venv\Scripts\python -m app.research.install`; every file is checked against its pinned SHA-256 sum |
| Check | `GET /v1/health` says `"mode": "research-model"` after a restart (`dev-down.ps1`, `dev-up.ps1`) |
| Use the mocks on purpose | `AI_MODELS=mock` in `.env` (`research` refuses to start without the models) |
| Accuracy figures | `python -m app.research.evaluation` writes them from your notebooks' stored results into `4-ai-intelligence-layer/model-registry/evaluations`; then `npm run ai:evaluation` in the backend stores them per model version (audited). The report shows them. |

An MRI exam is three volume files (T2W, ADC, high b-value DWI). The first analysis after a start loads the networks (about 23 s on this laptop); an exam then takes about 41 s, and each slide about 43 s (at most 2 per analysis), so `AI_TIMEOUT_MS` is 300,000. One analysis runs at a time. Slides are sent only as copies with their label pictures blanked; a slide that could not be cleaned says *Not sent to the AI* with the reason.

**Commands** (in `4-ai-intelligence-layer\ai-services`):

| Task | Command |
|---|---|
| Install (first time) | `py -3 -m venv .venv` then `.venv\Scripts\python -m pip install -e ".[dev]"` |
| Run | `.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000` |
| Tests | `.venv\Scripts\python -m pytest -q` |
| Lint and types | `.venv\Scripts\python -m ruff check .` and `.venv\Scripts\python -m mypy` |
| Download the meaning-search models (once, about 880 MB) | `.venv\Scripts\python -m app.chat.embeddings download` |
| Measure the assistant's search on the question sets | `.venv\Scripts\python -m app.chat.evaluate` |

## 9. The chatbot, end to end

### 9.1 The path of one question

1. The person types or speaks a question in the app. Speech is turned into text by the phone.
2. The app sends the text to the backend: `POST /api/v1/chat/conversations/{id}/messages`.
3. The backend checks the permission (`chatbot:use`) and the limit (30 questions an hour per account).
4. **Safety rules** look at the question. An emergency, self-harm, a medicine dose, or a patient asking what their own results mean gets a fixed, careful reply. Nothing is looked up.
5. **Small talk** ("hello", "how are you", "tell me a joke") gets a friendly fixed reply.
6. Otherwise the backend asks the AI service, which **searches the reviewed knowledge base**: it finds the passages that share the question's key words, chooses the article closest in meaning, and the best-matching section of it.
7. If Claude is switched on, Claude writes a short answer **from those passages only**. If not, or if anything fails, the passages are quoted word for word.
8. The backend checks the answer: it must have a source and must not contain a dose.
9. Question and answer are stored in MongoDB. The audit log records that a question was asked, never its words.
10. The app shows the answer with its sources, the content's review status and a disclaimer.

Steps 4 to 8 are this one function:

![chatbot.service.ts: answer()](report/img/code-chat-answer-flow.png)

### 9.2 The safety rules

They are plain pattern checks in `src/services/chatbot/chat-safety.ts`, so they behave the same every time and can be tested:

![chat-safety.ts: checkQuestion](report/img/code-chat-safety-rules.png)

### 9.3 Small talk

There are 18 kinds of casual message, each with a reply for patients and one for clinicians:

![chat-safety.ts: two small-talk intents](report/img/code-chat-small-talk.png)

**To add a phrase,** add it to the `pattern` of the right intent, or add a new block to the `INTENTS` list in `chat-safety.ts`. Then add a line to the table in `chat-safety.spec.ts` and run:

```powershell
cd 3-application-logic\backend
node node_modules\jest\bin\jest.js src/services/chatbot
```

Only a message that is *nothing but* small talk counts: "hello, is my PSA bad?" still gets the safety reply.

### 9.4 The knowledge base

The assistant can only say what is in two files in `4-ai-intelligence-layer/knowledge-base/en/`:
- `patient-learn.json`: the app's Learn articles, word for word;
- `clinician-reference.json`: reference cards (PI-RADS, grade groups, PSA density, DRE findings, reading the AI report).

![patient-learn.json](report/img/code-ai-knowledge-base.png)

Every section of every article is one **passage** the assistant can use. Passages are found in two steps ([ADR-013](decisions/ADR-013-hybrid-retrieval-medcpt.md)):

1. **Keywords (BM25) decide whether the question is covered.** A passage must share enough of the question's words (a score of 2.0 or more). This needs no model, and every match can be explained by the words it shares with the question.
2. **Meaning (MedCPT) chooses the article.** A biomedical model from the US National Library of Medicine turns the question and each passage into 768 numbers, and the article with the passage closest in meaning comes first. If even the closest passage is far from the question (a score under 52.0), the answer is "no reviewed information".
   - "Are African men more likely to get it?" now gets the article on who is at higher risk. The keywords alone preferred the one about the gland.
   - "What is the treatment for malaria?" is refused. It only shares the word "treatment" with a screening passage.
3. **Keywords choose the section inside that article.** The model scores the sections of one article almost the same, so the keywords decide there: "What does PI-RADS 4 mean?" gets the five PI-RADS categories.

![retrieve.py](report/img/code-ai-retrieve.png)

![answer.py: _rank](report/img/code-ai-rank.png)

The model runs inside the AI service, without the internet. It is a 12-layer BERT encoder written with numpy, so it needs no PyTorch:

![embeddings.py: _encode](report/img/code-ai-encoder.png)

`answer.py` then decides: no passage left means "no reviewed information"; with Claude, Claude writes from the three best passages; otherwise the best passages are quoted.

![answer.py](report/img/code-ai-answer.png)

**Setting up the meaning search (once).** In `4-ai-intelligence-layer\ai-services`, run `.venv\Scripts\python -m app.chat.embeddings download`.
- It fetches the two MedCPT encoders (about 880 MB) into `models\`. Git ignores that folder.
- It refuses any file whose checksum differs from the pinned one.
- Then restart the AI service. A few seconds later, the health check says `chat_retrieval: keywords+meaning (MedCPT)`.
- Without the models, the assistant answers with keywords only, as it did before. `dev-up.ps1` reminds you to download them.

**Under heavy load** the meaning search handles 6 questions at a time on this laptop (`CHAT_MEANING_SLOTS`). A question that waits more than half a second for its turn (`CHAT_MEANING_WAIT_MS`) is answered with keywords only, so answers stay within 2 seconds. The health check counts those questions (`chat_meaning_busy`). With 100 clinicians asking at once, none needed it ([performance.md](performance.md)).

**To change what the assistant knows:**

1. Edit the JSON file. Keep each section short and complete in itself, and give every article a source.
2. If you changed `patient-learn.json`, copy it over `1-presentation-layer/mobile-app/assets/education/en/articles.json`. A test fails if the two differ.
3. Restart the AI service. It reads the files when it starts, and works out the new passages' meaning vectors in the background (about 12 seconds).
4. Run its tests: `.venv\Scripts\python -m pytest -q`.
5. Check the search on the question sets: `.venv\Scripts\python -m app.chat.evaluate`. It shows which questions changed their answer, and the meaning scores next to the 52.0 floor. Add new kinds of questions to `app/chat/eval_sets.py`.

The content says *"Draft for review by a qualified clinician"* until a clinician signs it off. Record a sign-off by changing `reviewStatus` in the file and noting the reviewer and date in the development log.

### 9.5 Claude (optional, costs money)

Claude is **off** on this PC: the health check says `chat_writer: quotes`. To switch it on:

1. Create an API key at console.anthropic.com (Settings → API keys), and add a little credit under Billing. A spending limit there caps the cost.
2. Open the root `.env` and put the key after `ANTHROPIC_API_KEY=`, with no spaces or quotes. Never put it in a chat, an email or the code.
3. Restart the services: `6-infrastructure\scripts\dev-down.ps1`, then `6-infrastructure\scripts\dev-up.ps1`.
4. Open http://127.0.0.1:8000/v1/health. It should say `chat_writer: claude:claude-haiku-4-5-20251001`.
5. Make one real call (costs a fraction of a cent). In `4-ai-intelligence-layeri-services`, run `$env:ANTHROPIC_API_KEY_LIVE_TEST = '1'; .venv\Scripts\python -m pytest tests	est_chat_claude.py -k live -q`. One test should pass.
6. In the app, ask the assistant "What does a PSA test measure?". The answer should carry the label *"Written by AI (Claude) from the sources below"*. If it is quoted word for word instead, the call failed: check the key, the credit and the internet connection.

To switch Claude off again, empty `ANTHROPIC_API_KEY=` and restart. Another model can be set with `CHAT_LLM_MODEL=` in `.env`. The request works with every current Claude model, but measure the speed again (ADR-010).

What Claude is told:

![generate.py: the instructions](report/img/code-ai-claude-instructions.png)

- Claude only receives the three best passages, the last three questions and answers, and the question. Email addresses, NRC numbers and phone numbers are removed first.
- It must answer in a fixed JSON form (`covered`, `answer`, `citations`), which the API enforces (structured output). Only passages it cites become the sources.
- Limits: 8 seconds, no retries, at most `CHAT_LLM_DAILY_LIMIT` (2,000) answers a day. On any problem the passages are quoted instead, so the chat works without Claude.
- Answers written by Claude are labelled *"Written by AI (Claude) from the sources below"*.
- **Before real patients:** questions would be sent to Anthropic in the United States. That needs a data-protection review first (ADR-010).

### 9.6 What the person sees

| Empty chat | An answer with its source | Casual chat |
|---|---|---|
| ![Empty chat](report/img/app-chat-empty.jpg) | ![Answer](report/img/app-chat-answer.jpg) | ![Casual chat](report/img/app-chat-casual.jpg) |

| Past chats | Speaking a question |
|---|---|
| ![Past chats](report/img/app-chat-history.jpg) | ![Recording](report/img/app-chat-recording.jpg) |

These screens are drawn by the app's own code with synthetic data. The answer is the AI service's real answer to that question (quoted, because Claude is off), and the casual replies are the backend's real replies. In the recording picture a stand-in plays the part of the phone's speech service.

### 9.7 Testing the chatbot

| What | Command | Where |
|---|---|---|
| Safety rules and small talk (89 tests) | `node node_modules\jest\bin\jest.js src/services/chatbot` | `3-application-logic\backend` |
| The whole chat through the API and MongoDB (11 tests) | `node node_modules\jest\bin\jest.js --config ./test/jest-db.json --runInBand test/db/chatbot.int-spec.ts` | `3-application-logic\backend` |
| Search quality (keywords and meaning), and Claude with a stand-in | `.venv\Scripts\python -m pytest -q` | `4-ai-intelligence-layer\ai-services` |
| The search measured on the question sets | `.venv\Scripts\python -m app.chat.evaluate` | `4-ai-intelligence-layer\ai-services` |
| The chat screens | `flutter test test/features/chat` | `1-presentation-layer\mobile-app` |

## 10. The phone app

### 10.1 How it is organised

`1-presentation-layer/mobile-app/lib`:

| Folder | What is inside |
|---|---|
| `main.dart` | the first code that runs |
| `app/` | the routes (which screen is at which address, and who may open it) and the theme (colours, type, shapes) |
| `core/` | shared machinery: `network` (talking to the API), `db` (the encrypted database on the phone), `sync` (sending offline work later), `storage` (the session tokens), `uploads` |
| `features/` | one folder per feature: `auth`, `home`, `patients`, `clinical_server`, `patient`, `chat`, `sync`, `settings` |
| `shared/` | widgets used everywhere (the header, tiles, the assistant's face) and `audio` (read-aloud) |

`main.dart` opens the phone's encrypted database and the saved preferences, then starts the app:

![main.dart](report/img/code-app-main.png)

The only setting built into the app is the server's address. No secret is ever compiled in:

![app_env.dart](report/img/code-app-env.png)

### 10.2 Running the app

**On the emulator** (the backend must be running):

```powershell
flutter emulators --launch Galaxy_S9_Plus_API_29
cd 1-presentation-layer\mobile-app
flutter pub get      # only after pubspec.yaml changed
flutter run -d emulator-5554 --dart-define=API_BASE_URL=http://10.0.2.2:3000
```

`10.0.2.2` is how the emulator reaches this PC. While `flutter run` is open, press **r** to reload after a code change, **R** to restart the app, **q** to quit. In Android Studio, the run configuration **App - S9+ emulator** does the same.

**On a real Android phone by USB:**

1. On the phone: Settings › Developer options › USB debugging on. Plug it in and tap **Allow**.
2. `powershell -ExecutionPolicy Bypass -File 6-infrastructure\scripts\phone-usb.ps1` (it lets the phone reach the PC's port 3000).
3. `flutter run --dart-define=API_BASE_URL=http://localhost:3000`, or the Android Studio configuration **App - USB phone**.

**To make an installable file (APK):**

```powershell
flutter build apk --release --dart-define=API_BASE_URL=https://your-server.example
```

The file appears in `build\app\outputs\flutter-apk\app-release.apk`. A release build for the public also needs a signing key and an HTTPS server address.

### 10.3 How the app is put together

- **State** is managed with Riverpod: a *controller* holds the state of one screen and the screen redraws when it changes. The chat controller is a typical example:

![chat_controller.dart](report/img/code-app-chat-controller.png)

- **Talking to the server:** `core/network/api_client.dart` adds the session token to every request, renews it when it has expired, and turns server errors into plain messages.
- **Offline:** clinicians' work is saved first in an encrypted database on the phone (Drift with SQLCipher) and sent when the connection returns (`core/sync`). The server re-checks every change with the same rules as online.
- **Session tokens** are kept in the phone's secure storage, never in plain files.
- **Permissions:** the app only asks for the internet; the microphone, when it is first tapped; and, for patients after signing in, to show notifications (Android 13 and later, and only when the app is built with the Firebase settings, section 18).
- **Push notifications** (`core/push`): after a patient signs in, the phone is registered with the server, and it is removed again at sign-out (section 18).

### 10.4 Voice and reading aloud

Both use the phone's own speech services, behind small interfaces, so tests can replace them with stand-ins.

**Voice** (`features/chat/application/voice_input.dart`): the phone turns speech into text, and the app only receives the words.

![voice_input.dart](report/img/code-app-voice.png)

**Read-aloud** (`shared/audio/read_aloud.dart`): an article is read part by part, so the screen can highlight the part being read.

![read_aloud.dart](report/img/code-app-read-aloud.png)

The assistant's face is not a picture file. It is drawn by code, so it is sharp at every size:

![assistant_avatar.dart](report/img/code-app-bot-painter.png)

### 10.5 What it looks like

| Sign-in | Patient home (emulator) | Learn, dark mode |
|---|---|---|
| ![Sign-in](report/img/app-signin.jpg) | ![Home](report/img/app-home-device.jpg) | ![Learn](report/img/app-learn.jpg) |

| An article being read aloud (emulator) | Clinician home, dark mode |
|---|---|
| ![Article](report/img/app-article-device.jpg) | ![Clinician](report/img/app-clinician.jpg) |

**A clinician's work, on the emulator.** These are screenshots of the real app on the Galaxy S9+ emulator on 3 December 2026, signed in as a throwaway synthetic clinician. The patient *SYNTHETIC Manual Example* has a screening record with symptoms, AI consent, the synthetic MRI exam and a synthetic H&E slide from the demo data (section 19), and one analysis by all five trained models.

| Clinician home | Patients (all synthetic) | One patient |
|---|---|---|
| ![Clinician home](report/img/app-clinician-home-device.jpg) | ![Patients](report/img/app-patients-device.jpg) | ![One patient](report/img/app-patient-detail-device.jpg) |

| A screening record, with symptoms | The screening form: symptoms | Consent |
|---|---|---|
| ![Screening record](report/img/app-screening-record-device.jpg) | ![The form](report/img/app-form-symptoms-device.jpg) | ![Consent](report/img/app-consent-device.jpg) |

| The MRI exam and the slide | Adding a file: the MRI sequence | This patient's analyses |
|---|---|---|
| ![Images and slides](report/img/app-images-slides-device.jpg) | ![Add a file](report/img/app-upload-mri-device.jpg) | ![Analyses](report/img/app-ai-list-device.jpg) |

**The AI report**, top to bottom:

| AI results in the clinic | The result and the models used | Each model's result |
|---|---|---|
| ![AI results](report/img/app-ai-results-device.jpg) | ![Report 1](report/img/app-report-1-device.jpg) | ![Report 2](report/img/app-report-2-device.jpg) |

| The combined score and the heatmap | What moved the scores (SHAP) | Accuracy figures |
|---|---|---|
| ![Report 3](report/img/app-report-3-device.jpg) | ![Report 4](report/img/app-report-4-device.jpg) | ![Report 5](report/img/app-report-5-device.jpg) |

How to read the report:
- **Result.** *Probability: Not produced*, because Model 5 gives no percentage for now (section 8.1). *Grade group 2* comes from the slide model.
- **Each model's result.** The U-Net outlined a prostate of about 9 mL, with a highest lesion probability of 0.31. The ResNet-50 scored 90%, the clinical ANN 85%. The slide model gave grade group 2, with a 71% chance of grade group 2 or higher, which is above its 0.13 cut-off. The combined score was 0.60 with MRI, given as a score, not a risk.
- **Why.** The heatmap shows where on the MRI slice the ResNet-50 looked. The SHAP lists show how much each value moved a score: here PI-RADS moved the ANN's score most (+0.48).
- **Accuracy figures** are those of the versions that ran (section 8.2), with *"interpret with care"* where the hospitals differ.
- The MRI exam and the slide are synthetic pictures, so these numbers mean nothing medically. They show that every part works together.

The report screen shows each model's result and the accuracy figures with this code (`ai_screens.dart`):

![ai_screens.dart: the report](report/img/code-app-report-results.png)

**The patient's side.** Patients see their own values with *"Your clinician will explain what this means for you"*, their messages and the Learn articles. They never see the AI report (an owner decision).

| Patient home | My results | Messages |
|---|---|---|
| ![Patient home](report/img/app-home-device.jpg) | ![My results](report/img/app-my-results-device.jpg) | ![Messages](report/img/app-messages-device.jpg) |

### 10.6 App commands

Run these in `1-presentation-layer\mobile-app`:

| Task | Command |
|---|---|
| Get packages | `flutter pub get` |
| Check the code | `flutter analyze` |
| Format | `dart format lib test` |
| All tests | `flutter test` |
| One test file | `flutter test test/features/chat/chat_test.dart` |
| Build a debug APK | `flutter build apk --debug` |
| List devices | `flutter devices` |

## 11. The admin website

`1-presentation-layer/admin-panel-web`, a React application. Only administrators can sign in.

| Page | What it is for |
|---|---|
| Dashboard | what is happening in the phone app: sign-ins, records, sync health (counts only, no patient names) |
| Users | every account: roles, facility, switch off, unlock, reset password, **delete** |
| Roles & permissions | what each role may do |
| Patient accounts | link a patient's sign-in to their clinic record |
| FHIR export | export records for SmartCare Pro |
| Audit log | who did what, and **Check integrity** |

![The dashboard](report/img/admin-dashboard.png)

![Users](report/img/admin-users.png)

![Delete this account?](report/img/admin-delete.png)

These pictures show the real website, but the API's answers were replaced with synthetic ones while they were taken: the accounts are not real, and the dashboard's numbers were made up for the picture.

The dialog in that picture is this code in `src/pages/UsersPages.tsx`:

![UsersPages.tsx: the delete dialog](report/img/code-admin-delete-dialog.png)

**Commands** (in `1-presentation-layer\admin-panel-web`):

| Task | Command |
|---|---|
| Run for development | `npm run dev` |
| Tests | `npm test` |
| Tests with coverage | `npm run test:cov` |
| Lint, types | `npm run lint`, `npm run typecheck` |
| Build the files for a web server | `npm run build` (output in `dist/`) |

## 12. Tests and the quality gate

One script checks a whole part: formatting, lint, types, tests, build and a scan of the packages for known problems.

```powershell
$gate = "6-infrastructure\scripts\quality-gate.ps1"
powershell -ExecutionPolicy Bypass -File $gate backend
powershell -ExecutionPolicy Bypass -File $gate mobile
powershell -ExecutionPolicy Bypass -File $gate admin-web
powershell -ExecutionPolicy Bypass -File $gate ai
# The databases' tests (needs the databases and Docker):
powershell -ExecutionPolicy Bypass -File $gate db
# Every link in the docs works; are the manual's pictures current?
powershell -ExecutionPolicy Bypass -File $gate docs
# No password or key in Git:
powershell -ExecutionPolicy Bypass -File $gate secrets
powershell -ExecutionPolicy Bypass -File $gate all
```

`quality-gate.ps1` runs the real script, `quality-gate.sh`, with the `bash` that comes with Git for Windows. In **Git Bash** you can run that directly: `bash 6-infrastructure/scripts/quality-gate.sh backend`. Do not type `bash …` in PowerShell: on this PC it starts Windows' WSL, not Git Bash.

![The backend gate](report/img/term-gate.png)

**The rule the project has followed:** no commit unless the gate for the changed part passes. If a test fails, fix the code or, if the behaviour really should change, change the test and say why in the commit.

### 12.1 How many tests there are

![Tests in each part](report/img/chart-tests.png)

| Part | Tests at the latest full run | Date |
|---|---|---|
| Backend unit tests | 356 | 3 December 2026 (the gate picture above) |
| Backend end-to-end tests | 21 | 3 December 2026 |
| Backend database tests | 611 (95.4% of lines) | 1 December 2026 |
| Whole workflows on the live system | 14 | 1 December 2026 |
| AI service | 147, and 1 skipped (it would call the real Claude) | 1 December 2026 |
| Phone app | 310 (line coverage 91.7%), and 4 flows on the emulator | 1 December 2026 |
| Admin website | 81 (coverage 87.8%) | 1 October 2026 (unchanged since) |
| The API with Postman's runner | 48 requests, 86 checks | 3 December 2026 (section 5.10) |

### 12.2 Speed and load tests

`npm run perf` in `3-application-logic\backend` starts the real system on a fresh test database and runs 500 synthetic clinicians against it, each doing what the app does during a working day (open the app, pull changes, list and open patients, save a record). It also asks for AI analyses while they work, sends 100 phones' offline changes at the same moment, and signs 500 people in. It fails on any wrong answer or server error; the speed is measured and reported. Run it from PowerShell with Git's tools on the path (it needs openssl):

```powershell
$env:PATH = "C:\Program Files\Git\mingw64\bin;" + $env:PATH
cd 3-application-logic\backend
npm run perf
```

On 2 December 2026, **all 8 stages passed with 0 errors** in about 22,000 requests. The same test from 28 September, when the databases ran in Docker, is drawn next to it:

![The load test, September and December](report/img/chart-speed.png)

| Stage | 28 September | 2 December |
|---|---|---|
| Main run: 500 users, about 99 requests a second | P95 156 ms | **P95 27 ms** |
| Stress: 500 users acting every second | 133 requests a second, P95 5.1 s | **256 requests a second**, P95 2.0 s |
| AI analyses, one a second (the pipeline, with the mock models) | P95 545 ms | P95 173 ms |
| 20 AI analyses at the same moment | P95 1,027 ms | P95 497 ms |
| Sync: 100 phones × 20 changes at once | 18.3 s per phone | **4.8 s** per phone; all 2,000 saved once |
| 500 sign-ins, 25 at a time | P95 2.4 s | P95 3.1 s (Argon2id is slow on purpose) |

P95 means 95 out of 100 requests were at least this fast. The databases on the PC itself, without Docker's virtual network, are the main reason for the change. The proposal's targets (an AI result within 3 seconds, 500 users at once without slowing down, no offline change lost or saved twice) are met; the details are in [performance.md](performance.md).

### 12.3 1,000 people signing in at the same moment

`test/performance/login-burst.perf-spec.ts` sends **1,000 sign-ins in the same instant**, with no batching, while a clinician asks for two analyses with the trained models (clinical values only, and an MRI exam with a slide). Each person then opens the app. It is skipped unless you ask for it:

```powershell
cd 3-application-logic\backend
$env:PERF_BURST = '1'; npx jest --config ./test/jest-perf.json login-burst
```

![1,000 sign-ins at once](report/img/chart-rush.png)

- **The first run** found that nobody's sign-in finished until almost all had: half the people waited 110 seconds, and every signed-in request waited behind the password checks (2.6 s for the first request). The reason is in section 5.5: the password checks filled Node's 4 worker threads.
- **After the fix** (`ConcurrencyGate`), half the people were signed in after 68 s, and a signed-in person's first request took 14 ms (P50) instead of 2.6 s. Everyone was signed in after 137 s instead of 113 s, because the password checks now have one thread fewer. All 1,000 sign-ins worked in both runs, and the readiness check never failed after the fix.
- **What it means:** 1,000 people pressing *Sign in* in the same second is far beyond normal use. The app signs in rarely, and it renews its 15-minute token without checking the password again. On a server, more backend copies or more worker threads (`UV_THREADPOOL_SIZE`) raise the limit.

The test sends the whole crowd at once and follows the analyses while it is running:

![login-burst.perf-spec.ts](report/img/code-perf-rush.png)

### 12.4 Attack tests

61 attacks against a second copy of the backend found one fault (a 500 for very deeply nested JSON), which was fixed; afterwards all 61 were refused or harmless. Section 5.5 lists them, and the security folder of the API collection (section 5.10) repeats the most important ones in every run.

## 13. Git and GitHub

- The code is in a **private** GitHub repository, `deedeestephen/final-year-project`, branch `main`.
- The history is one commit per finished piece of work, with a message that says what and why.

```powershell
git status                       # what changed
git diff                         # the changes, line by line
git add -A                       # stage everything
git commit -m "What changed and why"
git push origin main             # send to GitHub
git log --oneline -10            # the last ten commits
git pull origin main             # get changes from GitHub
```

**Never commit** `.env`, passwords, keys or real patient data. Before committing, run `powershell -ExecutionPolicy Bypass -File 6-infrastructure\scripts\quality-gate.ps1 secrets`.

## 14. When something goes wrong

| What you see | Likely cause | What to do |
|---|---|---|
| `dev-up.ps1`: *The .env file is missing* | new folder or new PC | `node 6-infrastructure\scripts\gen-keys.mjs --init-env`, then set the database passwords |
| `dev-up.ps1`: *Database migration failed* | PostgreSQL is stopped, or `DATABASE_URL` is wrong | `Get-Service postgresql-x64-18`; check the port (5432) and password in `.env` |
| `dev-up.ps1`: *docker compose failed* | Docker Desktop is not running | open Docker Desktop, wait for "Engine running", run again |
| Backend window: `EADDRINUSE :::3000` | an old backend still runs | run `dev-down.ps1`, then `dev-up.ps1` |
| Backend window: MongoDB `Authentication failed` | `MONGO_URL` and the `pca` password differ | see the troubleshooting table in [local-databases.md](local-databases.md) |
| Admin website: *Email or password is incorrect* | wrong password, or it was changed | use `SEED_DEMO_PASSWORD` from `.env` (not `.env.example`), or `dev-up.ps1 -ResetDemoPasswords` |
| *This account is temporarily locked* | 5 wrong tries | wait 15 minutes, or `dev-up.ps1 -ResetDemoPasswords` |
| Admin website: *Cannot reach the server* | the backend is not running | check http://localhost:3000/api/v1/health |
| App: *Cannot reach the server* on the emulator | the backend is not running, or the wrong address | the address must be `http://10.0.2.2:3000` on the emulator |
| App shows a white screen after the PC restarted | a debug build needs `flutter run` | run `flutter run` again (section 10.2) |
| Backend window: *FCM_SERVICE_ACCOUNT_FILE: …* and it stops | the push key file's path is wrong, or it is not the service-account key | fix the path in `.env`, or empty it to switch push off (section 18) |
| No push arrives on the phone | push is off on the server, the app was built without `firebase-app.json`, or notifications are not allowed | check `"push":"on"` at http://localhost:3000/api/v1/health/ready, run the app as in section 18, allow notifications in the phone's settings |
| Chat: *The assistant is not available right now* | the AI service is not running | start it (section 3.4) and check http://127.0.0.1:8000/v1/health |
| Chat always answers *No reviewed information* | the question is outside the knowledge base | expected; add content (section 9.4) |
| Voice: *I did not hear anything* on the emulator | the emulator's microphone is off | emulator › ⋮ › Microphone › *Virtual microphone uses host audio input*, or use a real phone |
| A test run ends at once with exit code 127 and no output | the PC ran out of memory | close Android Studio or the emulator, run `cd android; .\gradlew --stop`, try again |
| Docker prints *The "…" variable is not set* | a `.env` value contains `$` without quotes | put the value in single quotes |
| pgAdmin does not open | it must be started from the Start menu | Start › PostgreSQL 18 › pgAdmin 4 |

**Where the messages are**
- Backend: its PowerShell window.
- AI service: its PowerShell window.
- Admin website: the browser's console (press F12).
- App: the `flutter run` window.
- Docker: `docker compose … logs <service>`.
- What happened in the system: the **Audit log** page on the admin website.

## 15. Before real patients

The prototype runs on synthetic data. These are still needed before any real use, and none of them is a programming task alone:

- **The AI models tested on Zambian patients and scanners.** The five trained models were evaluated only on public Dutch data (PI-CAI, PANDA; section 8.2). Model 5 also needs to be re-saved with the owner's version 2 notebook, so that its score is a calibrated percentage again.
- **A clinician's sign-off** of the knowledge base, and **human-verified Bemba and Nyanja** translations.
- **A data-protection review** under Zambia's Data Protection Act (2021) and ethics approval, covering the speech service and, if used, Claude and Firebase push.
- **MongoDB access control switched on**, and a proper server with HTTPS, backups and monitoring. The list is in [security-review.md](security-review.md), items R-1 to R-8.

## 16. Where to read more

| Question | Read |
|---|---|
| How do I test every feature by hand? | [how-to-test.md](how-to-test.md) |
| How do I run the user acceptance test with real users? | [uat/README.md](uat/README.md) (only after ethics approval) |
| Why was it built this way? | [architecture.md](architecture.md) and [decisions/](decisions/) |
| What was done, when, and what was found? | [development-log.md](development-log.md) |
| Which requirement is met by what, and how is it tested? | [requirements-traceability.md](requirements-traceability.md) |
| The databases on this PC | [local-databases.md](local-databases.md) and [database.md](database.md) |
| The phone app in depth | [mobile.md](mobile.md) |
| Security | [security.md](security.md), [security-review.md](security-review.md), [access-matrix.md](access-matrix.md) |
| The chatbot's design | [chatbot-plan.md](chatbot-plan.md), [ADR-009](decisions/ADR-009-offline-extractive-chatbot.md), [ADR-010](decisions/ADR-010-claude-for-chat-answers.md), [ADR-013](decisions/ADR-013-hybrid-retrieval-medcpt.md) |
| Push notifications | [ADR-014](decisions/ADR-014-push-notifications-fcm.md), and section 18 above |
| How the AI models were plugged in, and how to add another | [ai-model-integration-guide.md](ai-model-integration-guide.md), [ADR-015](decisions/ADR-015-owner-trained-research-models.md) |
| How each trained model was tested | [ai-model-test-report.md](ai-model-test-report.md) |
| Speed and load | [performance.md](performance.md), [scalability.md](scalability.md) |
| Testing the API in Postman or Insomnia | [2-api-gateway/collections/README.md](../2-api-gateway/collections/README.md), and every request with an example in [api-endpoints.txt](../2-api-gateway/api-endpoints.txt) |
| The user survey | [survey/README.md](survey/README.md) |

## 17. Updating this manual

This text is `docs/operations-manual.md`: change it in any editor. Its pictures, its PDF and its web page are made by a tool in `docs/report/tools`, from this text and from the code, so they can be made again whenever either changes:

```powershell
$report = "docs\report\tools\report.ps1"
# What is out of date:
powershell -ExecutionPolicy Bypass -File $report check
# After changing only the text:
powershell -ExecutionPolicy Bypass -File $report pdf html
# After changing code that a picture shows:
powershell -ExecutionPolicy Bypass -File $report code images pdf html
# Everything (start dev-up.ps1 first):
powershell -ExecutionPolicy Bypass -File $report all
```

- It needs Python, Node and Chrome (or Edge). The first run installs three small Python packages.
- `docs/report/tools/contents.py` lists what each picture shows: which file and lines, which command, which phone screen.
- The quality gate's `docs` target runs `check`. It warns when a code picture shows code that has changed since the picture was taken.
- Every step, what it needs, and what to do when one stops: [report/tools/README.md](report/tools/README.md).
- The same tool draws the **diagrams for the final-year report** (use cases, data flow, activity, sequence, state, class, database, API, architecture, timelines) from text files in `docs/report/diagrams`: `report.ps1 diagrams figures`. They are listed, with captions, in [report-figures.md](report-figures.md).
- `report.ps1 charts` draws the **charts** from the stored results: the load tests (`var/perf`, summarised in `docs/report/data/measurements.json`), the models' evaluations, the API run and the test counts in `contents.py`. Each chart is also saved as an SVG in `docs/report/charts`, for Word or Figma.
- `report.ps1 api` runs the **Postman collection** with Newman against the running system and photographs the result (section 5.10). The `terminals` step also photographs the **databases** and the **pipeline** run (sections 5.9 and 6.7). Both make throwaway synthetic accounts and a synthetic patient in the development database each time they run.
- The **phone screenshots** of the clinician's work and the AI report (section 10.5) were taken on the emulator with `report.ps1 phone NAME`, one screen at a time, after the synthetic patient was set up through the API.

A PDF of this manual is in [report/PCa-mHealth-operations-manual.pdf](report/PCa-mHealth-operations-manual.pdf), and a web page (open it in a browser) in [report/operations-manual.html](report/operations-manual.html).

## 18. Push notifications (switching them on)

Patients can get a notification on their phone when a screening record is added, a consent is given or withdrawn, or their account is linked to their clinic record ([ADR-014](decisions/ADR-014-push-notifications-fcm.md)).
- The same messages are always in the app's **Messages** tab; a push only tells the person sooner.
- A push carries only the message's title and text, which never contain results, names or numbers. A locked phone hides even those.
- **Push is off on this PC.** It needs a Firebase project, which belongs to your Google account. Firebase Cloud Messaging is free.

**Once, in the Firebase console** (console.firebase.google.com, signed in with your Google account):

1. **Create a project,** for example *pca-mhealth*. Google Analytics is not needed.
2. **Add an Android app** with the package name `zm.ac.zcas.pca_mhealth`.
3. **Download `google-services.json`** when the console offers it. The app does not use the file, and the Gradle steps can be skipped; you only copy four values from it (step 7).
4. **Project settings › Cloud Messaging:** check that *Firebase Cloud Messaging API (V1)* is **Enabled**.
5. **Project settings › Service accounts › Generate new private key.** A JSON file downloads.
   - It is a **secret**, like a password: anyone with it can send pushes as your project.
   - Save it **outside the project folder**, for example `D:\Final Year Project\secrets\pca-mhealth-firebase.json`.
   - Never e-mail it or put it in Git.

**On this PC:**

6. Open `.env` and set the full path of that file: `FCM_SERVICE_ACCOUNT_FILE=D:\Final Year Project\secrets\pca-mhealth-firebase.json`.
7. In `1-presentation-layer\mobile-app`, copy `firebase-app.example.json` to `firebase-app.json` (Git ignores it) and fill in the four values from `google-services.json`:

   | In `firebase-app.json` | From `google-services.json` |
   |---|---|
   | `FIREBASE_API_KEY` | `client` › `api_key` › `current_key` |
   | `FIREBASE_APP_ID` | `client` › `client_info` › `mobilesdk_app_id` |
   | `FIREBASE_SENDER_ID` | `project_info` › `project_number` |
   | `FIREBASE_PROJECT_ID` | `project_info` › `project_id` |

   These four identify the app to Firebase and are not secrets. `google-services.json` can then be deleted.
8. Restart the backend (`dev-down.ps1`, then `dev-up.ps1`).
   - Its window says *Push notifications are on (Firebase project …)*.
   - http://localhost:3000/api/v1/health/ready shows `"push":"on"`.
9. Run the app with the Firebase settings:

   ```powershell
   cd 1-presentation-layer\mobile-app
   flutter run --dart-define=API_BASE_URL=http://10.0.2.2:3000 --dart-define-from-file=firebase-app.json
   ```

   Pushes need Google Play services on the phone. The Galaxy S9+ emulator has them (a *Google APIs* image), and so does every phone with the Play Store.

**To check it,** follow *Push notifications* in [how-to-test.md](how-to-test.md). In short: sign in on the phone as a patient whose account is linked, leave the app, then add a screening record for that patient as a clinician. *New screening record* appears on the phone within a few seconds.

**To switch it off,** empty `FCM_SERVICE_ACCOUNT_FILE` and restart the backend.

**If the backend stops at start-up** with a message that begins *FCM_SERVICE_ACCOUNT_FILE*, the path is wrong or the file is not the service-account key from step 5. The message says which; it never shows the key.

## 19. Demo data and the survey

### 19.1 Demo data

`D:\Final Year Project\demo-data` holds synthetic files to try every part of the system. It is outside the repository on purpose, so that no medical-looking file is ever committed.

| Folder or file | What it is | Use it for |
|---|---|---|
| `mri-exam\t2w.mha`, `adc.mha`, `hbv.mha` | a synthetic MRI exam (a computer-made "phantom", not a person) | *Images and slides › Add a file*, type MRI, each with its sequence; then an analysis runs the U-Net and the ResNet-50 |
| `slides\synthetic-he-slide-1.tiff`, `-2.tiff` | synthetic H&E slides | upload as a pathologist; the analysis then runs the slide model |
| `small-test-files\` | tiny DICOM and TIFF files, and a file that only pretends to be DICOM | upload checks (the fake one is refused) |
| `synthetic-patients.csv` | 8 made-up patients with their screening values, and what each should show | entering patients by hand in the app |
| `tools\make_phantom.py`, `make_he_slide.py` | the scripts that made the files | making more |
| `README.md` | the demo accounts, and links to the public datasets | |

The AI results from these files have no medical meaning: they only show that the pieces work together. For checks on real (public, anonymised) data, the README links to the PI-CAI MRI exams and labels, the PANDA biopsy slides and the Medical Segmentation Decathlon. Keep such data outside the repository too.

### 19.2 The user survey

[docs/survey](survey/README.md) has a Google Form survey that asks health workers and community members whether the app would be useful, as evidence of user research for the report.

- `create-survey-form.gs` is a Google Apps Script. Pasted into a new script at script.google.com and run as `createSurvey`, it builds the form in your own Google account: 6 pages and 32 questions (19 agreement statements on a 5-point scale), consent first, with separate pages for health workers and community members. The statements follow the Technology Acceptance Model (usefulness, ease of use, intention to use) and the Health Belief Model.
- After the answers are in, `summariseResponses` adds a *Summary* sheet: averages, percentages, health workers against community members, and Cronbach's alpha for each scale.
- [questionnaire.md](survey/questionnaire.md) is the same questions on paper, made from the script.
- **Before sending it:** ask your supervisor which ethics approval the survey needs, then fill in your name, your supervisor, your contact and the ethics reference at the top of the script. Collect no answers before the approval. For interviews, read each question aloud and enter the answers in the form yourself, choosing the interview option, so every interview is saved and dated. The full steps are in the [README](survey/README.md).
