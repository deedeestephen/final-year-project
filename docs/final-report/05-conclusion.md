# Chapter 5: Conclusion and recommendations

## 5.1 Summary of the work

The proposal behind this project began with a plain observation. More than 560 Zambian men die of prostate cancer each year, and the average diagnostic delay is 83.4 days. The aim was to design an AI-driven mobile health platform that supports earlier diagnosis within the Zambian health system. The proposal set five objectives and scoped the study to design and methodology. It left full implementation to later work.

This project went further than that scope. It built a working research prototype that follows the six-layer architecture of the proposal. The prototype has a phone app for patients, clinicians and pathologists, with offline capture and synchronisation. It has an administration website, an API gateway and application logic, an AI service, and data stores. It also has a chatbot that answers from a reviewed knowledge base, and an export of de-identified records in HL7 FHIR R4 format. The method followed the Design Science Research paradigm (Hevner et al., 2004), with iterative prototyping in 19 phases (Phases 0 to 18) and extra work after them. Each phase ended only when its quality gate passed.

The prototype is not a medical device. It uses synthetic data only. Its AI output is research output, labelled as such, and it is never a clinical diagnosis. The rest of this chapter judges the work against the objectives, compares the plan with what happened, and states the limits plainly.

## 5.2 Achievement of each objective

Table 5.1 sets each objective against what was done and the evidence. The last column gives an honest status. "Met" is used only where a test or measurement supports it.

Table 5.1: Achievement of the five objectives

| Objective | What was done | Evidence | Honest status |
|---|---|---|---|
| 1. A secure, offline-first mobile application (AES-256, TLS 1.3, role-based access control, FHIR R4) | A Flutter app (ADR-001) with an encrypted on-device database (SQLCipher, AES-256) and a sync engine that applies each change once. The backend encrypts identifiers with AES-256-GCM. TLS 1.3 is enforced at the reverse proxy, and role-based access control guards every route. | `tls-check.sh` run against the real nginx template: TLS 1.3 accepted, 1.2 and 1.1 refused. 66 routes checked against the access matrix with 0 rule breaks. The official HL7 validator reported 0 errors on the FHIR export. 100 phones sending 20 changes each: all 2,000 saved, none twice. | **Met for the prototype, with two departures.** The proposal named React Native, and Flutter was built instead. Only Android was built and tested. iOS was not built. Push notifications are built but need the owner's Firebase project to be switched on. |
| 2. A multi-modal AI inference engine (U-Net, ResNet-50, ANN, patch-CNN with MIL, XGBoost fusion; target AUC-ROC of at least 0.90) | All five models, trained by the project owner on public data, were installed with pinned checksums. They run together through the AI service, with Grad-CAM and SHAP explanations. | Cross-validated AUC: U-Net lesion detection 0.688, ResNet-50 0.793, clinical ANN 0.870 (0.714 without PI-RADS), fusion 0.866 with MRI (0.738 without). Model 4 (slide grading): AUC 0.903 for ISUP grade group 2 or higher, quadratic weighted kappa 0.802. | **Partly met.** The engine was built and runs end to end. The target of 0.90 was not reached by the imaging model (ResNet-50, 0.793). Models 1, 2 and 4 have not been checked on real images. Model 5 has a known fault (section 5.5). Nothing is validated for Zambia. |
| 3. An NLP-powered RAG chatbot grounded in a curated knowledge base, in English and Zambian languages, within 2 seconds | A chatbot that quotes passages from a reviewed knowledge base. BM25 keyword search decides whether a question is covered, and MedCPT (Jin et al., 2023) orders the passages by meaning. It has safety rules, voice input and read-aloud. | 95th-percentile answer time of 514 ms with the meaning search, with 100 clinicians asking at once and 0 errors. | **Partly met.** The time target was met. English works. Bemba and Nyanja are not available. The knowledge base is marked "draft for review" and awaits clinician sign-off. Retrieval differs from the proposal (a vector file, not Qdrant; no fine-tuned generative model). |
| 4. A data collection, pre-processing and training methodology (transfer learning, fairness-aware training, stratified 5-fold cross-validation) tailored to Zambian data | The models were trained on public data with 5-fold patient-grouped cross-validation. A fairness check compares stored per-group AUCs and flags a gap above 0.05. | Out-of-fold predictions and result files from the owner; a test recomputes the fairness flag from stored results. | **Partly met, and not met for Zambia.** No Zambian data were collected. The methodology was applied only to public Dutch and Swedish data. Ethics approval would be needed first. |
| 5. An ethical, privacy and regulatory framework (consent, de-identification, bias monitoring, Grad-CAM, SHAP, Zambian cyberlaw) | Consent is tracked and gates AI analysis. Safe Harbor de-identification covers the FHIR export (one test per identifier class), the AI requests and the scan copies. The audit log is append-only and hash-chained. Grad-CAM and SHAP are computed, never invented. | The 7 findings of the security review (F-1 to F-7) were fixed. Dependency audits found 0 known vulnerabilities. A secret scan of the full git history found no real secret. | **Met in software; open in governance.** Ethics approval, a data-protection review under Zambia's Data Protection Act (2021) and the legal review of hosting have not been done. |

Against the non-functional targets, the results are mixed. Five hundred simulated users caused 0 errors, and the 95th-percentile response time was 156 ms (27 ms when the test was repeated on 2 December 2026 with installed databases). This was measured on a development laptop, not on production servers. The 3-second AI target (NFR-02) was met only with mock models, at 545 ms. With the real models, one full MRI analysis took 137.7 seconds on its first request, because the networks must load first. The 99.5% uptime target (NFR-03) cannot be measured in a prototype. The usability target (SUS of at least 75, NFR-04) was not tested. The accessibility target (WCAG 2.1 AA, NFR-11) is only partly met, because no screen-reader users have tried the app.

## 5.3 Plan versus actual

The proposal planned nine phases over twelve months (Figure 1.1). The proposal gave months M1 to M12 and no calendar dates. The development log records the actual work from 23 September 2026 to 1 December 2026, about ten weeks (Figure 1.2). Figure 1.2 shows one mark for each commit, on the day it was made.

Three differences stand out.

1. **The scope grew.** The plan was a design and a blueprint. The result is a working prototype with a full test suite, a security review and a performance study. The plan also described the full implementation as work for later phases. In the end, the owner's trained models were integrated on 30 November and 1 December 2026.
2. **The AI work did not run in parallel with the app.** The plan had AI model development and mobile development running side by side (Phases 4 and 5), with Phase 3 collecting Zambian data first. The system was built first, with clearly labelled mock models. The real models replaced them last. This kept the interfaces stable, but it meant that real-model performance was measured late. The Zambian data collection did not happen.
3. **Some planned items moved out.** User acceptance testing was planned within the study. It did not happen, because it needs ethics approval and participants. Prometheus and Grafana monitoring (UC-10), population analytics (UC-11) and retraining support (UC-12) are partial or planned only.

## 5.4 Contributions

The contributions are modest and are stated as such.

- **A working, traceable reference prototype.** Every requirement, use case and ethics item is traced to its code, its test and its status in the requirements traceability matrix. The quality gate runs format, lint, type checks, all tests, builds, dependency audits, the FHIR validator, the TLS check and a secret scan. Test coverage stands at 94.4% of statements in the backend (454 tests), 99% in the AI service, 91.3% of lines in the phone app and 87.7% of statements in the admin website.
- **Design lessons for offline-first clinical software.** The sync engine is idempotent and keeps conflicts visible for a person to resolve. These choices may transfer to other low-connectivity settings.
- **Honest AI provenance.** Every result carries a provenance label (`MOCK` or `RESEARCH_MODEL`) and a disclaimer. The database refuses a report without them. No uncertainty interval is invented for real models.
- **A safe, explainable assistant.** The chatbot only quotes or paraphrases reviewed passages. Safety rules run before every answer. The two-stage retrieval, with keywords deciding and MedCPT ordering, is documented in ADR-013 with measured results.
- **A user testing kit.** The kit holds a plan, an information and consent form, task sheets for each role, the SUS questionnaire and a results template. It is ready for use once ethics approval is granted.
- **A user-research survey and API test collections.** A Google Apps Script (`docs/survey`) builds a survey of 32 questions in 6 pages, with consent first and separate pages for health workers and community members; it has not been sent to anyone, so there are no survey results. Postman and Insomnia collections (`2-api-gateway/collections`, 48 requests) were run with Newman against the running system: 48 of 48 requests and 86 of 86 checks passed.
- **Checked integration of research models.** The installer refuses any model file whose checksum differs from the pinned value. The fusion output equals XGBoost's own classifier on all 1,500 exams.

## 5.5 Limitations

The limitations below matter more than any single result above. Nobody should read the AI figures without them.

**Data**

1. **All data are synthetic.** No real patient took part. Performance figures for the app and the pipeline come from made-up records.
2. **The research models were trained on public data from other countries.** The imaging models used the PI-CAI data, from three Dutch hospitals. The slide model used the PANDA slides from Radboud (the Netherlands) and Karolinska (Sweden).
3. **The accuracy figures are internal cross-validation results.** Settings were also chosen on the same data, so the figures may be slightly optimistic. The models are **not validated for Zambian patients or scanners**.
4. **Models 1, 2 and 4 have not been checked on real images.** Their end-to-end tests used synthetic scans and slides. Those tests show that the models load and run. They say nothing about accuracy.
5. **Model 5 has a known fault.** The saved final model stopped training after 18 trees, while the cross-validation folds used about 183. Its scores are squeezed into a narrow band (0.32 to 0.63 with MRI, 0.44 to 0.57 without). The 92% sensitivity cut-offs fall below every score, so the app shows the score with no cut-off and does not present it as a probability. The owner must re-save the model with the longer training.

**Chatbot and language**

6. The chatbot's knowledge base awaits clinician sign-off. It has six patient articles and a clinician reference. It is silent on practical barriers such as cost, distance and fear of biopsy.
7. Bemba and Nyanja are not available. These languages need human-verified translations.

**People and governance**

8. User acceptance testing and the SUS measurement were not carried out. Ethics approval from the ZCAS University Ethics Review Board, and from the National Health Research Authority for facility staff and patients, is needed first.
9. Voice input was not checked with a real human voice. On the emulator, the recogniser opened but heard no speech.

**Platform**

10. Push notifications are built and tested with stand-ins for Firebase. They need the owner's own Firebase project to work.
11. iOS was not built. It needs a Mac with Xcode.
12. A report cannot yet reach the patient's app (UC-06). This waits for validated models and a clinician's sign-off.
13. Importing an MRI exam needs three volume files (T2W, ADC and DWI). Converting a hospital's DICOM series is a step outside the app.

**Deployment**

14. The security review was internal. It was not an independent penetration test. Eight residual risks remain before real patient data (R-1 to R-8):

| ID | Residual risk |
|---|---|
| R-1 | A label photographed inside the scan area of a slide stays in the picture. |
| R-2 | Password-reset links go to a local outbox. There is no SMS or e-mail delivery. |
| R-3 | Administrators have no second factor. |
| R-4 | Key management (KMS), encryption at rest for object storage, database TLS and encrypted backups are documented but not provisioned. |
| R-5 | Burned-in text in DICOM is detected from the scanner's flag only, not from the pixels. |
| R-6 | De-identified data are not anonymous. |
| R-7 | An independent penetration test has not been done. |
| R-8 | Demo accounts and seed data exist in development. |

## 5.6 Recommendations and future work

The steps below are listed in order of priority.

1. **Seek ethics approval and a data-protection review first.** Approval from the ZCAS University Ethics Review Board and the National Health Research Authority is a precondition for every item below that involves people. The review should also cover the speech service, Claude and Firebase, because data would leave the country.
2. **Fix and re-test Model 5.** Re-save the final model with the cross-validation tree count and no early stopping. Version 2 of the notebook makes this change and adds a calibrated chance with an explanation. Then check the cut-offs again.
3. **Check Models 1, 2 and 4 on real images.** Use public PI-CAI exams and PANDA slides, and ask a radiologist to review the Grad-CAM heatmaps.
4. **Validate externally on Zambian data.** This needs local data, ethics approval and, where needed, retraining. The proposal's own caution applies: initial performance may fall below international systems. The calibrated chance reflects PI-CAI, where 28% of the exams had significant cancer. It must be checked on local patients before use in care.
5. **Run the user acceptance test.** Use the prepared kit with at least five people in each user group at the Cancer Diseases Hospital, the University Teaching Hospital and one rural or peri-urban facility. Add a test with screen-reader users.
6. **Obtain clinician sign-off of the knowledge base** and commission human-verified Bemba and Nyanja translations.
7. **Complete deployment hardening.** Work through R-1 to R-8. Choose an SMS or e-mail provider, add a second factor for administrators, provision key management, and commission an independent penetration test.
8. **Extend the platform.** Build and test iOS. Switch on push with a Firebase project. Add on-device inference for the clinical ANN where there is no connection. Add federated learning across institutions, and training for health workers. Later extensions named in the proposal are mpMRI and PSMA PET/MRI integration and longitudinal outcome tracking.
9. **Align with national infrastructure.** Test the FHIR export against a real SmartCare Pro endpoint, in line with the Digital Health Strategy 2022–2026 (Ministry of Health Zambia, 2022). The current endpoint is a mock.

## 5.7 Final statement

This project set out to show that an AI-supported, offline-capable mobile platform for prostate cancer diagnosis could be designed and built for the Zambian setting. The software side of that claim is largely supported. The prototype is secure by design, tested and traceable. It works offline, and it labels every AI result honestly. The clinical side is not yet supported. The models have not been validated on Zambian patients, the usability target has not been tested, and ethics approval has not been obtained. The prototype should therefore be read as a foundation for the next stage of research. It is not a tool for use with patients. Prostate cancer is detectable, and the delay in Zambia is a system problem. This work offers a tested starting point for closing it, and the remaining steps are clear.
