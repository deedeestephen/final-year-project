# Postman and Insomnia collections

Ready-made requests for every part of the PCa mHealth API, in the order a real session uses them, each with checks (tests) on the answer. Synthetic data only: the collection registers a made-up patient called *SYNTHETIC Postman Test*.

| File | Open it in |
|---|---|
| `PCa-mHealth.postman_collection.json` | Postman (the requests and their tests) |
| `PCa-mHealth-local.postman_environment.json` | Postman (the address, the accounts, and the values the run saves) |
| `PCa-mHealth.insomnia.json` | Insomnia (requests, tests and environment in one file) |
| `build.mjs` | Makes the three files above from one list: `node 2-api-gateway/collections/build.mjs` |

For a single request with every field explained, see [../api-endpoints.txt](../api-endpoints.txt). For all 75 requests without checks, import [../openapi/openapi.json](../openapi/openapi.json).

## What the run does (48 requests, 10 folders)

0. **Health:** the server and its databases and AI service are up.
1. **Sign in:** an unknown email is refused; the clinician signs in; *who am I*; the session is refreshed with new tokens.
2. **Patients:** register a patient; list; open; update it with the version last seen; add a screening record (PSA density is worked out); a free PSA above the total is refused; history.
3. **Consent and AI:**
   - an analysis without consent is refused (409);
   - consent is recorded and an analysis is requested;
   - the model list and the stored accuracy figures are read;
   - the result is fetched. In Postman, this request repeats itself until the analysis has finished, and writes what the models said to the console;
   - the explanations are read.
4. **Assistant:** a question answered with its sources; an emergency sent to urgent care.
5. **Sync and notifications.**
6. **Patient app:** the patient signs in and reads their own record; listing other patients is refused (403).
7. **Administrator:** users, roles, the audit chain check (intact), activity, and a FHIR export summary.
8. **Security checks:** no token (401), wrong role (403), SQL injection in sign-in and search, an extra field, a bad id, and JSON nested too deeply. All are refused or harmless.
9. **Sign out:** the signed-out token no longer works.

## Before you run it

1. Start the system: `6-infrastructure\scripts\dev-up.ps1`.
2. The three accounts must have **chosen their own password** already. Demo accounts ask for a new password at their first sign-in, and the API refuses most requests until they do. Either:
   - sign in once to each demo account in the app (clinician, patient) and on the admin website, and choose a password; or
   - make throwaway accounts: in `3-application-logic\backend`, run `npm run e2e:user`, then `npm run e2e:user -- --role patient`, then `npm run e2e:user -- --role admin`. Each prints an email and a password.
3. Never save real passwords in these files or commit them. In Postman they stay in your local environment; in Insomnia, in your local environment.

## Postman

1. **Import:** drag the two Postman files into Postman (or **Import**, then choose both files).
2. **Environment:** at the top right, choose **PCa mHealth - local**. Open it and fill in `clinicianPassword`, `patientPassword` and `adminPassword` (and the emails, if you use throwaway accounts). Click **Save**.
3. **Run:** right-click the collection **PCa mHealth API**, choose **Run collection**, then **Run PCa mHealth API**. You should see 48 requests and 86 passed tests. Click **AI analysis result** to see what the models said. To try one request, open it and click **Send**; the **Test Results** tab shows its checks.

From the command line, the same run uses Newman, Postman's runner:

```
npx newman run PCa-mHealth.postman_collection.json -e PCa-mHealth-local.postman_environment.json --env-var clinicianPassword=... --env-var patientPassword=... --env-var adminPassword=...
```

## Insomnia

1. **Import:** **Import**, then **From File**, choose `PCa-mHealth.insomnia.json`, then **Scan** and **Import**. A collection called **PCa mHealth API** appears.
2. **Environment:** open **Base Environment**, choose the sub-environment **PCa mHealth - local**, and fill in the three passwords.
3. **Run:** open the collection, click **Run** (the Collection Runner), keep every request ticked, and run. The **Tests** tab of each request shows its checks.

Insomnia has no automatic repeat, so the AI result request asks once. If it still says `QUEUED` or `RUNNING`, wait a few seconds and send it again; a clinical-values analysis usually takes 1 to 3 seconds.
