# Chapter 3: System analysis and design

## 3.1 Introduction

This chapter explains what the platform must do and how it was designed. It follows the methodology of the research proposal (Chapter 3) and compares the design with what was built. The platform is a research prototype. It is not a medical device. All data in it is synthetic. No real patient has used it.

The chapter has six parts. Section 3.2 sets out the feasibility study and the requirements. Section 3.3 describes the development method. Section 3.4 models the data and the processes with data flow, use case, activity, sequence and state diagrams. Section 3.5 presents the program, database and interface design. Section 3.6 explains the security and ethical design. Section 3.7 summarises the chapter.

Three points about the AI parts should be clear from the start. The AI models are the owner's own research models. They were trained on public Dutch (PI-CAI) and Swedish and Dutch (PANDA) data, and they are not validated for Zambian patients or scanners (ADR-015; AI model test report). Labelled mock models remain only as a fallback for tests and for a computer without the model files. The chatbot knowledge base is still a draft and awaits sign-off by a clinician.

## 3.2 Feasibility study and requirements

### 3.2.1 Feasibility

Technical feasibility was judged from the proposal's six-layer design. Every layer could be built with open-source tools: Flutter for the phone app, NestJS for the backend, FastAPI for the AI service, and PostgreSQL, MongoDB, Redis and an S3-compatible object store for data. The prototype runs on one laptop and one Android emulator (Figure 3.22 shows this). The riskiest items were the AI models, the offline synchronisation and the de-identification. Each of these was built and tested before the project moved on.

Economic feasibility was kept simple. No paid service is required. The optional Claude answer writer and Firebase push are both switched off until the owner supplies a key. Real use of either needs a data-protection review, because text would leave the system.

Operational feasibility depends on the Zambian setting. Rural facilities have poor connectivity, so the design is offline-first. Users range from pathologists to patients with little digital experience, so the interface uses plain words, large targets and read-aloud.

Legal and ethical feasibility depends on approvals the prototype does not have. Real patient data needs ethics approval, a data-sharing agreement and a local validation of the models. The prototype therefore uses synthetic records only.

### 3.2.2 Actors

Table 3.1: The actors of the platform

| Actor | What they do |
|---|---|
| Patient | Signs up, reads own results and articles, asks the assistant, withdraws consent |
| Clinician | Registers patients, records screenings and consent, uploads scans, requests AI analyses |
| Pathologist | Uploads slides and records the Gleason review |
| Administrator | Manages accounts, roles and patient links; reviews the audit log; exports data |
| SmartCare Pro | The national EHR platform that receives de-identified bundles (a mock endpoint in the prototype) |
| Phone speech services | Turn speech into text and text into speech on the phone |

### 3.2.3 Functional requirements

The twelve functional requirements come from the proposal (Table 2 there). Table 3.2 shows each one with its status in the requirements traceability matrix (`docs/requirements-traceability.md`). "Verified" means that an automated test passes.

Table 3.2: Functional requirements and their status

| ID | Requirement (summary) | Status |
|---|---|---|
| FR-01 | JWT authentication and role-based access for four roles; lockout after five failed sign-ins | Verified |
| FR-02 | Capture and send demographics, PSA, DRE and history, encrypted over TLS 1.3 | Verified |
| FR-03 | Full offline entry, encrypted local cache, conflict-resolving synchronisation | Verified |
| FR-04 | Accept and validate DICOM MRI, TRUS and CT files, archive them, queue them for analysis | Verified |
| FR-05 | PCa probability and Gleason grade group within 3 seconds (P95) | Verified with the research models; the 3 s target holds for the clinical path only, because an MRI exam takes about 41 s on a processor |
| FR-06 | Grad-CAM for CNN outputs, SHAP for ANN outputs | Verified with the trained models |
| FR-07 | Retrieval-grounded chatbot within 2 seconds, in English, Bemba or Nyanja | Verified for English only |
| FR-08 | Render the AI report on the phone | Verified; patient release waits for clinician sign-off |
| FR-09 | De-identified FHIR R4 export for SmartCare Pro | Verified against a mock endpoint |
| FR-10 | Immutable, time-stamped, actor-identified audit log | Verified |
| FR-11 | Disaggregated AI metrics for fairness monitoring | Verified with the owner's stored results; region and stage are not in the PI-CAI data |
| FR-12 | Retraining support, model registry, A/B testing | Partial: registry verified; retraining and A/B testing are future work |

### 3.2.4 Non-functional requirements

Table 3.3 lists the eleven non-functional requirements and how the prototype stands against them.

Table 3.3: Non-functional requirements and their status

| ID | Target | Status |
|---|---|---|
| NFR-01 | AES-256 at rest, TLS 1.3, RBAC at the gateway | Verified for the prototype; key management and storage encryption belong to deployment |
| NFR-02 | AI inference at most 3 s (P95) | Met for the pipeline with mock models (545 ms P95 under load); to be re-measured with the trained models |
| NFR-03 | Uptime of at least 99.5% | Research target; not measurable in a prototype |
| NFR-04 | SUS score of at least 75 | Not carried out; the test kit is ready and needs ethics approval |
| NFR-05 | At least 500 concurrent users | Met in practice: 500 synthetic users, no errors, P95 156 ms (27 ms on 2 December 2026) |
| NFR-06 | HL7 FHIR R4 | Verified: official validator, 0 errors |
| NFR-07 | At least 80% test coverage | Verified: each package has an 80% minimum that fails the quality gate |
| NFR-08 | Complete offline data entry | Verified for patient registration and screening records |
| NFR-09 | 100% explainability coverage | Verified: each module that ran gets an explanation or a stated reason |
| NFR-10 | Safe Harbour de-identification | Verified for the FHIR export, AI requests and file copies |
| NFR-11 | WCAG 2.1 AA | Partial: automated checks pass; no test with screen-reader users |

### 3.2.5 Use cases

The proposal defines twelve use cases. Table 3.4 gives their status. Figure 3.5 draws them with their actors in Section 3.4.

Table 3.4: Use cases UC-01 to UC-12 and their status

| UC | Name | Primary actor | Status |
|---|---|---|---|
| UC-01 | Registration and authentication | Patient, clinician | Verified |
| UC-02 | Offline clinical data capture | Clinician | Verified |
| UC-03 | Imaging upload and validation | Clinician | Verified |
| UC-04 | Histopathology slide submission | Pathologist | Verified for upload, review and sending |
| UC-05 | AI multi-modal analysis | System broker | Verified |
| UC-06 | Diagnostic report delivery | Clinician, patient | Partial: clinicians read reports; patient release waits for trained-model sign-off |
| UC-07 | Chatbot interaction | Patient | Verified for English |
| UC-08 | National EHR export | Administrator | Verified against a mock endpoint |
| UC-09 | Administration and RBAC | Administrator | Verified |
| UC-10 | Infrastructure monitoring | Administrator | Partial: activity dashboard built; Prometheus and Grafana planned |
| UC-11 | Population analytics | Research coordinator | Planned (stretch) |
| UC-12 | Model retraining and deployment | AI engineer | Planned (partial) |

Two deviations from the proposal must be stated. First, the proposal names React Native; the prototype uses Flutter (ADR-001). Only the technology of the presentation layer changed. Second, only Android has been built and tested. The iOS settings exist, but building for iOS needs a Mac with Xcode.

## 3.3 System development method

The proposal chose the iterative prototyping model within the software development life cycle. Its reasons were that requirements in this field are unstable, that patient safety demands early testing, and that the users differ widely in technical skill. The proposal places this inside the Design Science Research paradigm (Hevner et al., 2004), where the artefact is built and evaluated in repeated cycles.

Each iteration followed the micro-cycle of the proposal: design refinement, development, internal testing and evaluation. Figure 3.1 shows the cycle as it was actually followed. Internal testing was a quality gate. It checks formatting, lint, types, tests with at least 80% coverage, builds and security audits for each changed part. A phase could not be committed until the gate passed, and the continuous integration service ran the same gate. Evaluation meant checking the result on the emulator and reviewing it with the owner. The outcome was recorded in the development log and the traceability matrix.

![Figure 3.1: The iterative prototyping cycle as followed](../report/figures/activity-prototyping-cycle.png)

The practice differs from the proposal in one respect. The proposal planned four-week iterations with structured feedback from stakeholders. In the prototype, the owner's review and requests played the evaluation role, and the work was divided into numbered phases rather than fixed four-week blocks. The user acceptance test with clinicians and patients has not been carried out. It needs ethics approval and participants, and its kit is prepared in `docs/uat`. Chapter 5 compares the plan and the actual timeline.

Decisions that changed the design were recorded as architecture decision records (ADRs). Examples are the move to Flutter (ADR-001), the offline extractive chatbot (ADR-009), voice input and read-aloud (ADR-012), hybrid retrieval (ADR-013), push notifications (ADR-014) and the integration of the owner's trained models (ADR-015).

## 3.4 Data and process modelling

The diagrams in this section were drawn from text files kept in the repository, so they can be rebuilt after any change. The database diagrams are generated from the schema.

### 3.4.1 Data flow diagrams

Figure 3.2 is the context diagram. It shows the platform as a single process with the people and systems around it. Patients, clinicians, pathologists and administrators exchange data with it. SmartCare Pro receives de-identified bundles. The phone's speech services exchange words and text with it. The optional Claude service receives the best passages and a question, but only when it is switched on.

![Figure 3.2: Context diagram (DFD level 0)](../report/figures/context-diagram.png)

Figure 3.3 opens the platform into eight processes: authentication, account administration, patient and consent capture, scan and slide management, AI analysis, education and questions, export, and audit. It also shows eight data stores, D1 to D8. The phone's encrypted database (D8) is a store of its own because offline work saves there first. Process 5.0 runs the trained research models; labelled mock models remain only as a fallback for tests (the diagram was redrawn on 3 December 2026 to say so).

![Figure 3.3: Data flow diagram, level 1](../report/figures/dfd-level-1.png)

Figure 3.4 expands process 6.0. A question goes through the safety check, then small talk, then the search of the knowledge base. The answer is written, checked and stored. Speech to text and read-aloud happen on the phone, so no sound reaches the platform.

![Figure 3.4: Data flow diagram, level 2: the assistant and education](../report/figures/dfd-level-2-chatbot.png)

### 3.4.2 Use case diagrams

Figure 3.5 shows the twelve use cases with their actors. Fully built cases are drawn plainly. Partly built cases are yellow. Cases left for later work are grey and dashed (UC-11 and UC-12 among them).

![Figure 3.5: Use case diagram: the whole system (UC-01 to UC-12)](../report/figures/usecase-system.png)

Figure 3.6 narrows the view to the phone app. It shows what patients, clinicians and pathologists can do. It uses include and extend relations. For example, saving on the phone and then synchronising is included in registering a patient.

![Figure 3.6: Use case diagram: the phone app](../report/figures/usecase-mobile-app.png)

Figure 3.7 covers the assistant (UC-07). A person may ask by typing or by voice. The safety check is always included. The kinds of answer, listening to an answer and managing chats are shown as separate cases.

![Figure 3.7: Use case diagram: the assistant (UC-07)](../report/figures/usecase-chatbot.png)

### 3.4.3 Activity diagrams

Figure 3.8 follows one chat message through every decision. The request limit comes first. Then come the urgent-care check, the check for medicine doses, the check for a patient's own results, and small talk. Only then does the knowledge-base search run: keywords first, then meaning. The last step is the answer check. The assistant never claims to diagnose, and an answer without a source is never shown.

![Figure 3.8: Activity diagram: how the assistant answers a message](../report/figures/activity-chat-answer.png)

Figure 3.9 shows the offline-first rule of FR-03. A change is saved on the phone first and queued with an idempotency key. When the phone is online, the queue is sent in batches. The server answers each operation as applied, conflict or rejected.

![Figure 3.9: Activity diagram: saving patients and screenings with or without internet](../report/figures/activity-offline-capture.png)

Figure 3.10 shows voice input and read-aloud (ADR-012). The phone's own speech service turns the speech into text, and the text goes through the same safety rules as a typed question. Reading aloud uses the phone's text-to-speech, and nothing is sent.

![Figure 3.10: Activity diagram: asking by voice and listening to the answer](../report/figures/activity-voice-question.png)

Figure 3.11 shows how an AI analysis is requested. The backend checks the consent, the screening record and that no other job is running. It sends de-identified inputs, queues the job and stores the labelled result. A result from the research models carries the research disclaimer. A result from a fallback mock carries the banner "DEVELOPMENT MOCK DATA — NOT A CLINICAL RESULT."

![Figure 3.11: Activity diagram: requesting an AI analysis](../report/figures/activity-ai-analysis.png)

### 3.4.4 Sequence diagrams

Figure 3.12 shows signing in. Five failed attempts lock the account for 15 minutes. A lockout stops new sign-ins only; it no longer ends sessions that are already open. This was a defect found in the review of 2 October 2026: a stranger could type five wrong passwords and sign a clinician out. After sign-in, the app holds a 15-minute access token. The refresh token is opaque and is rotated on every use. Reuse of an old token revokes the whole token family. A malformed refresh cookie now gives a 401 answer instead of a server error.

![Figure 3.12: Sequence diagram: signing in and renewing the session](../report/figures/sequence-sign-in.png)

Figure 3.13 follows a question from the chat screen through the gateway guards, the chatbot service and the AI service to MongoDB and the audit log. The audit entry records the safety result and the number of sources, never the text.

![Figure 3.13: Sequence diagram: asking the assistant a question](../report/figures/sequence-chat.png)

Figure 3.14 shows synchronisation. The outbox on the phone is sent as a batch. The server returns a result per operation. The phone then downloads the facility's changes with a cursor.

![Figure 3.14: Sequence diagram: offline capture and synchronisation](../report/figures/sequence-offline-sync.png)

Figure 3.15 shows how an analysis is requested and read. The request answers at once with status 202. The app then polls the job until a report exists.

![Figure 3.15: Sequence diagram: requesting and reading an AI analysis](../report/figures/sequence-ai-analysis.png)

Figure 3.16 shows the export to SmartCare Pro (UC-08). The export reads only fields that are safe after de-identification and covers all 18 Safe Harbor identifier classes. The bundle is downloaded or posted to the endpoint, and the export is audited with counts only.

![Figure 3.16: Sequence diagram: exporting de-identified records to SmartCare Pro](../report/figures/sequence-fhir-export.png)

Figure 3.17 shows push notifications (ADR-014). A patient's phone is registered after sign-in. A new notification is claimed by an outbox and sent through Firebase Cloud Messaging with its text only, hidden on a locked phone. Signing out removes the phone. A phone is also removed when all of the account's sessions end, for example after a password reset. Push is built and tested with stand-ins, but it needs the owner's Firebase project before it can work.

![Figure 3.17: Sequence diagram: push notifications](../report/figures/sequence-push.png)

### 3.4.5 State diagrams

Figure 3.18 shows the life of a change saved on the phone. It starts as pending, becomes sending, and ends as synced, conflict or rejected. A network failure returns it to pending. A conflict keeps both copies until the clinician chooses.

![Figure 3.18: State diagram: a change saved on the phone](../report/figures/state-offline-change.png)

Figure 3.19 shows an AI job. It moves from queued to running, then to succeeded, failed or timed out. After a backend restart, a queued job is queued again, and a job that had run too long is marked as failed.

![Figure 3.19: State diagram: an AI analysis job](../report/figures/state-ai-job.png)

Figure 3.20 shows the chat message box. It can be empty, typing, listening, sending, or marked voice unavailable when the phone has no speech service. Listening stops after three seconds of silence or 60 seconds, and the words stay in the box for the person to check.

![Figure 3.20: State diagram: the chat's message box with voice input](../report/figures/state-voice-input.png)

## 3.5 Program, database and interface design

### 3.5.1 Architecture

The platform keeps the six layers of the proposal. Figure 3.21 shows what each layer holds in the prototype. Layer 1 has the Flutter app and the React admin website. Layer 2 is the API gateway, which runs first on every call. Layer 3 holds the application services. Layer 4 is the AI service. Layer 5 holds the data stores. Layer 6 is the infrastructure, which here means Docker Compose, scripts and continuous integration. The proposal's separation of the gateway as a security perimeter and of the AI layer behind a defined contract was kept.

![Figure 3.21: The six-layer architecture as built](../report/figures/architecture-layers.png)

Figure 3.22 shows where each part runs. The phone or emulator holds the app and its encrypted database. The Windows laptop runs PostgreSQL and MongoDB as services, the NestJS backend and admin website on Node.js, the AI service in a Python environment, and Redis, MinIO and Qdrant in Docker. Firebase and Anthropic are shown as outside services that stay switched off until the owner configures them. Kubernetes, a web application firewall and a content delivery network are production concerns that are documented but not built.

![Figure 3.22: Deployment diagram](../report/figures/deployment.png)

### 3.5.2 Components and classes

Figure 3.23 shows the backend modules and their real dependencies, taken from the constructors of the services. It also shows the order of the gateway guards: the address rate limit, the token check, the per-account rate limit and the permission check. Services such as patients, clinical, sync, imaging, AI, chatbot, FHIR export and notifications sit behind these guards. The audit and crypto modules are shared by most services.

![Figure 3.23: Component diagram: the backend modules](../report/figures/component-backend.png)

Figure 3.24 shows the classes in the app that serve the assistant. A chat controller keeps the conversation. Voice input and read-aloud sit behind two interfaces, a speech service and a read-aloud service. Tests can replace both, which is how the voice features were tested without a real voice.

![Figure 3.24: Class diagram: the app's assistant, voice input and read-aloud](../report/figures/class-app-chat-audio.png)

Figure 3.25 shows the classes for offline work. A local store wraps the encrypted database. A sync engine sends the outbox and merges server changes. An upload queue holds files that wait to be sent. One sync runs at a time, and failures are retried with a wait that doubles from 2 seconds up to 15 minutes.

![Figure 3.25: Class diagram: the app's offline storage and synchronisation](../report/figures/class-app-offline.png)

Figure 3.26 shows the assistant on the server. The backend's chatbot module applies the safety rules and stores conversations. The AI service's chat module holds the keyword retrieval, the meaning search, the knowledge base and the optional Claude writer. Retrieval follows ADR-013. A BM25 keyword search decides whether a question is covered. The MedCPT model (Jin et al., 2023) chooses the article, and the keywords choose the section inside it. If the closest passage is far from the question, the answer is "no reviewed information". The model only ranks passages. It writes no text. This is a hybrid of the retrieval-grounded design in the proposal (Lewis et al., 2020), with three differences: a dot product instead of cosine similarity, every keyword match ranked instead of the top five, and a vector file instead of Qdrant, because the knowledge base has only 32 passages.

![Figure 3.26: Class diagram: the assistant on the server](../report/figures/class-chat-server.png)

### 3.5.3 Application programming interface

The backend exposes 75 REST routes under `/api/v1`. Figure 3.27 groups them by resource and shows the permission each route needs and the roles that hold it by default. It is generated from the access matrix, and the quality gate fails if the diagram is out of date. Every route that is not public needs a valid token and an active account. Administrators can change a role's permissions, within locks that keep duties separate.

![Figure 3.27: API diagram: every route, its permission and its default roles](../report/figures/api-map.png)

The backend describes its own API with OpenAPI 3. Figure 3.28 is a screenshot of the explorer that the running backend serves. The AI service is reachable only from the backend, with a service token, through a versioned HTTP contract.

![Figure 3.28: The API explorer (OpenAPI 3, Swagger UI)](../report/img/web-api-explorer.png)

### 3.5.4 Relational database design

PostgreSQL holds the structured data. The schema has 20 tables. Figure 3.29 shows all of them with their keys, in crow's-foot notation.

![Figure 3.29: Entity-relationship diagram: all PostgreSQL tables and their keys](../report/figures/erd-overview.png)

Figure 3.30 shows accounts, roles and sessions: users, roles, permissions, the two link tables, refresh tokens and password reset tokens. Figure 3.31 shows facilities, patients, clinical records, consents, imaging studies and histopathology specimens. Figure 3.32 shows AI jobs and models, explainability artefacts, notifications, the phones that receive push notifications, sync operations and the audit log.

![Figure 3.30: ERD: accounts, roles and sessions](../report/figures/erd-accounts.png)

![Figure 3.31: ERD: facilities, patients, screenings, consent, scans and slides](../report/figures/erd-patients.png)

![Figure 3.32: ERD: AI jobs, notifications, synchronisation and the audit log](../report/figures/erd-ai-sync-audit.png)

The conventions are the same in all tables. Primary keys are UUIDs. Times are stored with time zone. Records that can be edited offline carry a version number for conflict detection and a client UUID that keeps one identity across retries. Large files are never stored in PostgreSQL. A row keeps only a server-generated storage key, a SHA-256 sum, a size and a type.

The database enforces integrity itself. There are 18 foreign keys and unique keys. CHECK constraints limit the clinical values: PSA, PI-RADS from 1 to 5, Gleason patterns from 1 to 5 and ISUP grade group from 1 to 5. Free PSA may not exceed total PSA. Triggers make the audit log append-only and chain each row's hash to the previous row.

#### Normalisation

The schema was checked against the normal forms. Table 3.5 summarises the result.

Table 3.5: Normalisation of the PostgreSQL schema

| Form | How the schema meets it |
|---|---|
| Keys | Every table has a primary key: a UUID `id`, except `user_roles` (`user_id`, `role_id`) and `role_permissions` (`role_id`, `permission_id`), which have composite keys, and `audit_logs`, keyed by a sequence number `seq`. Alternate keys are unique columns, such as `users.email` and `push_devices.token`, so one phone is registered only once |
| First normal form | Values are atomic. The many-to-many relations (users and roles, roles and permissions) are resolved by the two link tables |
| Second normal form | The only composite keys are those of the link tables. `role_permissions` has no other column, and `user_roles.assigned_at` depends on the whole key |
| Third normal form | Facility details are stored once in `facilities` and referenced by `facility_id`. Role names are stored once in `roles`. PSA density and the free-to-total PSA ratio are calculated when a record is read, not stored |

There are deliberate exceptions. Some columns hold JSON values where the shape varies or the data is only displayed: `clinical_records.symptoms`, `ai_jobs.inputs`, `model_versions` and `input_notes`, `ai_models.evaluation`, `sync_operations.conflict_detail` and `audit_logs.details`. The column `histopathology_specimens.isup_grade_group` is computed by the server from the two Gleason values and stored with the review, so that the review is a fixed record. AI reports, chats and scan details live in MongoDB as documents linked by an identifier.

### 3.5.5 Document database and object storage

MongoDB holds four collections: `ai_reports`, `ai_inference_logs`, `imaging_metadata` and `chatbot_conversations`. Figure 3.33 shows them with their rules. Each collection has a server-side schema validator. In `ai_reports`, the field `provenance` must be `MOCK` or `RESEARCH_MODEL`, and a disclaimer is required, so a report cannot be stored without its label. Chat conversations expire automatically 180 days after the last message and belong to one account. Language must be `en`, `bem` or `nya`, although Bemba and Nyanja answer only "not available yet" until human-verified content exists.

![Figure 3.33: MongoDB: the four document collections and their rules](../report/figures/database-mongodb.png)

Scans and slides go to object storage with server-generated keys, so a user's file name can never become a path. Objects are written once. The vector database (Qdrant) is ready but not used, because the passage vectors fit in one file.

### 3.5.6 The phone's database

The app keeps an encrypted database for offline work. It uses Drift with SQLCipher (AES-256). The key is generated for each installation and kept in the Android Keystore. Figure 3.34 shows the six tables: local patients, local clinical records, the outbox, sync conflicts, pending uploads and a small meta table. The outbox is the heart of FR-03. Each operation has a unique idempotency key, an order number and a base version. When another user signs in, or the user signs out, the data on the phone is wiped.

![Figure 3.34: The phone's encrypted database](../report/figures/database-phone.png)

### 3.5.7 Interface design

The interface follows four principles. Clinical values are shown in neutral ink and never in good or bad colours. States such as severity and sync are written in words, not only in colour. Targets are at least 48 dp and inputs are 52 px tall, with body text of 15 px or more. Nothing interprets a patient's results: the results screen shows values with the fixed note "Your clinician will explain what this means for you."

Figure 3.35 shows every route of the app and how people move between screens, by role. The router sends each person to the home of their role. Hiding a screen is a convenience only. The server decides every permission.

![Figure 3.35: The app's screens and navigation](../report/figures/navigation-app.png)

The look is a modern health-app style in awareness blue (ADR-008, ADR-011). It has light and dark modes and large rounded cards. Every text pair is tested for a contrast of at least 4.5 to 1 in both modes. After the review of 2 October 2026, text-field and button outlines were darkened to reach 3 to 1 against their background, as WCAG 1.4.11 requires. They had been between 1.5 and 2.6 to 1. Tests now check this on the app and on the admin website.

Figure 3.36 shows the patient screens: sign-in, the patient home, the Learn tab in dark mode and an article being read aloud. Every article is marked as a draft for clinician review. Bemba and Nyanja are shown but disabled.

![Figure 3.36: Interface design: patient screens](../report/img/app-signin.jpg)

![Figure 3.36 (continued): Patient home (emulator)](../report/img/app-home-device.jpg)

![Figure 3.36 (continued): Learn (dark mode)](../report/img/app-learn.jpg)

![Figure 3.36 (continued): An article read aloud (emulator)](../report/img/app-article-device.jpg)

Figure 3.37 shows the assistant: the empty chat, an answer with its sources, casual chat, past chats and a spoken question. The answer is the AI service's real answer to that question. The casual replies are the backend's real replies. In the recording picture a stand-in plays the part of the phone's speech service. Speech recognition has not yet been checked with a real human voice on a device.

![Figure 3.37: Interface design: the assistant](../report/img/app-chat-empty.jpg)

![Figure 3.37 (continued): An answer with its sources](../report/img/app-chat-answer.jpg)

![Figure 3.37 (continued): Casual chat](../report/img/app-chat-casual.jpg)

![Figure 3.37 (continued): Past chats](../report/img/app-chat-history.jpg)

![Figure 3.37 (continued): Speaking a question](../report/img/app-chat-recording.jpg)

Figure 3.38 shows the clinician home, with the patient list, the sync status and the entry points for the assistant and AI results.

![Figure 3.38: Interface design: clinician home](../report/img/app-clinician.jpg)

Figure 3.39 shows the admin website: the dashboard, the accounts list and the delete dialog. Synthetic API answers were used for these pictures, and the dashboard numbers are made up for the picture. The dashboard shows counts and staff emails only, never patient names or clinical values.

![Figure 3.39: Interface design: the admin website](../report/img/admin-dashboard.png)

![Figure 3.39 (continued): The accounts list](../report/img/admin-users.png)

![Figure 3.39 (continued): Delete this account?](../report/img/admin-delete.png)

Figure 3.40 shows the five trained models in the AI service: what each model reads, what it gives, and how the fusion joins them (ADR-015).

![Figure 3.40: Component diagram: the five trained models in the AI service](../report/figures/component-ai-models.png)

Figure 3.41 shows the clinician's screens on the emulator, with a throwaway synthetic clinician and a synthetic patient: the patient's record, a screening record with symptoms, the symptoms on the screening form, consent, the uploaded MRI exam and slide, and the adding of an MRI volume with its sequence.

![Figure 3.41: Interface design: the clinician's screens (emulator)](../report/img/app-patient-detail-device.jpg)

![Figure 3.41 (continued): Screening record](../report/img/app-screening-record-device.jpg)

![Figure 3.41 (continued): Symptoms](../report/img/app-form-symptoms-device.jpg)

![Figure 3.41 (continued): Consent](../report/img/app-consent-device.jpg)

![Figure 3.41 (continued): Images and slides](../report/img/app-images-slides-device.jpg)

![Figure 3.41 (continued): Adding a file](../report/img/app-upload-mri-device.jpg)

Figure 3.42 shows the AI report of one analysis by all five trained models, made from synthetic inputs: the result and the models used, each model's result, the combined score with the Grad-CAM heatmap, the SHAP contributions and the accuracy figures. The inputs are synthetic, so the results mean nothing medically. The last picture is the patient's own view. It shows their values only, with the words "Your clinician will explain what this means for you."

![Figure 3.42: Interface design: the AI report (emulator)](../report/img/app-report-1-device.jpg)

![Figure 3.42 (continued): Report 2](../report/img/app-report-2-device.jpg)

![Figure 3.42 (continued): Report 3](../report/img/app-report-3-device.jpg)

![Figure 3.42 (continued): Report 4](../report/img/app-report-4-device.jpg)

![Figure 3.42 (continued): Report 5](../report/img/app-report-5-device.jpg)

![Figure 3.42 (continued): The patient's results](../report/img/app-my-results-device.jpg)

## 3.6 Security and ethical design

Security was designed in layers, so that no single control carries the whole risk. The gateway authenticates, authorises, validates and rate-limits every request before any service sees it.

**Authentication and sessions.** Passwords are hashed with Argon2id. Access tokens last 15 minutes and are signed with an asymmetric key. Refresh tokens are opaque, stored only as hashes, and rotated on every use. The account and session are checked in the database on every request, so disabling an account works at once.

**Role-based access control.** There are four roles: patient, clinician, pathologist and administrator. Permissions are assigned to roles in the database. Services also check the scope of a resource: staff see only patients of their own facility, and a patient reads only their own record. Other facilities' identifiers answer 404. Administrators have no clinical access. Self-registration can create a patient account only.

**Consent.** Consent is recorded per type, with grant and withdrawal. An AI analysis cannot be requested without active consent for it, and the FHIR export selects only patients whose consent covers the purpose. A patient can see and withdraw their own consents in the app.

**Data protection.** The phone database is encrypted with SQLCipher. On the server, name, national ID and phone are encrypted per column with AES-256-GCM. The national ID also has a keyed hash so that a patient can be found without storing the ID in clear. TLS 1.3 is the only protocol at the reverse proxy. Uploaded files are accepted by their magic bytes only, and their names are never stored.

**De-identification.** The AI service never receives direct identifiers. It gets a keyed pseudonym, clinical values and de-identified copies of files. DICOM identifying values are overwritten, image metadata is removed, and the label and macro pictures of slides are blanked. A scan flagged as having burned-in annotation is not sent. A label photographed inside the scan area itself is not removed, which is a recorded limit.

**FHIR Safe Harbor.** The export covers all 18 identifier classes of Safe Harbor. Names, telephone numbers, email addresses, national IDs, record numbers, account numbers and free text are removed. Dates are reduced to the year. From age 90, the birth year is removed. Place is reduced to the country and an urban or rural class. Resource identifiers are keyed pseudonyms. A test plants a synthetic patient carrying every identifier the system can hold and checks each class. De-identified data is not anonymous, and the files are meant for approved research under a data-sharing agreement. Results from labelled mock models are never exported.

**Audit.** The audit log is append-only. Database triggers reject updates and deletes, and each row stores the hash of the previous row, so tampering is detected. A verification function finds the first broken row. Sign-ins, reads of patient records, changes, AI requests, exports and administrator actions are logged. Chat entries record the safety result and never the text. A superuser could still disable the triggers. Detection through the hash chain is the control, and a restricted database role is planned for production.

**Honest AI.** Every AI output carries its provenance, a model version and a disclaimer. Accuracy figures come only from stored evaluation records. A fairness check flags any gap above 0.05 in the AUC between groups; the fusion model is flagged, with an AUC of 0.77 at one hospital against 0.91 at another. This follows the concern of Obermeyer et al. (2019) about bias, and the call of Rudin (2019) for explanations: each module that ran has a Grad-CAM image, SHAP values or a stated reason for having none. The models were trained on Dutch and Swedish data and are not validated for Zambia, so results are decision support for a clinician and not a diagnosis.

**Chat and voice privacy.** The chatbot answers only from reviewed passages and treats retrieved text as data, not as instructions. Without a Claude key, questions never leave the system. With a key, identifiers are removed first and every answer is labelled "Written by AI (Claude)". The microphone permission is requested only when the microphone is first tapped, and the app never records or stores sound. The phone's speech service may process voice on a server, which a data-protection review must cover before real use.

**Ethical position.** The prototype uses synthetic data only. Real use needs ethics approval, a data-protection review, a local validation of the models and clinician sign-off of the knowledge base. The app states on its sign-in screens that it is not an official government service.

## 3.7 Chapter summary

This chapter turned the proposal's methodology into a concrete design. The requirements were set out as twelve functional and eleven non-functional requirements, with twelve use cases and their status. The iterative prototyping method was applied through phases guarded by a quality gate. The system was modelled with data flow, use case, activity, sequence and state diagrams. The design keeps the proposal's six layers, with Flutter replacing React Native. The data are held in 20 relational tables that meet the third normal form apart from stated JSON exceptions, in four MongoDB collections, and in a six-table encrypted database on the phone. Consent, de-identification, role-based access, an append-only audit log and a Safe Harbor FHIR export form the security and ethical design.

The limits are clear. All data is synthetic. The AI models are research models trained on Dutch and Swedish data and are not validated for Zambia. The knowledge base awaits clinician sign-off. Bemba and Nyanja are unavailable. User acceptance testing and the SUS score have not been carried out. Push notifications need the owner's Firebase project, and iOS has not been built. Chapter 4 describes the implementation and testing of this design.
