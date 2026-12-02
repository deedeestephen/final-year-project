# Chapter 1: Introduction

## 1.1 Background

Prostate cancer (PCa) is the most common cancer among Zambian men and the leading cancer killer of men in the country. The 2020 WHO data record 65.4 new cases and 37.6 deaths per 100,000 males each year (WHO, 2020). Award (2022) documents about 561 PCa deaths a year. This is probably an undercount, because national registry data are incomplete.

The gap between incidence and mortality is narrow. In high-income countries, early detection and accessible treatment keep it wide. In Zambia, many men are diagnosed late. Lombe et al. (2024) report an average of 83.4 days between a patient's first urology clinic visit and a confirmed diagnosis in 2023. Fewer than 10% of Zambian health facilities offer any specialised PCa diagnostic service (WHO, 2020). Multiparametric MRI (mpMRI), the international standard for locating tumours before biopsy, is not available in the Zambian health system. Transrectal biopsy is followed by infection in about 10% of cases in Zambian facilities, against 1–2% in high-income settings (Lombe et al., 2024).

The core problem is therefore one of infrastructure and specialist capacity. It is not a lack of diagnostic knowledge. Prostate cancer can be detected early with tools that are well established elsewhere (Siegel et al., 2023). Artificial intelligence (AI) can extend some of those tools to places with few specialists, because a trained model can serve many mobile devices at once (Topol, 2019). Zambia also has a national electronic health record system, SmartCare Pro, and a Digital Health Strategy for 2022–2026 (Ministry of Health Zambia, 2022). These conditions motivated the research proposal that this project follows: an AI-driven mobile health (mHealth) platform for prostate cancer diagnosis support.

This report describes what was built from that proposal. It also states clearly where the build differs from the plan.

## 1.2 Problem statement

The research proposal identified five compounding failures in the diagnostic pathway:

1. **Diagnostic delay.** The average delay was 83.4 days in 2023 (Lombe et al., 2024).
2. **Limited access to specialists.** With fewer than 10% of facilities offering specialised care, most men, especially outside Lusaka, cannot reach specialist evaluation (WHO, 2020).
3. **Entry-point misclassification.** PCa is sometimes recorded as benign prostatic hyperplasia (BPH) in outpatient registers (Lombe et al., 2024).
4. **A diagnostic modality gap.** PSA testing and digital rectal examination (DRE) are used without mpMRI. PSA has high false-positive rates in the borderline range of 4–10 ng/mL (Djavan et al., 2002).
5. **Inter-clinician variability.** Gleason grading differs between pathologists, and specialist pathologists are scarce in Zambia (Ström et al., 2020).

No integrated tool existed that combines mobile data capture that works offline, AI decision support, explanations a clinician can inspect, and patient education, all designed for this setting.

## 1.3 Aim

The aim is to design and build a research prototype of an AI-driven mobile health platform that supports the early diagnosis of prostate cancer within the Zambian healthcare system. The platform joins a mobile application, a multi-modal AI inference service and a patient education chatbot. It is a prototype for research. It is not a medical device, and none of its output is a diagnosis.

The proposal limited its aim to design, architecture and methodology. The project went further and implemented the design as working software. Section 1.6 explains the limits of that implementation.

## 1.4 Objectives

The five objectives are those of the proposal. Table 1.1 repeats each one with a short statement of what was delivered. Chapters 3 to 5 give the evidence.

Table 1.1: Objectives of the study and what the prototype delivered

| No. | Objective (from the proposal) | What was delivered |
|---|---|---|
| 1 | Design a cross-platform mobile application with AES-256 encrypted offline-first capture, TLS 1.3, role-based access control (RBAC) and HL7 FHIR R4 interoperability. | Delivered as a Flutter application, not React Native. Android only is built and tested. FHIR R4 export uses a mock SmartCare Pro endpoint. |
| 2 | Architect a multi-modal AI engine: U-Net, ResNet-50, an ANN for clinical data, a patch-CNN with multiple-instance learning (MIL) for Gleason grading, and an XGBoost fusion layer. | All five models were trained by the owner on public Dutch and Swedish data and are integrated. They are not validated for Zambian patients. |
| 3 | Design an NLP-powered retrieval-augmented chatbot answering in English and Zambian indigenous languages within 2 seconds. | Delivered for English. Bemba and Nyanja are not available. The knowledge base awaits clinician sign-off. |
| 4 | Develop a data collection and training methodology suited to Zambian data. | Not carried out with Zambian data. Public datasets were used instead (Section 1.6). |
| 5 | Formulate an ethics, privacy and compliance framework. | Built into the software. Ethics approval for studies with people has not been obtained. |

## 1.5 Research questions

The proposal posed four research questions. They are kept here unchanged in substance.

1. How can a multi-modal AI inference engine be designed to process heterogeneous PCa data within the infrastructure, data quality and demographic constraints of the Zambian healthcare system?
2. Which data collection, pre-processing and augmentation strategies are most effective for training generalisable models, given the scarcity, misclassification and non-standardisation of local PCa data?
3. How can an offline-capable mHealth architecture deliver AI-augmented diagnostic support in both well-connected urban facilities and rural facilities with intermittent or no connectivity?
4. What ethical, fairness, explainability and regulatory design measures are needed for equitable and trustworthy deployment of AI clinical decision support in Zambia?

Questions 1, 3 and 4 are answered through the design and the working prototype. Question 2 is answered only in part. No Zambian data were available, so the report can discuss the data strategies only for the public data that were used.

## 1.6 Scope and delimitations

**In scope.** The project covers the requirements analysis, architecture, implementation and testing of a six-layer research prototype. It includes a mobile application, an administration website, a backend, an AI service, the databases, and a chatbot built on a reviewed knowledge base.

**Delimitations.** The following limits apply throughout this report.

- **All data are synthetic.** No real patient data were collected or used in the system.
- **Not a medical device.** The system supports a clinician. It does not diagnose.
- **Trained on foreign public data.** The five AI models were trained by the project owner on public datasets: PI-CAI (1,500 prostate MRI exams from three Dutch hospitals) and PANDA (biopsy slides from the Netherlands and Sweden) (ADR-015; AI model test report). The proposal planned training on Zambian data, with Gleason grading developed from local slides. This was not done. The models are not validated for Zambian patients or scanners. The earlier labelled mock models remain only as a test fallback.
- **Reported accuracy is internal.** The figures come from cross-validation on the training datasets. They say nothing about performance in Zambia.
- **Chatbot limits.** The knowledge base is marked as draft and awaits clinician sign-off. Only English is supported.
- **No user acceptance test.** The user acceptance test and the System Usability Scale (SUS) survey were not carried out. They need ethics approval and participants. A kit to run them is ready.
- **Push notifications** are built but switch on only with the owner's own Firebase project.
- **iOS** is not built.
- **Framework change.** Flutter replaced React Native (ADR-001).
- **No deployment.** The prototype ran on a development laptop. It has no cloud deployment, no clinical pilot and no uptime measurement.

## 1.7 Significance

Clinically, a validated version of this approach could shorten the diagnostic pathway and bring structured decision support to facilities without specialists. For the health system, automating analytical sub-tasks could free scarce specialist time for decisions that need human judgement. The aim is to support clinicians, not to replace them.

On policy, the design uses HL7 FHIR R4 export and de-identification so that it could fit with SmartCare Pro and the national digital health strategy (Ministry of Health Zambia, 2022).

Academically, the project documents a worked design for offline-first, explainable, privacy-aware AI decision support in a low-resource setting. It also records honestly the distance between a proposal and a build, which is useful to later students and researchers. No claim of clinical benefit is made.

## 1.8 Definition of key terms

Table 1.2: Key terms used in this report

| Term | Meaning |
|---|---|
| mHealth | Delivery of health services and information through mobile technologies. |
| PSA | Prostate-specific antigen, a blood marker used in screening. |
| mpMRI | Multiparametric magnetic resonance imaging of the prostate. |
| PI-RADS | A standard score from 1 to 5 for the likelihood of significant cancer on MRI. |
| Gleason score, ISUP grade group | Histopathological grading of PCa aggressiveness. |
| CNN | Convolutional neural network, used here for image analysis. |
| MIL | Multiple-instance learning: training from slide-level labels rather than pixel-level annotation. |
| Grad-CAM, SHAP | Methods that show which image regions or input values influenced a model output. |
| RAG | Retrieval-augmented generation: answers grounded in retrieved reviewed text. |
| FHIR R4 | The HL7 standard for exchanging health data. |
| RBAC | Role-based access control. |
| Offline-first | Data are saved on the device first and synchronised when a connection exists. |

## 1.9 Implementation plan

The proposal planned nine phases over twelve months (Figure 1.1). The phases were planning, architecture and design, data collection and preparation, AI model development, mobile application and chatbot development, integration, user acceptance testing, ethical compliance and security audit, and evaluation and writing. The proposal gave months M1 to M12, not calendar dates.

![Figure 1.1: Planned timeline](../report/figures/gantt-planned.png)

The build followed the iterative prototyping model of the proposal. It ran in 19 phases, numbered 0 to 18, which were each closed by a quality gate. The development log records work from 23 September to 1 December 2026, about ten weeks. Figure 1.2 shows the actual timeline, with one diamond per commit.

![Figure 1.2: Actual build timeline](../report/figures/gantt-actual.png)

The two timelines differ in content as well as length. The plan had phases for Zambian data collection and for user acceptance testing. In the build, neither took place. The data phase was replaced by the use of public datasets, and the acceptance test waits for ethics approval. Work on security and compliance ran inside each phase, as the proposal intended, and a full review closed the build. Chapter 5 compares plan and outcome in detail.

## 1.10 Structure of the report

Chapter 2 reviews the literature on prostate cancer epidemiology, the Zambian context, mHealth, AI in healthcare and in prostate cancer diagnosis, and chatbots, and sets out the theoretical framework and research gaps. Chapter 3 presents the system analysis and design: the development method, the requirements, the data and process models, and the architecture. Chapter 4 describes the implementation and testing, including the AI models, the chatbot and the test results. Chapter 5 concludes: it compares the plan with the outcome, assesses each objective, states the limitations and proposes future work.
