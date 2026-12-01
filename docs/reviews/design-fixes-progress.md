ALL DONE

## Summary for the owner

**What changed (branch `cloud/design-fixes`, not merged):**
- UX-2: patient screens show dates as "20 August 2026" (home "Latest screening", results "Visit on", profile "Date of birth"). The existing `formatDate` is ISO and feeds the forms, so a new `formatDateLong` sits next to it.
- UX-3: chat header subtitle is now "Reviewed answers" (clinicians: "Reviewed reference cards"), may wrap to 2 lines; screen readers still hear the full sentence.
- UX-5: sources show their name only; a tap opens the page. This needed a **new dependency, `url_launcher`** (pubspec.yaml and pubspec.lock changed). Please run `flutter pub get` on Windows and check a source link on the real phone. Content status line, disclaimer and read-aloud are unchanged.

**Numbers (Linux cloud, Flutter 3.35.2):** format clean, analyze 0 issues, 313 tests pass + 1 skipped (baseline before changes: 309 + 1; your 290 is out of date), line coverage 91.4%. Accessibility tests pass.

**Screenshots to retake on Windows:** any docs/report/img/app-*.jpg showing the patient home, results, profile or chat screen (dates, chat header, answer with sources).

**Left undone / not checked:** not run on a real phone or emulator, so the browser opening and the header at 200% text were checked only by widget tests. UX-4 and UX-6 untouched on purpose. Source name is shown in full as the backend gives it (e.g. "NHS: PSA testing"), not shortened to "NHS".

---
# Design fixes progress (UX-2, UX-3, UX-5)

- [x] A. Baseline (Linux cloud, Flutter 3.35.2, Dart 3.9.0): `dart format` 0 changed in 111 files; `flutter analyze` no issues; `flutter test` 309 passed, 1 skipped (owner's Windows run had 290 + 1 skipped; the repo has grown since).
- [x] B. UX-2 readable dates on patient screens: new formatDateLong (the existing formatDate is ISO and used by forms, so it stays) in clinical_formats.dart; used on home "Latest screening", results "Visit on" and profile "Date of birth" -> "20 August 2026". Tests updated + 1 new; 310 pass, 1 skipped.
- [x] C. UX-3 chat header subtitle: now 'Reviewed answers' (clinician: 'Reviewed reference cards'), up to 2 lines, key chat.subtitle; Semantics label keeps the full sentence. Clinician test updated, new test added.
- [x] D. UX-5 sources by name: new _SourceLine in chat_screen.dart; tap opens the page via new url_launcher dependency (lib/shared/web/url_opener.dart, urlOpenerProvider, FakeUrlOpener in tests). Label 'Source: NHS: PSA testing, opens a web page', 48 dp tap target. Content status, disclaimer and read-aloud unchanged. 3 new tests.
- [x] E. Quality: dart format 0 changes (112 files); flutter analyze 0 issues; flutter test --coverage 313 passed, 1 skipped; line coverage 91.4% (4926/5390); accessibility_test.dart passes.
- [x] F. docs/mobile.md updated (results dates, chat header, sources).
- [x] G. Owner summary + ALL DONE
