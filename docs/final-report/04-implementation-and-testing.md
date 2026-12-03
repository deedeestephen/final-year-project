# Chapter 4: System implementation and testing

## 4.1 Introduction and technology stack (as built)

This chapter describes the system as it was built and how it was tested. Chapter 3 gave the design. Here the focus is on what runs, how to install it, what the tests show, and the main pieces of code that meet the objectives of the proposal.

Three limits apply to everything in this chapter. First, all data in the system is synthetic. No real patient took part and no real patient record was used. Secondly, the platform is a research prototype. It is not a medical device and it must not be used for care. Thirdly, the results of the tests describe a development laptop and synthetic inputs, not a hospital in Zambia.

The platform has six parts. Table 4.1 lists them with the technology that was used. The same table appears in the operations manual (section 1), which is the full technical record of the build.

Table 4.1: The parts of the system and the technology used

| Part | Technology | Role |
|---|---|---|
| Phone app | Flutter 3.35 (Dart 3.9), Drift with SQLCipher | Screens for patients, clinicians and pathologists; works offline |
| Admin website | React 19, Vite 8, TypeScript | Accounts, roles, patient links, audit log, dashboard |
| Backend (API) | NestJS 11 on Node.js 24 | Every rule of the system: sign-in, permissions, consent, uploads, sync, chat, audit |
| AI service | FastAPI on Python 3.14 | The AI models and the search used by the chatbot |
| PostgreSQL 18 | 21 tables | Accounts, patients, screenings, consents, AI jobs, audit log |
| MongoDB 8.3 | Four collections | AI reports, chats, scan details |
| Redis, MinIO, Qdrant | Docker containers | Shared rate limits, S3 file storage, vector search (kept for later use) |

The phone app never talks to a database or to the AI service. Every request goes through the backend. Four guards run on every route, so each rule is enforced in one place. Figure 3.22 in Chapter 3 shows where each part runs.

The choices follow the decision records in `docs/decisions`. Flutter gives one code base for Android and iPhone and good support for offline work (ADR-001). NestJS with two databases and a separate Python service keeps the AI libraries in Python and the rest in typed TypeScript (ADR-003). Administration is desk work, so it has a website and not phone screens (ADR-005).

Some features differ from the proposal, and the report should say so plainly. Only the Android app was built and run on an emulator. An iOS build was not possible, because it needs a Mac. Bemba and Nyanja are shown as unavailable, because no human-verified content exists. Push notifications are built and tested with stand-ins for Google and Firebase. They are switched on only when the owner supplies a Firebase project (ADR-014). The chatbot's knowledge base is marked as a draft until a clinician signs it off.

## 4.2 System guide and installation

The operations manual (`docs/operations-manual.md`) is the system guide and the installation manual. This section summarises it. It does not repeat it. A second document, `docs/how-to-test.md`, walks through every feature by hand.

The system was built and run on one Windows laptop. Table 4.2 gives the main tools, as checked on 30 September 2026.

Table 4.2: Tools installed on the development laptop

| Tool | Version |
|---|---|
| Node.js and npm | 24.15.0 and 11.12.1 |
| Python | 3.14.5 |
| Flutter and Dart | 3.35.2 and 3.9 |
| PostgreSQL | 18.6 |
| MongoDB | 8.3.2 |
| Docker Desktop | 29.8.0 |
| Android emulator | Galaxy S9+, Android 10 (API 29) |

To set up a new machine, the manual (section 3.5) gives six steps. Install the tools. Clone the repository. Create the settings file with fresh random secrets, using `gen-keys.mjs`. Create the database login and the database. Install the AI service. Then run the start script.

One command starts the system: `dev-up.ps1`. It checks the settings file and the two database services. It starts Docker, Redis, MinIO and Qdrant. It applies the database migrations and adds the synthetic demo data. Then it builds and starts the backend, the admin website and the AI service, each in its own window. Section 3.2 of the manual lists four addresses that confirm the system is up: the backend health check, the AI service health check, the admin sign-in page and the API explorer.

The manual also explains the settings file, each part of the system, backups, the phone app (section 10), the admin website (section 11), what to do when something fails (section 14) and the steps to switch on push notifications (section 18). Section 15 lists what is still needed before real patients could use the system: validated AI models, a clinician's sign-off of the knowledge base, a data-protection review under Zambia's Data Protection Act (2021), ethics approval, and a proper server with HTTPS, backups and monitoring.

## 4.3 Testing plan and test output

### 4.3.1 The testing plan and the quality gate

Testing ran in every phase and was not left to the end. The proposal sets a coverage target of at least 80 per cent (NFR-07) and regression testing in continuous integration. The testing strategy (`docs/testing-strategy.md`) lists the tools for each part. The backend uses Jest and Supertest. The AI service uses pytest. The phone app uses `flutter test` and an on-device integration test. The admin website uses Vitest.

One rule governed the work: no commit unless the quality gate for the changed part passes. The gate is one script, `quality-gate.ps1`, which runs the real script `quality-gate.sh`. Figure 4.1 shows its steps. For each part it checks formatting, lint and types. It then runs the tests with at least 80 per cent coverage, builds the part, and audits the packages for known problems. The gate also runs the end-to-end workflows, a link check of the documents, a secret scan of the full Git history, the HL7 FHIR validator on a sample export, and a TLS 1.3 check of the reverse proxy. GitHub Actions runs the same script on every push.

![Figure 4.1: Quality gate](../report/figures/activity-quality-gate.png)

Figure 4.2 shows the real output of the backend gate. The counts for every part are in section 12 of the operations manual.

![Figure 4.2: Backend gate output](../report/img/term-gate.png)

### 4.3.2 Unit, database and end-to-end tests

The test categories are fixed in the testing strategy. For the API they cover valid and invalid input, missing sign-in (401), forbidden access (403), malformed JSON, oversize payloads and rate limits (429). For security they cover tampered, expired and `alg:none` tokens, refresh-token reuse, privilege escalation, injection strings, path traversal in file names, mismatched file types and brute force. For offline sync they cover offline creation, retry with backoff, duplicate submission, version conflicts, partial batches and an app killed in the middle of a sync. For chatbot safety they use a red-team set, a retrieval quality set and integration tests.

The database tests use a new database for each run. `npm run test:db` creates a database named for the run, applies the migrations, and drops only that database at the end. It never resets the development database.

Two end-to-end levels run the real system. The server workflows start the built backend in production mode, the Python AI service with mock models, and a stand-in for SmartCare Pro over HTTPS. They run six main workflows with their failure paths: sign-up and linking, offline sync with conflicts, imaging with consent and AI, slide review, consent withdrawal, and the SmartCare export with the audit chain. The last test stops the stack and searches the backend and AI logs for every password, token, name, national registration card (NRC) number, phone number and note used in the run. The log review found none. The phone workflows run on the emulator against the live backend. They cover a clinician registering a patient and a record, a patient reading a result and withdrawing consent, an administrator, and a pathologist uploading and reviewing a slide.

Table 4.3 gives the test counts at the latest checks recorded in the development log. The counts from the review of 2 to 3 October 2026 are shown beside them, because the work on the trained models added tests after that review.

Table 4.3: Test counts at the review of 2 to 3 October 2026 and at the latest recorded checks

| Part | 2 to 3 October 2026 | Latest recorded check (December 2026) |
|---|---|---|
| Backend unit tests | 329 | 356 |
| Backend end-to-end tests | 20 | 21 |
| Backend full database run (Docker running) | 588 tests in 46 suites | 611 tests |
| AI service | 97 passed, 1 skipped (it would call the real Claude), coverage 98% | 147 passed, 1 skipped, coverage 91.6% |
| Phone app | 290 (line coverage 91.1%) | 310 (coverage 91.7%) |
| Admin website | 82 | 82 (no later count is recorded) |

The review of 2 October 2026 also found problems that the earlier tests had missed (`docs/reviews/review-2026-10-02.md`). On a clean clone the Prisma client was not generated, so type checking and tests failed. That was fixed with a `postinstall` step. Text files were checked out with Windows line endings, which failed the format check. That was fixed with a `.gitattributes` rule. Five wrong passwords ended the owner's open sessions, so anyone who knew an email address could sign a clinician out again and again. A lockout now stops only new sign-ins. A malformed refresh cookie caused a server error, and now gets a 401 answer. The review also found that two ways of linking a patient to an app account had different safeguards (M-2). That was fixed so that an account links only to the record with the same NRC, a record already linked to another account is never taken over, and the patient is notified.

A second lesson came from the chatbot. On 2 October 2026 the end-to-end workflow gate failed. The question "What does PI-RADS 4 mean?" returned the wrong section. The unit tests had not caught it, because the evaluation sets checked only the article and not the section. The workflow gate had not been run after the meaning search was added. The cause and the fix are in section 4.4.

### 4.3.3 Performance tests

The proposal sets research targets for speed and load. Phase 17 measured them with `npm run perf`. The test starts the built backend in production mode and the AI service with mock models. It uses 10 facilities, 500 clinician accounts and 300 synthetic patients. Each virtual user waits a random 2 to 8 seconds, sends one request and reads the whole answer. All numbers come from one run on the development laptop (an 11th Generation Intel Core i5, 4 cores and 8 threads, 32 GB of memory). The load generator, both databases, the emulator and the servers shared that one machine. The numbers are therefore a floor and not a ceiling.

Table 4.4 compares the results with the targets.

Table 4.4: Performance results against the research targets

| Target | Measured (28 to 29 September 2026 unless stated) | Result |
|---|---|---|
| NFR-02: AI result within 3 s at the 95th percentile | 545 ms P95 end to end with 500 users active and one analysis a second; 1,027 ms P95 for 20 analyses at the same moment | Met for the pipeline, with mock models only |
| NFR-05: at least 500 concurrent users | 500 users, about 98 requests a second: 0 errors, P95 156 ms, P99 269 ms (25 users: P95 41 ms) | Met in practice |
| NFR-08: offline changes never lost or saved twice | 100 phones with 20 changes each at once: all 2,000 saved, 0 errors; all 2,000 recognised as already saved when sent again | Met |
| FR-07: chatbot answer within 2 s | 100 clinicians, about 18 questions a second: 0 errors, P50 260 ms, P95 514 ms with the meaning search (1 October 2026). Keywords only: P50 25 ms, P95 43 ms | Met |

Four points qualify these figures. First, the AI times cover the whole pipeline, including the consent check, the de-identified inputs, the queue and the stored report. The inference itself was a mock and took almost no time, so the 545 ms figure says nothing about the speed of the trained models.

Secondly, the meaning search first failed the target. The first version ran one question at a time on all processor threads. Each question costs about 2 billion multiplications in the 12-layer encoder, so questions queued and P95 reached 8,440 ms. The fix ran six questions side by side, one thread each. A question that waits more than 500 ms for a free slot is answered with keywords only. As shipped, no question needed that fallback at the test load. With one slot only, 287 of 540 questions (53 per cent) used it, and P95 was still 676 ms.

Thirdly, a stress stage with 500 users acting about once a second reached about 133 requests a second, and P95 rose to 5,146 ms. One laptop instance saturates near that rate. The proposal sets no target for this stage, and it is reported for honesty.

Fourthly, bulk sync is slow because of the audit chain. In the sync stress, 79 per cent of the busy database samples waited for the chain lock (764 of 968). Moving the audit write to the end of the transaction made each phone 15 to 22 per cent faster. The capacity is about 160 to 180 audited changes a second. A clinic day is far below that. The performance report records chain batching as future work.

The load test was repeated on 2 December 2026 on the same laptop, with the databases now installed on the machine instead of in Docker. All 8 stages passed with 0 errors in about 22,000 requests. For the main run (500 users, about 99 requests a second), P95 fell from 156 ms to 27 ms and P99 from 269 ms to 38 ms. The stress stage reached 256 requests a second (P95 1,962 ms). Bulk sync took 4.8 s per phone instead of 18.3 s, and the pipeline with mock models had a P95 of 173 ms. Two stages were slower: the chatbot P95 was 1,109 ms, with 10 per cent of questions answered by keywords while the meaning search was busy, and 500 sign-ins had a P95 of 3,113 ms (Argon2id is slow on purpose). The laptop was also running the trained models and the emulator. The table above keeps the September figures; `docs/performance.md` holds both sets.

A last test on 2 December 2026 sent 1,000 sign-ins in the same instant while the AI service ran two analyses with the trained models. All 1,000 signed in. The first run showed that Argon2 password checks, token signing and checking, and DNS lookups share Node's four-thread pool, which serves jobs in the order they arrive. The 1,000 password checks therefore held up every later request: the first request after sign-in had a P95 of 3.3 s and one readiness check failed. A small gate (`ConcurrencyGate`) now lets Argon2 use at most three of the four threads. After the fix the first request after sign-in took 14 ms at the median and 23 ms at P95, the readiness check had no failure, and half of the people were signed in after 68 s instead of 110 s. All 1,000 took 137 s instead of 113 s, because Argon2 has one thread fewer. This burst is far beyond normal use, because the app renews the 15-minute access token with a refresh token and not with a password. The AI results in this test came from synthetic pictures and are not meaningful (`docs/performance.md`).

Start-up took 3.8 s for the backend and 1.4 s for the AI service. The phone app cold start was 1.7 s at the median on the emulator.

The trained models were timed separately on 30 November 2026. Loading the 11 networks takes 22.5 s once. One MRI exam then takes about 41 s. Model 4 grades a slide in about 43 s. Analyses run in the background and `AI_TIMEOUT_MS` is 300,000 ms. These times were not tested against the 3 s target, because an analysis is queued and nobody waits on a screen. A reader should not treat the 3 s result as met for real models.

### 4.3.4 Security tests and review

Phase 15 reviewed security (`docs/security-review.md`). It is an internal review by the development team, not an independent penetration test. Automated checks were added where a rule could be checked every time. The access matrix, generated from the code, had 66 routes and no rule breaks at the time of the review. The TLS check showed that the real nginx template accepts TLS 1.3 only and refuses 1.2 and 1.1. The secret scan with gitleaks over the full history gave four findings, all reviewed as false positives. The package audits (`npm audit`, `pip-audit` and an OSV check of the Dart packages) found no known vulnerability after the fixes. A tamper test changed an audit entry inside a rolled-back transaction, and the chain check caught it.

The review fixed seven findings. The most serious (F-1, high) was that files sent to the AI were the original uploads, and DICOM headers can carry names, identifiers and birth dates. Now only a de-identified copy is sent. Administrators could be given clinical powers by role editing (F-2), and could add a clinical role to their own account (F-3). Both were blocked. The remaining findings concerned the secret scan, the audit log page, the TLS test and a pip version.

On 2 December 2026 the team also ran 61 attack probes against a second local instance of the backend with normal limits (`docs/security.md`). They covered SQL injection in sign-in, searches, identifiers, paging and the sync cursor; stored SQL text; MongoDB operators; mass assignment; forged and tampered tokens; wrong roles; oversize, malformed and deeply nested bodies; an `.exe` file named `.dcm`; 400 requests at once from one account; and 15 password guesses. At first, 58 passed. One expectation was wrong, and one probe found a real fault: a body nested tens of thousands of levels deep gave a 500 error, because it overflowed the stack of the validation pipe. The server kept serving, but a refusal is correct. The backend now refuses JSON nested more than 32 levels with `400 JSON_TOO_DEEP` before parsing it. After the fix, 61 of 61 probes passed, and the server, tables and audit chain were intact. This was a manual probe run, not an independent penetration test.

Eight residual risks (R-1 to R-8) remain, and each needs action before real patients. Table 4.5 lists them.

Table 4.5: Residual security risks, R-1 to R-8

| ID | Risk | Status or recommendation |
|---|---|---|
| R-1 | Slide images can contain a photo of the label | Mostly fixed on 1 December 2026: label and macro pictures are blanked in the AI copy. A label photographed inside the scan area stays. Check one slide from each scanner |
| R-2 | Password-reset links are written to a local outbox; no SMS or e-mail | Choose a provider |
| R-3 | No second factor for administrators | Add TOTP before production |
| R-4 | Deployment hardening is documented, not provisioned | Key management, storage encryption, database TLS and encrypted backups in the deployment |
| R-5 | DICOM burned-in text is detected only from the scanner's flag | Pixel OCR or a de-identification gateway |
| R-6 | De-identified is not anonymous | Share exports only under a data-sharing agreement and ethics approval |
| R-7 | The review is internal | Independent penetration test (OWASP ASVS level 2) |
| R-8 | Demo accounts and synthetic data exist in development | Never run the seed against production |

The code review of 2 October 2026 found no high or critical issue. Two low findings are left open for the owner. The lockout answers 423, which shows that an account exists (L-2). The dashboard lists patient e-mail addresses under a subtitle that promises counts only (L-5).

### 4.3.5 AI model testing

The owner trained the AI models in Kaggle notebooks on public data (ADR-015). Models 1, 2, 3 and 5 learned from the PI-CAI data: 1,500 prostate MRI exams from three Dutch hospitals. Model 4 learned from the PANDA slides: 10,614 biopsies from Radboud in the Netherlands and Karolinska in Sweden. The figures below come from internal five-fold cross-validation, in which each exam is scored by a model that never saw it. The settings were also chosen on these data, so the figures may be slightly optimistic. The models are not validated for Zambian patients, scanners or laboratories. The AI results are decision support only and are labelled as research.

The AI model test report (`docs/ai-model-test-report.md`) records a test on 1 December 2026. A separate AI service in research mode was sent the backend's own requests: clinical values, a synthetic MRI exam and two synthetic slides that the backend had de-identified. Table 4.6 summarises the result.

Table 4.6: Result of testing the five trained models on 1 December 2026

| Model | Cross-validation figure (owner's results) | Test result |
|---|---|---|
| 1. U-Net (prostate and lesion outlines) | Lesion detection AUC 0.688; prostate Dice 0.884 | Runs on a synthetic exam; not checked on real exams |
| 2. ResNet-50 (MRI slices) | AUC 0.793 | Runs on a synthetic exam, with a Grad-CAM heatmap; not checked on real exams |
| 3. Clinical ANN | AUC 0.870 with PI-RADS; 0.714 without | Reproduces the notebook on the 1,500 exams (final models: 0.891 and 0.762) |
| 4. MIL on biopsy slides | AUC 0.903 for ISUP 2 or higher; kappa 0.802 | Runs on two synthetic slides; not checked on real slides |
| 5. XGBoost fusion | AUC 0.866 with MRI; 0.738 without | Reproduces XGBoost's own output exactly, but its scores are squeezed |

The synthetic inputs show that the models load, run and pass their outputs on. They say nothing about accuracy. The report states that Models 1, 2 and 4 have not yet been checked on real images. Checking them needs public PI-CAI and PANDA samples. Five models ran together in 137.7 s for the first request, which includes loading the networks. A request with clinical values only answered in under 0.1 s.

The test found one real problem in Model 5. The saved final model stopped training after 18 trees, because early stopping used a 15 per cent hold-out. The cross-validation folds used about 183 trees. At a learning rate of 0.03, 18 trees can hardly move a score away from the middle. The model still ranks patients well (AUC 0.885 with MRI), but every score lies in a narrow band: 0.318 to 0.626 with MRI and 0.442 to 0.570 without. The 92 per cent sensitivity cut-offs (0.292 and 0.330) were measured on cross-validation models whose scores spread from 0.004 to 0.962. They fall below every score of the installed file, so all 1,500 patients would have been called "above" the cut-off.

The system now handles this honestly. Model 5's score is not shown as a probability. The headline says that the probability was not produced, and the FHIR export leaves it out. The score appears in the note with its band, and the note says to compare patients by score. No cut-off is applied. A flag in the code (`FUSION_CUTOFFS_FIT`) controls this, and a test recomputes the bands and the flag from the owner's table so that the flag cannot go stale. The fix is to re-save the model with 183 trees and no early stopping. The report tested it on the owner's table. Cross-validation AUC was 0.870 with MRI and 0.737 without, and the scores spread from 0.016 to 0.927. This new version of the notebook still has to be run on Kaggle by the owner, and the new file installed.

### 4.3.6 User acceptance test and System Usability Scale

The proposal (section 3.8.2) plans a user acceptance test (UAT) with at least five users in each group, drawn from the Cancer Diseases Hospital, the University Teaching Hospital and one rural or peri-urban facility. It sets a System Usability Scale (SUS; Brooke, 1996) target of at least 75. The test and the SUS were not carried out. They need written approval from the ZCAS University Ethics Review Board and, for health-facility staff and patients, from the National Health Research Authority. That approval was not in place at the time of writing.

The kit for the test is ready (`docs/uat`). It holds the plan, an information sheet and consent form, task sheets for patients, clinicians, pathologists and administrators, the SUS questionnaire and a results template. Participants would use only test accounts and made-up patients. Five users per group find most usability problems of a kind (Nielsen and Landauer, 1993).

[PLACEHOLDER: UAT results. Insert the task success table, the time and error counts, the SUS score for each group and the ranked list of problems, taken from `docs/uat/results-template.md`, once ethics approval has been given and the sessions have been run.]

Until then, the usability evidence is indirect. The app's tests check tap targets, labels, text contrast and layout at 200 per cent text size. Text colours reach at least 5:1 in both themes. The review found that the outlines of text fields failed WCAG 2.1 criterion 1.4.11, at 1.73:1 in the light theme. They were corrected to at least 3:1, and tests now check this. No person has yet used the app with a screen reader. These checks are not a replacement for the UAT.

## 4.4 Main function codes

This section shows the main pieces of code that meet the objectives of the proposal. Each figure is a picture of the real file with its line numbers.

### Objective 1: a secure, offline-first mobile application

**The encrypted phone database.** The app saves every change on the phone first. The database is SQLCipher, an AES-256 encrypted form of SQLite, opened with Drift. Figure 4.3 shows the opening code. The key is random, 256 bits long, made for each install, and held only in the Android Keystore. The app refuses to open the database without SQLCipher. If the key is lost, the file is replaced by an empty database. Local data is wiped at sign-out and when another user signs in.

![Figure 4.3](../report/img/code-app-open-database.png)

**The sync engine.** Each change is written to the database and to an outbox with a random idempotency key. Figure 4.4 shows the engine. It sends the outbox in batches of 50, oldest first, and then pulls the server's changes with a cursor. After a failure it waits with exponential backoff, from 2 s doubling up to 15 minutes, with jitter. It also honours the server's `Retry-After` header. Each operation comes back as applied, conflict or rejected. A conflict keeps both versions, and the user chooses. A change that depends on a failed new patient waits and is retried.

![Figure 4.4](../report/img/code-app-sync-engine.png)

**Idempotency on the server.** The server must apply each change once, even if the phone sends it again after a dropped connection. Figure 4.5 shows the code. The idempotency key is unique in the `sync_operations` table and is bound to the user. A repeated key returns the earlier result. The load test sent 2,000 changes twice, and all 2,000 were recognised as already saved.

![Figure 4.5](../report/img/code-backend-sync-apply.png)

**Encryption of identifiers.** Names, phone numbers and NRC numbers are encrypted in the database with AES-256-GCM. Figure 4.6 shows the code. An exact NRC match is still needed to link an account to a record, so the NRC also has a keyed hash (HMAC) that can be looked up without being decrypted. The key comes from the environment. The security review lists key management by a managed service as a deployment task (R-4).

![Figure 4.6](../report/img/code-backend-field-crypto.png)

**Sign-in and lockout.** Passwords are stored as Argon2id hashes (64 MB of memory, 3 passes) and must have at least 12 characters. Figure 4.7 shows the sign-in code. Five wrong passwords lock the account for 15 minutes. The access token lasts 15 minutes and is signed with an Ed25519 key pair. The refresh token lasts 14 days and is replaced at every use. If an old refresh token is used again, the whole session family is ended, which detects theft. After the review, a lockout stops new sign-ins only and does not end open sessions.

![Figure 4.7](../report/img/code-backend-login.png)

**Role-based access control.** Four guards run on every request, and a route is closed unless the code opens it. Figure 4.8 shows the last of them, the permissions guard. The four roles are patient, clinician, pathologist and administrator. Roles hold permissions such as `patient:read` and users hold roles. The guard compares what the route needs with what the user has, and writes an audit entry when it refuses. Services also check facility scope, so a clinician asking for another facility's patient receives a 404 answer. The access matrix, generated from the code, lists every route and fails the gate if it is out of date.

![Figure 4.8](../report/img/code-backend-permissions-guard.png)

**TLS 1.3 at the reverse proxy.** In production, TLS is ended at an nginx reverse proxy. Figure 4.9 shows the configuration. It allows TLS 1.3 only, sets HSTS for one year, and redirects HTTP to HTTPS. The script `tls-check.sh` runs the real template in Docker and checks that 1.2 and 1.1 are refused. This is a template that has been tested. A real server with a certificate was not provisioned (R-4).

![Figure 4.9](../report/img/code-tls-nginx.png)

**De-identification for the FHIR export.** The export produces HL7 FHIR R4 bundles for research and for SmartCare Pro, and only for patients who gave the matching consent. Figure 4.10 shows the Safe Harbor rules for the 18 identifier classes. Only the birth year is kept, ages of 90 and over are grouped, pseudonyms come from a keyed hash, and free text is left out. The sample export passes the HL7 validator with no errors and 55 warnings. As the security review notes (R-6), de-identified data is not the same as anonymous data.

![Figure 4.10](../report/img/code-fhir-safe-harbor.png)

**The push outbox.** Notifications are created inside database transactions, so the server does not send at that point. Figure 4.11 shows the sender. Every 2 seconds it claims the notifications that have not been pushed and are at most 10 minutes old, using `FOR UPDATE SKIP LOCKED`. Two API instances therefore never push the same one, and a rolled-back change is never announced. Each is pushed at most once. A push carries only the generic title and text, and asks Android to hide them on a locked phone. This was tested against stand-ins. It has not been run against a real Firebase project.

![Figure 4.11](../report/img/code-backend-push-outbox.png)

### Objective 2: the multi-modal AI inference engine

The pipeline was first built with labelled mock models. On 30 November 2026 the owner's trained research models replaced the mocks in the AI service (ADR-015). The mocks remain only as a fallback for tests (`AI_MODELS=mock`).

**Requesting an analysis: consent first.** Figure 4.12 shows the request. The backend checks AI consent before anything else, and answers 409 if it is missing. It also checks the record and allows one analysis at a time for each patient. It sends only de-identified copies of scans and slides.

![Figure 4.12](../report/img/code-backend-ai-request.png)

**The model router and fusion.** The router in the AI service runs the research providers when the models are installed. Figure 4.13 shows it. It records why a module was skipped, and never invents an interval for a research result. It returns each module's own result. The fusion model needs the clinical ANN's output. The four MRI inputs are used together or not at all, as in training, and an MRI result without a PI-RADS score is not mixed into the fusion.

![Figure 4.13](../report/img/code-ai-router.png)

**The fairness check.** The proposal asks for monitoring across groups (FR-11). Figure 4.14 shows the check, which compares the AUC of the groups for age, region, stage and equipment. It flags a gap above 0.05. The app shows the flag in the AI report. The fusion model is flagged: its AUC is 0.77 at one hospital (PCNN) and 0.91 at another (ZGT). The groups available are the three Dutch hospitals and age bands, so no result describes Zambian groups.

![Figure 4.14](../report/img/code-backend-fairness.png)

### Objective 3: the patient education chatbot

The chatbot answers only from a reviewed knowledge base. It has 32 passages, in patient articles and clinician reference cards, each marked "Draft for review by a qualified clinician". It does not claim medical authority. A clinician's sign-off is still outstanding.

**Safety rules.** The backend owns safety, and the rules run before any search. Figure 4.15 shows them. They are plain pattern checks, so they behave the same every time and can be tested. Emergency and self-harm wording gets a fixed urgent-care text. Requests for a diagnosis, a medicine dose or the meaning of a patient's own results are politely declined. A red-team test set and integration tests check them. The audit log records that a question was asked, and never its words.

![Figure 4.15](../report/img/code-chat-safety-rules.png)

**The chatbot service.** Figure 4.16 shows the order: the request limit of 30 questions an hour for each account, the safety rules, small talk, the knowledge-base search, the writing of the answer and a final check. An answer without a source is never shown, and no dose may appear in any answer.

![Figure 4.16](../report/img/code-chat-answer-flow.png)

**Hybrid retrieval (ADR-013).** The first step is a BM25 keyword search, shown in Figure 4.17. It finds every passage that scores at least 2.0. If there is none, the answer is "no reviewed information". This gives the system a natural point at which to refuse.

![Figure 4.17](../report/img/code-ai-retrieve.png)

The second step uses MedCPT (Jin et al., 2023). It is a biomedical retrieval model, made from PubMedBERT and trained on question and article pairs from PubMed searches. A general sentence-embedding model was tried first and dropped, because it chose the right article less often than keywords alone. Figure 4.18 shows the ranking. The articles are ordered by their closest passage, and inside an article the passages keep their keyword order. If the closest passage scores below 52.0, the answer is again "no reviewed information". Figure 4.19 shows the MedCPT encoder, a 12-layer network written with numpy.

![Figure 4.18](../report/img/code-ai-rank.png)

![Figure 4.19](../report/img/code-ai-encoder.png)

The ranking has a history that belongs in this chapter. The first version ordered every passage by meaning alone. MedCPT scores the sections of one article within a point or two of each other (71.8, 69.4 and 69.0 for the three PI-RADS sections). Those small differences overrode the keywords, which chose better. The question "What does PI-RADS 4 mean?" returned *PI-RADS in this app* and not *The five categories*. A tie band was tried and dropped, because it lost the question about a hard and irregular gland on rectal examination. The corrected rule is that meaning chooses the article and keywords choose the section. Table 4.7 gives the result on a new set of 10 questions whose right section was checked by reading the passages.

Table 4.7: Right section quoted first, on 10 checked questions

| Method | Right section first (of 10) |
|---|---|
| Keywords only | 8 |
| First version: every passage ordered by meaning | 5 |
| As shipped: meaning chooses the article, keywords the section | 9 |

At article level, the results did not change: 18 of 18 on the quality set, 20 of 24 on everyday words, 11 of 12 off-topic questions refused, 7 of 7 follow-ups and 3 of 4 new topics refused. One question is still wrong: "What else apart from cancer can push the level up?" returns the passage on what a result can and cannot show. The sets are small and were written by the developer, so these figures show the method works on this knowledge base. They are not a general measure of the chatbot.

**Writing the answer.** Figure 4.20 shows the writer. By default the answer quotes the passages word for word, so it cannot invent a fact. The owner approved an optional step in which Claude writes a short answer from the best three passages (ADR-010). It is off unless an API key is set, and it was not used in the tests. Claude never sees emergencies, doses or a patient's own results. A fallback to quoting applies if the call fails. Before real use, questions that go to Claude would leave the country, which needs a data-protection review.

![Figure 4.20](../report/img/code-ai-answer.png)

**The app's chat controller.** Figure 4.21 shows the controller in the app. It keeps the conversation, sends the question and shows the answer with its sources, the review status and a disclaimer. The assistant is not offered to pathologists. Bemba and Nyanja return "not available yet".

![Figure 4.21](../report/img/code-app-chat-controller.png)

**Voice input.** Many older men in Zambia read little English, and typing is slow for many people. Figure 4.22 shows voice input, which uses the phone's own speech-to-text (ADR-012). The microphone permission is requested only at the first tap. The person checks the words and taps send, and the text then follows the same safety rules as typed text. The app never records, stores or sends sound. On most Android phones the speech service is Google's, which may process the voice on its own servers, so the data-protection review must cover this. Only English is offered.

![Figure 4.22](../report/img/code-app-voice.png)

**Read-aloud.** Figure 4.23 shows read-aloud, which uses the phone's own voice. Every Learn article has a Listen button, a player with pause, stop and a slower voice, and every chat answer can be read aloud. Only one thing is read at a time. English voices work offline on most Android phones. Voice and read-aloud have been tested with fakes and on the emulator. They have not been tested with the intended users.

![Figure 4.23](../report/img/code-app-read-aloud.png)

### Objective 5: ethics, privacy and compliance

**The audit hash chain.** Figure 4.24 shows the database trigger. The table accepts only new rows. A `BEFORE INSERT` trigger takes an advisory lock, assigns a sequence number, and sets each row's hash as the SHA-256 of the previous hash and the row's fields. Values that the client supplies are overwritten. The administrator website has a "Check integrity" button that walks the chain. A superuser can still disable triggers, so the control is detection. The production plan is a database role without update and delete rights. The same lock explains the bulk sync limit in section 4.3.3.

![Figure 4.24](../report/img/code-db-audit-chain.png)

Figures 4.6, 4.10 and 4.14 also serve this objective. Objective 4 of the proposal is data collection and model training. The repository holds no training code, only the installer with pinned checksums, the stored evaluations and the figures in the December 2026 evidence below. The models were trained by the owner on public data, outside the repository, and were then installed and tested as described in section 4.3.5.

### Evidence added in December 2026

On 3 December 2026 the owner added pictures of the trained models, the databases, the API and the load tests (`docs/report-figures.md`, section 4.5). They are real output of the system, and the inputs are synthetic.

**The trained models.** Figure 4.25 shows the AUC of each model with its 95 per cent range. The values come from out-of-fold cross-validation on PI-CAI (1,500 MRI exams) and PANDA (10,614 biopsy slides): U-Net 0.69, ResNet-50 0.79, the clinical ANN 0.87 with PI-RADS and 0.71 without, the slide model 0.90, and XGBoost 0.87 with MRI and 0.74 without. Figure 4.26 shows the same models hospital by hospital. The report adds "interpret with care" when the spread is more than 0.05. These are internal figures from Dutch data, with settings chosen on the same data, so they may be slightly optimistic. They say nothing about Zambian patients or scanners.

![Figure 4.25: How accurate the five trained models are (chart)](../report/img/chart-model-auc.png)

![Figure 4.26: The same models, hospital by hospital (chart)](../report/img/chart-model-hospitals.png)

Figure 4.27 shows the fusion step, which gives a combined score and no percentage while the saved model's scores are squeezed. Figure 4.28 shows Model 4 preparing and grading a biopsy slide, and Figure 4.29 shows that slides are de-identified before the AI sees them. Figure 4.30 shows the backend's job runner, which joins the AI service, MongoDB, PostgreSQL and the audit log in one step. Figure 4.31 shows that the report gives the accuracy of the version that ran, with or without MRI. One known fault remains in that line: for the slide model it reads "on 10614 exams", although the model was tested on biopsy slides, and large counts have no thousands separator (`ai_screens.dart`). It was noticed on 3 December 2026 and not fixed.

![Figure 4.27: The fusion step: a combined score, and no percentage while the saved model is squeezed](../report/img/code-ai-fusion-score.png)

![Figure 4.28: Model 4: preparing a biopsy slide and grading it](../report/img/code-ai-slide-grade.png)

![Figure 4.29: Slides are de-identified before the AI sees them](../report/img/code-backend-slide-deidentify.png)

![Figure 4.30: The backend's job runner: AI service, MongoDB, PostgreSQL and the audit log in one step](../report/img/code-backend-ai-run.png)

![Figure 4.31: The report shows the accuracy of the version that ran (with or without MRI)](../report/img/code-backend-accuracy-without-mri.png)

**The backend pipeline and the databases.** Figure 4.32 follows one AI analysis through the backend, step by step. Figures 4.33 to 4.36 show PostgreSQL (the main tables and their row counts, the model registry with the newest analyses, and the audit log's hash chain) and MongoDB (the collections, their validators and the newest AI report).

![Figure 4.32: One AI analysis through the backend, step by step (real run)](../report/img/term-pipeline.png)

![Figure 4.33: PostgreSQL: the main tables and their row counts](../report/img/term-db-counts.png)

![Figure 4.34: PostgreSQL: the AI model registry and the newest analyses](../report/img/term-db-ai.png)

![Figure 4.35: PostgreSQL: the audit log's hash chain, row by row](../report/img/term-db-audit.png)

![Figure 4.36: MongoDB: the collections, their validators and the newest AI report](../report/img/term-db-mongo.png)

**Testing the API.** The Postman collection was run by Newman 6.2.3 against the running system on 3 December 2026, with three throwaway accounts. All 48 requests and 86 checks passed, in 8.0 s. Passwords and tokens were removed from everything saved. Figure 4.37 gives the summary, Figure 4.38 every request with its answer and checks, Figure 4.39 the time of each request, Figure 4.40 the AI result as the API returns it, and Figure 4.41 the collection's security checks (SQL injection, roles and deep JSON). The Insomnia file was checked for script syntax only and was not run. The Postman and Insomnia windows themselves were not captured.

![Figure 4.37: The Postman collection run by Newman: summary](../report/img/api-run-summary.png)

![Figure 4.38: Every request, its answer and its checks](../report/img/api-run-requests.png)

![Figure 4.39: How long each request took (chart)](../report/img/chart-api.png)

![Figure 4.40: The AI result as the API returns it](../report/img/api-ai-result.png)

![Figure 4.41: The collection's security checks (SQL injection, roles, deep JSON)](../report/img/code-api-collection.png)

**Speed, load and attack tests.** Figure 4.42 compares the load test of September and December, and Figure 4.43 the 1,000 sign-ins before and after the fix. Figure 4.44 shows the rush test, Figure 4.45 the fix (password checks may use only 3 of the 4 worker threads), and Figure 4.46 the fix from the attack tests (JSON nested too deeply is refused). Figure 4.47 charts the automated tests in each part. The numbers are those in section 4.3.

![Figure 4.42: The load test, September and December (chart)](../report/img/chart-speed.png)

![Figure 4.43: 1,000 sign-ins at the same moment, before and after the fix (chart)](../report/img/chart-rush.png)

![Figure 4.44: The rush test](../report/img/code-perf-rush.png)

![Figure 4.45: The fix: password checks may use only 3 of the 4 worker threads](../report/img/code-backend-password-gate.png)

![Figure 4.46: The fix from the attack tests: JSON nested too deeply is refused](../report/img/code-backend-deep-json.png)

![Figure 4.47: Automated tests in each part (chart)](../report/img/chart-tests.png)

## 4.5 Chapter summary

The system was built as six parts: a Flutter phone app, a React administration website, a NestJS backend, a Python AI service, and two databases. One script starts it, and the operations manual explains how to install and run it.

The quality gate ran before every commit, and the latest recorded counts were 356 backend unit tests, 21 end-to-end tests, 611 tests in the full database run, 147 passing AI service tests, 310 phone app tests and 82 admin website tests. The performance tests met the targets for load, offline safety and chatbot speed on one laptop. The AI speed target was met only with mock models. The security review closed seven findings and left eight risks, R-1 to R-8, for the time before real patients. The AI model test showed that the five trained models run together, and it found that Model 5's scores are squeezed. The app therefore shows the score with no cut-off.

Several things are not done. The user acceptance test and SUS were not carried out and need ethics approval. The trained models have not been checked on real images, Zambian patients or Zambian scanners. The chatbot's knowledge base awaits a clinician's sign-off. Bemba and Nyanja are unavailable. Push is switched on only with the owner's Firebase project. No iOS build exists. Chapter 5 compares these results with the plan.
