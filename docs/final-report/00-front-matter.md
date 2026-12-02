<!-- This draft was prepared with AI assistance (Claude) and must be reviewed, edited and verified by the student against ZCAS University rules on the use of AI before submission. -->

# An Artificial Intelligence-Driven Mobile Health Platform for Enhanced Prostate Cancer Diagnosis and Detection within the Zambian Healthcare System

**Final-year project report**

**Programme:** Bachelor of Science in Computer Science

**Course code:** CCS4801

**Institution:** ZCAS University, School of Computing, Technology & Applied Sciences

**Student name:** [STUDENT NAME]

**Student number:** [STUDENT NUMBER]

**Supervisor:** [SUPERVISOR]

**Date of submission:** [SUBMISSION DATE]

---

## Declaration

[DECLARATION - student to sign]

## Acknowledgements

[ACKNOWLEDGEMENTS - student to write]

---

## Abstract

More than 560 men die of prostate cancer in Zambia each year. Diagnosis is often late, with an average delay of 83.4 days, because specialists, imaging and pathology services are scarce. This project designed and built a research prototype of an AI-driven mobile health platform to support earlier diagnosis. It follows a six-layer architecture. It has a Flutter phone app with an encrypted offline database, a NestJS backend, a Python AI service, data stores, a chatbot and an export of de-identified records in HL7 FHIR R4 format. The method was Design Science Research with iterative prototyping. Each of 19 phases ended with an automated quality gate.

The prototype meets its security and interoperability goals in tests. TLS 1.3 is enforced, 66 routes pass the access rules, the FHIR export passes the official validator, and 500 simulated users caused no errors. Five research models were integrated: a U-Net, a ResNet-50, a clinical neural network, a slide-grading network and an XGBoost fusion model. Their cross-validated AUC values range from 0.688 to 0.903. The imaging target of 0.90 was not reached.

The limits are significant. All data are synthetic. The models were trained on public Dutch and Swedish data and are not validated for Zambia. Three models have not been checked on real images. One model has a known scoring fault. The chatbot works in English only, and its knowledge base awaits clinician sign-off. User testing was not carried out, and ethics approval is needed first. The prototype is a foundation for further research. It is not a clinical tool.

**Keywords:** prostate cancer; mobile health; artificial intelligence; offline-first; Zambia; clinical decision support; HL7 FHIR; explainability

---

## List of abbreviations

| Abbreviation | Meaning |
|---|---|
| ADC | Apparent diffusion coefficient (an MRI sequence) |
| AES | Advanced Encryption Standard |
| AI | Artificial intelligence |
| ANN | Artificial neural network |
| API | Application programming interface |
| AUC | Area under the receiver operating characteristic curve |
| BM25 | Best Matching 25 (a keyword ranking function) |
| CNN | Convolutional neural network |
| DICOM | Digital Imaging and Communications in Medicine |
| DRE | Digital rectal examination |
| DWI | Diffusion-weighted imaging |
| FHIR | Fast Healthcare Interoperability Resources |
| FCM | Firebase Cloud Messaging |
| Grad-CAM | Gradient-weighted Class Activation Mapping |
| HL7 | Health Level Seven |
| ISUP | International Society of Urological Pathology |
| JWT | JSON Web Token |
| MIL | Multiple instance learning |
| mHealth | Mobile health |
| MRI | Magnetic resonance imaging |
| NFR | Non-functional requirement |
| NHRA | National Health Research Authority |
| PANDA | Prostate cANcer graDe Assessment (a public slide dataset) |
| PI-CAI | Prostate Imaging: Cancer AI (a public MRI dataset) |
| PI-RADS | Prostate Imaging Reporting and Data System |
| PSA | Prostate-specific antigen |
| RAG | Retrieval-augmented generation |
| RBAC | Role-based access control |
| SHAP | Shapley additive explanations |
| SUS | System Usability Scale |
| TLS | Transport Layer Security |
| UAT | User acceptance testing |
| WCAG | Web Content Accessibility Guidelines |
| XGBoost | Extreme gradient boosting |

---

[TABLE OF CONTENTS]

[LIST OF FIGURES]

[LIST OF TABLES]
