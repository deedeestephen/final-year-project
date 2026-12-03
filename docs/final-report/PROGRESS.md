ALL DONE

# Report draft: summary for the student (written 2 December 2026, updated at the second sync)

**Last synced with main:** `52188d2` (3 Dec: operations manual and figures redone; Figures 3.40 to 3.42 and 4.25 to 4.47 added to chapters 3 and 4 as a new 'Evidence added in December 2026' section; Figure 3.3 text updated, because the diagram now shows the trained models; known `10614 exams` display fault noted in 4.4). Previously `8aa2504` (2 Dec evening: rush test of 1,000 sign-ins and the thread-pool fix added to section 4.3.3, backend unit tests 356 in Table 4.3, survey and Postman collections added to the conclusion. Previously `08183a0`: 2 Dec: 61 attack probes, `JSON_TOO_DEEP` fix, load test repeated; added to sections 4.3.2 to 4.3.4, NFR-05 and the conclusion. Previously `14b7e3e`) (branch started from it; no earlier draft existed on origin, so the whole draft was written in one run from the repository docs and the proposal).

## What was done
The report draft is in this folder: `00-front-matter.md` to `06-references.md`, built into `PCa-mHealth-final-report-draft.docx` with `python docs/final-report/build_report.py` (see the count in the last run below). Facts follow the latest `main`: ADR-013 (MedCPT chooses the article, keywords the section), ADR-015 (trained research models), the 2 October review fixes, and the latest recorded test counts. Figure numbers and captions follow `docs/report-figures.md`.

## Word count (prose only, without tables, captions and figure lines)
Ch 1: ~1,400 · Ch 2: ~2,860 · Ch 3: ~4,340 · Ch 4: ~6,140 · Ch 5: ~1,830 · Total chapters 1 to 5: ~16,550 (3 Dec count, prose without tables, captions and figure lines). The extra ~800 words are the new December evidence section in chapter 4; chapter 4 is the first place to cut if the length limit is tight.

## Placeholders you must fill
[STUDENT NAME], [STUDENT NUMBER], [SUPERVISOR], [SUBMISSION DATE], [DECLARATION - student to sign], [ACKNOWLEDGEMENTS - student to write], and `[PLACEHOLDER: UAT results]` in section 4.3.6 (the user acceptance test and SUS were not carried out; ethics approval is needed). The contents and lists of figures and tables are fields to update in Word.

## References still marked [CHECK] (13)
I could not verify any online (the network blocked DOI and publisher sites), so none was changed: Award (2022); Becker (1974, page range); Brooke (1996); Chen-type DOI/venue problems were removed with the uncited entries; Finne (2000) and Remzi (2003) (DOI prefix); Ilse (2018); Jin (2023, MedCPT: details from memory, must be verified); Karimi (2019); Lombe (2024); National Cancer Institute (2022); Nielsen and Landauer (1993: title and pages from memory); WHO (2020, access date). Brooke and Nielsen and Landauer are not in the proposal. Please verify every one against the source.
Removed as uncited (still in the proposal): Anderson 2010, Chen 2019, Kingma 2015, Litjens 2017, McDowell 2024, Turkbey 2019 (the repo only says "Turkbey 2019"). Nagpal et al. (2019) was added back from the proposal. The Data Protection Act (2021), PI-CAI, PANDA and XGBoost are mentioned without reference entries; add entries if your school requires them.

## Things in the sources that looked contradictory
1. **Mocks versus trained models.** The task brief and `report-figures.md`, the integration guide and the DFD caption (Figure 3.3) still call the AI models mocks. ADR-015 and `ai-model-test-report.md` (1 December) show five trained research models (owner-trained on public Dutch/Swedish data, not validated for Zambia); mocks remain only for tests. The report says the latter. Figure captions for 3.11 and 4.12 to 4.14 may need updating on main.
2. **Test counts.** The brief gave the 2 to 3 October counts; the development log has later ones (backend 343 unit, 611 database tests, AI 147, phone 310). Table 4.3 shows both. Operations manual section 12 is older still. No admin-website count after October is recorded (82 used).
3. **Route count:** 66 (security review), 75 (2 Oct review), 73 (manual 5.3), from different dates.
4. **ADR-015 status line** says Model 4 was not trained; later text says it was installed and tested.
5. **Model 5:** the fixed (183 trees) file is tested on the owner's table but no entry shows it installed; scores stay squeezed and no cut-off is shown.
6. **Lockout:** `security.md` says sign-in never reveals whether an account exists, but review item L-2 shows lockout answers 423.
7. Proposal planned React Native, Zambian training data and TRUS ultrasound; the build used Flutter, public MRI/slide data and no ultrasound. The report states this.
8. Section 1.9 dates (23 September to 1 December 2026) come from the log; the proposal Gantt has only M1 to M12.

## Not done this run
- Item C (verify references online): blocked by the network.
- Item A: figure captions were taken from `report-figures.md`; Figures 4.3 to 4.24 have only bare numbers there, so their captions are plain "Figure 4.x".
- Item D: tightening done by writing to length; no second pass.
- Item E: only a script check (figures and tables mentioned exist; no duplicates). British English, abbreviations (33 listed in front matter, not checked against use) and "no claim without a source" were not reviewed line by line. The student should read the whole draft.
- Citation check (B) was by script; Jin et al. (2023) and the two usability references were added to the list from repo mentions.

9. **Admin website tests:** the operations manual (12.1) says 81 (1 October); the development log and Table 4.3 say 82.
10. **Report accuracy line:** development log of 3 Dec says the slide model's line reads 'on 10614 exams'; the report states this as a known, unfixed fault.
11. **Figure captions:** `report-figures.md` still labels the Section 4.4 code pictures 4.1 to 4.24 with bare numbers; captions for 4.12 to 4.14 therefore stay plain.

## Run of 3 December 2026 (third sync)
- Item A redone: merged `52188d2`; added the new figures and text. Word file rebuilt and read back: 91 headings, 110 figures, 18 tables.
- Items C (network blocked earlier; not retried successfully) and the other items stand as before.
