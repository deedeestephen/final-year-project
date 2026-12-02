# Chapter 2: Literature Review

## 2.1 Introduction

This chapter reviews the knowledge that the project builds on. It starts with the global and Zambian burden of prostate cancer (PCa) and the state of diagnosis in Zambia. It then reviews mobile health (mHealth) in Africa, artificial intelligence (AI) in healthcare, and AI applications in PCa diagnosis for imaging, histopathology and clinical biomarkers. A short section covers chatbots and retrieval-augmented generation. The chapter then presents the theoretical framework and the research gaps that motivated the project.

Most sources are those of the research proposal. Where the project later built something that the literature bears on, the chapter says so, and only where the project documentation confirms it. Chapter 4 gives the details of the build.

## 2.2 Global epidemiology of prostate cancer

GLOBOCAN 2020 recorded 1,414,259 new cases of PCa and 375,304 deaths worldwide. PCa was the second most frequently diagnosed cancer in men and the fifth leading cause of male cancer death (Sung et al., 2021). The U.S. National Cancer Institute reported 268,490 new cases and 34,500 deaths in 2022 (National Cancer Institute, 2022).

Outcomes differ greatly between settings. The five-year survival rate in the United States is about 98%. In many sub-Saharan African countries it is below 50%, mainly because most men present with advanced disease (Rebbeck et al., 2013). Where PCa is found early, survival approaches 99% (Siegel et al., 2023). Late detection, then, accounts for much of the difference.

Age is the strongest risk factor. More than 55% of global PCa deaths occur in men over 66 (National Cancer Institute, 2022). Ancestry is the second. Men of African descent show higher incidence, more aggressive disease and worse survival than other groups (Rebbeck et al., 2013). The causes are not fully understood. They probably combine genetic susceptibility, unequal access to screening and social factors. This matters for AI. A model trained mainly on European or North American patients may perform worse for the patients who most need it (Obermeyer et al., 2019).

## 2.3 Prostate cancer in Zambia

### 2.3.1 Epidemiological profile

The 2020 WHO data give Zambia an incidence of 65.4 and a mortality of 37.6 per 100,000 males per year. These rates are high, and they make PCa the most common cancer and the leading cancer killer among Zambian men (WHO, 2020). Award (2022) reports about 561 deaths a year. Male life expectancy is rising, so more men will reach the ages of highest risk. Unless diagnostic services improve, the burden will grow.

### 2.3.2 The diagnostic pathway and its failures

The pathway begins with DRE and PSA testing in primary or secondary care. Men with abnormal findings are referred for ultrasound-guided biopsy. Multiparametric MRI (mpMRI) and PSMA PET/CT are not available in the Zambian health system (Lombe et al., 2024). Without imaging guidance, biopsy has a lower yield and a higher risk of false-negative results.

Lombe et al. (2024) document further problems.

- The average time from first urology clinic visit to confirmed diagnosis was 83.4 days in 2023.
- Infection after transrectal biopsy affects about 10% of patients, against 1–2% in high-income settings. This reflects limits in sterile technique and local drug-resistant organisms. It may also discourage men from seeking confirmation.
- PCa is sometimes misclassified as benign prostatic hyperplasia (BPH) in outpatient registers. Patients are then managed on the wrong pathway, and national data are distorted.

PSA has its own limits. In the borderline range of 4–10 ng/mL, false-positive rates can reach 75%, which leads to unnecessary biopsies (Djavan et al., 2002). Gleason grading also varies between pathologists, particularly for intermediate-grade disease (Ström et al., 2020). Zambia has few specialist pathologists, so non-specialists often grade biopsies.

The WHO reports that fewer than 10% of Zambian health facilities offer specialised PCa diagnostic services (WHO, 2020). The failures therefore combine. A man with early, curable disease can wait a long time and be misclassified, and he may never reach a specialist.

### 2.3.3 Digital health infrastructure

Zambia has a national electronic health record system, SmartCare Pro. It issues unique patient identifiers that work across connected facilities (Ministry of Health Zambia, 2022). The Digital Health Strategy 2022–2026 sets out a policy commitment to use digital tools for universal health coverage (Ministry of Health Zambia, 2022). These provide a base for interoperable tools. The design in this project uses HL7 FHIR R4 export for that reason. No live connection to SmartCare Pro was made. The prototype sends de-identified bundles to a mock endpoint.

## 2.4 Mobile health in resource-constrained African contexts

### 2.4.1 Evidence of effectiveness

Fiordelli et al. (2013) mapped a decade of mHealth research. Aranda-Jan et al. (2014) reviewed what works and what does not in mHealth projects in Africa. Kaplan (2006) argued that wide use of mobile phones is the key enabling condition for health improvement in developing countries. Mehl and Labrique (2014) discuss prioritising integrated mHealth strategies for universal health coverage. The proposal also notes deployments in Kenya, South Africa and Nigeria for cancer screening, chronic disease monitoring and diagnostic support.

This literature supports the idea that mobile tools can reach people that clinics do not. Aranda-Jan et al. (2014) also stress that the context of use shapes whether a project works, which is why the design below starts from Zambian conditions and not from a general mHealth template.

### 2.4.2 Connectivity and infrastructure

Rural and peri-urban areas often have intermittent or no internet (Aranda-Jan et al., 2014). A tool that needs a constant connection fails in the places it is meant to serve. An offline-first design is the usual answer. Data are saved on the device and sent when a connection returns. The project adopted this approach. The phone application keeps its data in an encrypted local database and sends changes in batches, with keys that let the server apply each change once.

Offline capture does not remove all limits. In the proposal, AI model execution happens on the server. A clinician offline can record data but cannot obtain an AI result until the device synchronises. The proposal names on-device inference as future work.

## 2.5 Artificial intelligence and machine learning in healthcare

### 2.5.1 Foundations

In diagnostics, AI refers to systems that learn patterns from data and apply them to new cases. Machine learning includes supervised, unsupervised and semi-supervised methods. The last is useful where labelled data are scarce and costly (Beam & Kohane, 2018). Deep learning uses multi-layer neural networks. It has become the leading approach for medical images because it learns features directly from the images (LeCun et al., 2015).

### 2.5.2 Architectures relevant to this project

Convolutional neural networks (CNNs) detect local patterns at several scales. This suits medical images, where signs appear at the cell, tissue and organ level together. Three architectures matter here.

- **U-Net.** Ronneberger et al. (2015) proposed an encoder-decoder network with skip connections for biomedical segmentation. It is designed to work with small datasets and is a natural choice for outlining the prostate and suspicious lesions.
- **ResNet-50.** He et al. (2016) introduced residual connections, which let very deep networks train. ResNet-50 offers a balance of capacity and cost for classification.
- **Attention-based multiple-instance learning (MIL).** Ilse et al. (2018) proposed a pooling method that learns which parts of a bag of instances matter most. For whole-slide pathology images, this lets a model learn from a label for the whole slide. Pixel-level annotation is not needed (Campanella et al., 2019).

Transfer learning starts from weights learned on a large dataset and fine-tunes them on a smaller medical dataset. Tajbakhsh et al. (2016) studied when fine-tuning outperforms training from scratch in medical imaging. This helps where local data are few.

### 2.5.3 Challenges in clinical deployment

Several problems separate research performance from clinical use.

- **Overfitting.** Models trained on small datasets can memorise their training data instead of learning general patterns.
- **Variation between sites.** Differences in scanners and acquisition protocols reduce portability (Woznicki et al., 2020).
- **Bias.** Obermeyer et al. (2019) showed that a widely used clinical algorithm underserved Black patients because of how it was trained. Fairness has to be measured, not assumed.
- **Explainability.** Clinicians are slow to trust outputs they cannot inspect. Rudin (2019) argues that, for high-stakes decisions, models should be interpretable by design where possible, and that explanations of black-box models can mislead. The WHO guidance on ethics and governance of AI for health (WHO, 2021) is the main policy reference for these concerns.

The project uses Grad-CAM for image output and Shapley-value methods for the clinical and fusion models. A Grad-CAM heatmap shows where a network looked. It does not show where cancer is. Rudin's point is therefore taken as a caution: the explanations in the prototype are aids to review, not proof that a result is correct.

## 2.6 AI applications in prostate cancer diagnosis

### 2.6.1 MRI-based detection

AI analysis of mpMRI has produced some of the strongest results in this field. Fehr et al. (2015) used texture features from ADC and T2-weighted images to classify Gleason scores, reporting 93% accuracy for peripheral and transition zone lesions. Saha et al. (2021) applied 3D CNNs to T2-weighted, ADC and diffusion-weighted sequences from a dataset of 2,732 patients to detect prostate cancer. Woznicki et al. (2020) reported that adding a radiomics model improved classification AUC from 0.69 for PI-RADS alone to 0.84.

Because mpMRI is not available in Zambia, one could ask whether this work is relevant. The proposal argues that it is, since it describes the gap the system partly fills and the direction of future work as MRI becomes available. The proposal planned to give priority to ultrasound (TRUS) analysis for the near term.

The build took a different course here. It used the public PI-CAI dataset of 1,500 prostate MRI exams from three Dutch hospitals, so the imaging models work on MRI, not on TRUS. This follows from the training data that were available, not from a judgement about Zambian clinical need. The models were not tested on Zambian scans.

### 2.6.2 Histopathology and Gleason grading

Automated Gleason grading is among the most mature AI applications in PCa. Ström et al. (2020) trained a model on digitised biopsies from 1,247 men in a population-based study and reported an AUC of 0.997 for separating benign from malignant cores, with agreement comparable to an international expert panel. Nagpal et al. (2019) developed a deep learning model for Gleason scoring that reached 0.70 accuracy on prostatectomy slides, against 0.61 for pathologists on the same task.

For Zambia, where pathologists are scarce, such tools could offer a second opinion. The proposal chose a patch-based CNN with attention-based MIL (Ilse et al., 2018) because it needs only slide-level labels (Campanella et al., 2019).

The build followed this design. The owner trained a MIL model on the public PANDA slide collection, which comes from Radboud in the Netherlands and Karolinska in Sweden. The model uses an EfficientNet-B0 tile encoder and an ordinal ISUP output. The owner's cross-validation gave an AUC of 0.903 for ISUP grade 2 or higher and a quadratic weighted kappa of 0.802. These figures come from non-Zambian data. The project's own test used synthetic slides, which show only that the model runs.

### 2.6.3 PSA and clinical biomarkers

Neural networks applied to PSA and clinical data can improve on simple PSA thresholds. Djavan et al. (2002) found that, for PSA of 4–10 ng/mL, a neural network gave better specificity and positive predictive value than conventional rules at the same sensitivity. Finne et al. (2000) found that a network could remove 33% of false-positive PSA results at 95% sensitivity. Remzi et al. (2003) built a network to predict the result of a repeat biopsy, with 68% specificity at 95% sensitivity.

In Zambia, fewer false positives would mean fewer unnecessary biopsies and fewer infections. The proposal therefore planned a clinical ANN, and the project built one. Its inputs are age, PSA, PSA density, prostate volume and the highest PI-RADS score. It was trained on the PI-CAI clinical data, not on Zambian records. A second version works without a PI-RADS score, so that a clinic without MRI can still use it. Its cross-validation AUC is 0.870 with PI-RADS and 0.714 without (ADR-015). Both figures are internal and from Dutch data.

### 2.6.4 Ultrasound-guided biopsy support

Transrectal ultrasound (TRUS) is the main biopsy guide in Zambia. Moradi et al. (2009) used machine learning on TRUS images to improve cancer detection. Karimi et al. (2019) developed a deep learning method for segmenting the prostate clinical target volume in ultrasound images. These studies show that AI can work with TRUS despite its lower image quality. The proposal planned TRUS processing as a near-term imaging mode. The prototype does not process ultrasound images. This remains an open item.

### 2.6.5 Fusion of modalities

The proposal combined the outputs of its modules with a gradient-boosted tree model (XGBoost). The reason was that tree models can handle missing inputs, which will often occur where imaging is not available. The project built this fusion layer and trained it on the same public data. Its inputs are the clinical values and the scores of the other models. The test report found a fault in the saved file: training stopped after only 18 trees, so its scores lie in a narrow band and its cut-offs do not fit. The ranking of patients is still good (AUC 0.885 on the training exams). The app shows the score without a cut-off until the file is re-saved (AI model test report, 2026-12-01).

## 2.7 Chatbots and retrieval-augmented generation

Health literacy affects whether men come for screening and finish the diagnostic pathway. Laranjo et al. (2018) reviewed conversational agents in healthcare and found positive results in areas such as information delivery and support for health behaviour.

A language model that answers from its own memory can produce fluent but wrong statements. Retrieval-augmented generation (RAG) reduces that risk. The system first retrieves passages from a knowledge base and then answers from them. Lewis et al. (2020) showed that this improves factual accuracy in knowledge-intensive tasks. In a patient-safety setting, the answer should also be traceable to a source.

The proposal specified retrieval with biomedical sentence embeddings, a vector database and a fine-tuned generative model. The project made three changes, each recorded in a design decision.

- **Retrieval.** Keyword search (BM25) decides whether a question is covered by the knowledge base. A biomedical embedding model, MedCPT (Jin et al., 2023), then orders the matching articles by meaning, and refuses answers that are too far from the question (ADR-013). A general-purpose embedding model was tried first and performed worse than keywords alone. The knowledge base holds 32 passages, so a small vector file replaced a vector database.
- **Writing the answer.** No fine-tuned generative model was built. The system quotes the reviewed passages. Optionally, a Claude model can write the answer from those passages only, but this is off unless the owner supplies a key (ADR-010).
- **Language.** The proposal planned English, Bemba and Nyanja. Only English is available. Content in the two local languages needs translations checked by people.

The knowledge base consists of articles marked as drafts, and it awaits a clinician's review. The chatbot is therefore not yet suitable for use with real patients.

## 2.8 Theoretical framework

Three frameworks informed the project.

**Technology Acceptance Model.** Davis (1989) holds that perceived usefulness and perceived ease of use are the main determinants of whether people adopt a technology. In this project the model guided the design of simple screens, plain-language messages and explanations meant to build clinician trust. The model also implies that adoption must be tested with users. That test was not done (Section 1.6), so no claim about acceptance can be made.

**Health Belief Model.** Becker (1974) identifies perceived susceptibility, severity, benefits and barriers as the determinants of health behaviour. The model helps explain why awareness is not enough. A man who sees diagnosis as risky or hard to reach may not seek it. The proposal planned a chatbot knowledge base covering all four constructs. The current articles cover some themes, such as who is at higher risk and the benefits and downsides of screening. They do not yet cover practical barriers such as cost, distance and fear of biopsy (requirements traceability).

**Design Science Research.** Hevner et al. (2004) describe research that creates a purposeful artefact and also produces knowledge about why it works. This is the paradigm of the project. The artefact is the platform. The design knowledge lies in the architecture, the safeguards and the record of what worked and what did not.

## 2.9 Research gaps

The proposal identified six gaps. Table 2.1 lists each with what the prototype did about it. The six gaps match the proposal's objectives: gaps 1 and 3 relate to objectives 2 and 3, gap 4 to objective 4, gap 5 to objective 5, and gap 6 to objective 1. The prototype responds to the gaps through design and engineering. It does not close them empirically, because that would need Zambian data, clinical partners and ethics approval.

Table 2.1: Research gaps identified in the proposal and the response of the prototype

| No. | Gap (from the proposal) | Response of the prototype | Status |
|---|---|---|---|
| 1 | No integrated multi-modal AI system for PCa (clinical, imaging and histopathology) designed for sub-Saharan Africa. | Five models are integrated through one service with a fusion layer, working with missing inputs. | Built on public data from the Netherlands and Sweden. Not validated for Zambian patients or scanners. |
| 2 | AI models trained on European or North American patients are not validated for Black African patients (Rebbeck et al., 2013; Obermeyer et al., 2019). | The gap is recorded in the reports. A fairness check that flags an AUC gap above 0.05 between groups is built. | Open. No Zambian data were available to run the check. |
| 3 | No patient-facing mHealth platform combining AI support with a multilingual chatbot for PCa in Zambia. | The mobile application and chatbot are built. | English only. Awaits clinician sign-off. Not tested with users. |
| 4 | No published strategy for Zambian data quality problems, such as PCa and BPH misclassification and non-standard imaging. | Not addressed in the build. | Open. It needs access to Zambian records. |
| 5 | No ethics and regulatory framework for AI decision support in Zambia, including NHRA, cyberlaw and device regulation. | Privacy and audit controls are built in, including encryption, de-identification and a tamper-evident audit log. The prototype is labelled as research. | Technical controls only. Formal ethics and regulatory approval were not obtained. |
| 6 | Offline-first architecture for rural facilities not addressed in the PCa AI literature. | Offline-first capture with synchronisation is built and tested. | Built and tested for patient and screening records. AI analysis still needs the server. |

## 2.10 Summary

The literature shows a heavy and growing burden of PCa in Zambia, driven by late diagnosis, limited specialist services and weak diagnostic tools. International studies show that AI can help in each part of the diagnostic pathway: imaging, histopathology and biomarkers. Evidence from Africa supports mHealth, and it points to connectivity as a main obstacle. Studies of bias and explainability warn that a model must be checked on the people it will serve.

What the literature lacks is a single system designed for the Zambian setting that joins these parts. The project built a research prototype to explore that design. Its AI models come from public data from other countries, so what it shows is that the design works as software. It does not show that the design works in Zambian clinics. Chapter 3 turns the review into a requirements analysis and design.
