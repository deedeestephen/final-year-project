# Design fixes progress (UX-2, UX-3, UX-5)

- [x] A. Baseline (Linux cloud, Flutter 3.35.2, Dart 3.9.0): `dart format` 0 changed in 111 files; `flutter analyze` no issues; `flutter test` 309 passed, 1 skipped (owner's Windows run had 290 + 1 skipped; the repo has grown since).
- [x] B. UX-2 readable dates on patient screens: new formatDateLong (the existing formatDate is ISO and used by forms, so it stays) in clinical_formats.dart; used on home "Latest screening", results "Visit on" and profile "Date of birth" -> "20 August 2026". Tests updated + 1 new; 310 pass, 1 skipped.
- [ ] C. UX-3 chat header subtitle
- [ ] D. UX-5 sources by name
- [ ] E. Quality run
- [ ] F. Docs (docs/mobile.md)
- [ ] G. Owner summary + ALL DONE
