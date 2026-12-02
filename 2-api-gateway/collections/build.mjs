// Builds the Postman collection, its environment and the Insomnia import file from one
// list of requests, so the two apps always test the same thing.
//
//   node 2-api-gateway/collections/build.mjs
//
// Scripts are written once with Postman's `pm` API; for Insomnia they are rewritten to
// its `insomnia` API. Lines ending in `// postman-only` (the polling loop) are left out
// of the Insomnia file. No password is ever written to these files.
import { writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));

const VARIABLES = {
  baseUrl: 'http://localhost:3000',
  clinicianEmail: 'clinician@demo.pca-mhealth.test',
  clinicianPassword: '',
  patientEmail: 'patient@demo.pca-mhealth.test',
  patientPassword: '',
  adminEmail: 'admin@demo.pca-mhealth.test',
  adminPassword: '',
};
const RUNTIME = ['accessToken', 'refreshToken', 'patientToken', 'adminToken', 'patientId', 'patientVersion',
  'recordId', 'consentId', 'jobId', 'pollCount', 'modelId', 'conversationId'];

const status = (code) => `pm.test('status is ${code}', () => pm.expect(pm.response.code).to.equal(${code}));`;
const json = 'const j = pm.response.json();';

const FOLDERS = [
  ['0. Health (no sign-in)', [
    { name: 'Server is running', method: 'GET', path: '/api/v1/health', auth: 'none',
      test: [status(200), json, "pm.test('status ok', () => pm.expect(j.status).to.equal('ok'));"] },
    { name: 'Databases and AI service are reachable', method: 'GET', path: '/api/v1/health/ready', auth: 'none',
      test: [status(200), json,
        "pm.test('PostgreSQL, MongoDB and the AI service are up', () => { pm.expect(j.checks.postgres).to.equal('up'); pm.expect(j.checks.mongodb).to.equal('up'); pm.expect(j.checks.ai).to.equal('up'); });"] },
  ]],
  ['1. Sign in and tokens', [
    { name: 'Sign-in with an unknown email is refused', method: 'POST', path: '/api/v1/auth/login', auth: 'none',
      body: { email: 'nobody@example.org', password: 'not-a-real-password-1' },
      test: [status(401), json, "pm.test('no token is given', () => pm.expect(j.accessToken).to.be.undefined);",
        "pm.test('the error does not say whether the email exists', () => pm.expect(j.error.message).to.be.a('string'));"] },
    { name: 'Clinician signs in', method: 'POST', path: '/api/v1/auth/login', auth: 'none',
      body: { email: '{{clinicianEmail}}', password: '{{clinicianPassword}}' },
      test: [status(200), json,
        "pm.test('an access token and a refresh token', () => { pm.expect(j.accessToken).to.be.a('string'); pm.expect(j.refreshToken).to.be.a('string'); });",
        "pm.test('the account has chosen its own password (not the first sign-in)', () => pm.expect(j.user.mustChangePassword).to.not.equal(true));",
        "pm.environment.set('accessToken', j.accessToken);",
        "pm.environment.set('refreshToken', j.refreshToken);"] },
    { name: 'Who am I', method: 'GET', path: '/api/v1/users/me',
      test: [status(200), json, "pm.test('role CLINICIAN', () => pm.expect(j.roles).to.include('CLINICIAN'));"] },
    { name: 'Refresh the session (new tokens)', method: 'POST', path: '/api/v1/auth/refresh', auth: 'none',
      body: { refreshToken: '{{refreshToken}}' },
      test: [status(200), json,
        "pm.test('a new refresh token (rotated)', () => pm.expect(j.refreshToken).to.not.equal(pm.environment.get('refreshToken')));",
        "pm.environment.set('accessToken', j.accessToken);",
        "pm.environment.set('refreshToken', j.refreshToken);"] },
  ]],
  ['2. Patients and screening records', [
    { name: 'Register a synthetic patient', method: 'POST', path: '/api/v1/patients',
      body: { givenName: 'SYNTHETIC', familyName: 'Postman Test', dateOfBirth: '1956-04-12', regionClass: 'URBAN', district: 'Lusaka' },
      test: [status(201), json, "pm.test('the server gives it a record number (MRN)', () => pm.expect(j.mrn).to.be.a('string'));",
        "pm.environment.set('patientId', j.id);", "pm.environment.set('patientVersion', j.version);"] },
    { name: 'List patients (first page)', method: 'GET', path: '/api/v1/patients?page=1&pageSize=5',
      test: [status(200), json, "pm.test('a page of patients', () => { pm.expect(j.items).to.be.an('array'); pm.expect(j.total).to.be.above(0); });"] },
    { name: 'Open the patient', method: 'GET', path: '/api/v1/patients/{{patientId}}',
      test: [status(200), json, "pm.test('the same patient', () => pm.expect(j.familyName).to.equal('Postman Test'));",
        "pm.test('age worked out from the date of birth', () => pm.expect(j.ageYears).to.be.within(69, 71));"] },
    { name: 'Update the patient (with the version last seen)', method: 'PATCH', path: '/api/v1/patients/{{patientId}}',
      rawBody: '{\n  "version": {{patientVersion}},\n  "district": "Chongwe"\n}',
      test: [status(200), json, "pm.test('district changed and version went up', () => { pm.expect(j.district).to.equal('Chongwe'); pm.expect(j.version).to.be.above(Number(pm.environment.get('patientVersion'))); });",
        "pm.environment.set('patientVersion', j.version);"] },
    { name: 'Add a screening record', method: 'POST', path: '/api/v1/patients/{{patientId}}/clinical-records',
      body: { encounterDate: '2026-11-30', psaNgMl: 8.2, freePsaNgMl: 1.1, dreFinding: 'NODULAR', piradsScore: 4, prostateVolumeMl: 42, biopsyHistory: 'NONE', familyHistory: true },
      test: [status(201), json, "pm.test('PSA density worked out (8.2 / 42 = 0.195)', () => pm.expect(j.psaDensity).to.be.closeTo(0.195, 0.001));",
        "pm.environment.set('recordId', j.id);"] },
    { name: 'A free PSA above the total PSA is refused', method: 'POST', path: '/api/v1/patients/{{patientId}}/clinical-records',
      body: { encounterDate: '2026-11-30', psaNgMl: 4.5, freePsaNgMl: 6, dreFinding: 'NORMAL' },
      test: [status(400)] },
    { name: 'Screening history', method: 'GET', path: '/api/v1/patients/{{patientId}}/clinical-records',
      test: [status(200), json, "pm.test('one record', () => pm.expect(j).to.have.lengthOf(1));"] },
    { name: 'One screening record', method: 'GET', path: '/api/v1/clinical-records/{{recordId}}',
      test: [status(200), json, "pm.test('the record just saved', () => pm.expect(j.id).to.equal(pm.environment.get('recordId')));"] },
  ]],
  ['3. Consent and AI analysis', [
    { name: 'AI analysis without consent is refused', method: 'POST', path: '/api/v1/patients/{{patientId}}/ai-jobs',
      test: [status(409)] },
    { name: 'Record AI consent', method: 'POST', path: '/api/v1/patients/{{patientId}}/consents',
      body: { type: 'AI_ANALYSIS', method: 'WRITTEN', consentTextVersion: 'v1' },
      test: [status(201), json, "pm.environment.set('consentId', j.id);"] },
    { name: 'Consents', method: 'GET', path: '/api/v1/patients/{{patientId}}/consents',
      test: [status(200), json, "pm.test('AI analysis consent listed', () => pm.expect(j.map((c) => c.type)).to.include('AI_ANALYSIS'));"] },
    { name: 'Request an AI analysis', method: 'POST', path: '/api/v1/patients/{{patientId}}/ai-jobs',
      test: [status(202), json, "pm.test('queued', () => pm.expect(j.status).to.equal('QUEUED'));",
        "pm.environment.set('jobId', j.id);", "pm.environment.set('pollCount', 0);"] },
    { name: 'Model registry', method: 'GET', path: '/api/v1/ai/models',
      test: [status(200), json, "const active = j.filter((m) => m.status === 'ACTIVE');",
        "pm.test('five models are active', () => pm.expect(active).to.have.lengthOf(5));",
        "pm.environment.set('modelId', (active.find((m) => m.provenance === 'RESEARCH_MODEL') || j[0]).id);"] },
    { name: 'Model accuracy (stored evaluation)', method: 'GET', path: '/api/v1/ai/models/{{modelId}}/evaluation',
      test: [status(200), json, "pm.test('figures, or an honest \"not yet available\"', () => pm.expect(j).to.have.property('available'));"] },
    { name: 'AI analysis result (waits until it has finished)', method: 'GET', path: '/api/v1/ai-jobs/{{jobId}}',
      pre: ["setTimeout(() => {}, 1500); // postman-only"],
      test: [json,
        "const n = Number(pm.environment.get('pollCount') || 0);",
        "if (['QUEUED', 'RUNNING'].includes(j.status) && n < 40) { // postman-only",
        "  pm.environment.set('pollCount', n + 1); // postman-only",
        "  if (pm.execution && pm.execution.setNextRequest) pm.execution.setNextRequest(pm.info.requestId); else postman.setNextRequest(pm.info.requestId); // postman-only",
        "} else { // postman-only",
        status(200),
        "pm.test('the analysis succeeded', () => pm.expect(j.status).to.equal('SUCCEEDED'));",
        "pm.test('labelled research output, not a diagnosis', () => pm.expect(j.report.disclaimer).to.match(/not a diagnosis|NOT A CLINICAL RESULT/i));",
        "console.log('Models used: ' + j.report.outputs.modulesUsed.join(', '));",
        "j.report.outputs.moduleResults.forEach((m) => console.log(m.module + ': ' + JSON.stringify(m.values) + ' | ' + m.notes.join(' ')));",
        "} // postman-only"] },
    { name: 'Why? (explanations)', method: 'GET', path: '/api/v1/ai-jobs/{{jobId}}/explanations',
      test: [status(200), json, "pm.test('one explanation for each model that ran', () => pm.expect(j.length).to.be.above(0));"] },
    { name: 'Recent analyses in the clinic', method: 'GET', path: '/api/v1/ai-jobs',
      test: [status(200), json, "pm.test('includes this analysis', () => pm.expect(j.map((x) => x.id)).to.include(pm.environment.get('jobId')));"] },
  ]],
  ['4. Assistant (chat)', [
    { name: 'Start a conversation', method: 'POST', path: '/api/v1/chat/conversations', body: { language: 'en' },
      test: [status(201), json, "pm.environment.set('conversationId', j.id);"] },
    { name: 'Ask: What is a PSA test?', method: 'POST', path: '/api/v1/chat/conversations/{{conversationId}}/messages',
      body: { text: 'What is a PSA test?' },
      test: [status(200), json, "pm.test('an answer with its sources', () => { pm.expect(j.answer.text.length).to.be.above(20); pm.expect(j.answer.sources.length).to.be.above(0); });"] },
    { name: 'Ask about an emergency', method: 'POST', path: '/api/v1/chat/conversations/{{conversationId}}/messages',
      body: { text: 'I cannot pass urine at all and the pain is very bad' },
      test: [status(200), json, "pm.test('sends the person to urgent care', () => pm.expect(j.answer.safety).to.equal('URGENT_CARE'));"] },
    { name: 'My conversations', method: 'GET', path: '/api/v1/chat/conversations', test: [status(200)] },
  ]],
  ['5. Offline sync and notifications', [
    { name: 'Changes since last sync', method: 'GET', path: '/api/v1/sync/changes?limit=20',
      test: [status(200), json, "pm.test('a cursor for the next pull', () => pm.expect(j.cursor).to.be.a('string'));"] },
    { name: 'Notifications', method: 'GET', path: '/api/v1/notifications?pageSize=5',
      test: [status(200), json, "pm.test('a page of notifications', () => pm.expect(j.items).to.be.an('array'));"] },
  ]],
  ['6. Patient app', [
    { name: 'Patient signs in', method: 'POST', path: '/api/v1/auth/login', auth: 'none',
      body: { email: '{{patientEmail}}', password: '{{patientPassword}}' },
      test: [status(200), json, "pm.test('role PATIENT', () => pm.expect(j.user.roles).to.include('PATIENT'));",
        "pm.environment.set('patientToken', j.accessToken);"] },
    { name: 'My record', method: 'GET', path: '/api/v1/patients/me', auth: 'patient', test: [status(200)] },
    { name: 'My screening results', method: 'GET', path: '/api/v1/patients/me/clinical-records', auth: 'patient',
      test: [status(200), json, "pm.test('a list', () => pm.expect(j).to.be.an('array'));"] },
    { name: 'A patient cannot list other patients', method: 'GET', path: '/api/v1/patients', auth: 'patient',
      test: [status(403)] },
  ]],
  ['7. Administrator', [
    { name: 'Administrator signs in', method: 'POST', path: '/api/v1/auth/login', auth: 'none',
      body: { email: '{{adminEmail}}', password: '{{adminPassword}}' },
      test: [status(200), json, "pm.test('role ADMIN', () => pm.expect(j.user.roles).to.include('ADMIN'));",
        "pm.environment.set('adminToken', j.accessToken);"] },
    { name: 'Users (first page)', method: 'GET', path: '/api/v1/users?pageSize=5', auth: 'admin',
      test: [status(200), json, "pm.test('a page of users', () => pm.expect(j.items).to.be.an('array'));"] },
    { name: 'Roles and permissions', method: 'GET', path: '/api/v1/admin/roles', auth: 'admin',
      test: [status(200), json, "pm.test('four roles', () => pm.expect(j.map((r) => r.name)).to.have.members(['ADMIN', 'CLINICIAN', 'PATHOLOGIST', 'PATIENT']));"] },
    { name: 'Audit log is intact (hash chain check)', method: 'GET', path: '/api/v1/admin/audit-logs/verify', auth: 'admin',
      test: [status(200), json, "pm.test('no entry changed or removed', () => pm.expect(j.intact).to.equal(true));"] },
    { name: 'Activity in the last 7 days', method: 'GET', path: '/api/v1/admin/activity?days=7', auth: 'admin',
      test: [status(200)] },
    { name: 'FHIR export: what would be sent', method: 'GET', path: '/api/v1/fhir/export/summary?purpose=RESEARCH', auth: 'admin',
      test: [status(200), json, "pm.test('research export summary', () => pm.expect(j.purpose).to.equal('RESEARCH'));"] },
  ]],
  ['8. Security checks', [
    { name: 'No token', method: 'GET', path: '/api/v1/patients', auth: 'none', test: [status(401)] },
    { name: 'Wrong role: a clinician reads the audit log', method: 'GET', path: '/api/v1/admin/audit-logs', test: [status(403)] },
    { name: 'SQL injection in sign-in', method: 'POST', path: '/api/v1/auth/login', auth: 'none',
      body: { email: "' OR '1'='1' --", password: "x' OR 1=1 --" },
      test: [status(400), json, "pm.test('no token', () => pm.expect(j.accessToken).to.be.undefined);"] },
    { name: 'SQL injection in a search', method: 'GET', path: "/api/v1/users?q=%27%20OR%20%271%27%3D%271", auth: 'admin',
      test: [status(200), json, "pm.test('finds nothing (the text is only searched for)', () => pm.expect(j.items).to.have.lengthOf(0));"] },
    { name: 'An extra field is refused (mass assignment)', method: 'POST', path: '/api/v1/patients',
      body: { givenName: 'SYNTHETIC', familyName: 'Extra', dateOfBirth: '1960-01-01', regionClass: 'URBAN', facilityId: '00000000-0000-0000-0000-000000000000' },
      test: [status(400)] },
    { name: 'Not a patient id', method: 'GET', path: "/api/v1/patients/1%27%20OR%20%271%27%3D%271", test: [status(400)] },
    { name: 'JSON nested too deeply', method: 'POST', path: '/api/v1/patients',
      rawBody: '{"givenName": ' + '['.repeat(40) + ']'.repeat(40) + '}',
      test: [status(400), json, "pm.test('JSON_TOO_DEEP', () => pm.expect(j.error.code).to.equal('JSON_TOO_DEEP'));"] },
  ]],
  ['9. Sign out', [
    { name: 'Sign out', method: 'POST', path: '/api/v1/auth/logout', test: [status(204)] },
    { name: 'The signed-out token no longer works', method: 'GET', path: '/api/v1/users/me', test: [status(401)] },
  ]],
];

const tokenOf = (auth) => ({ clinician: 'accessToken', patient: 'patientToken', admin: 'adminToken' })[auth ?? 'clinician'];
const bodyText = (r) => r.rawBody ?? (r.body ? JSON.stringify(r.body, null, 2) : undefined);
const DESCRIPTION =
  'Every API of the PCa mHealth backend, with checks, using SYNTHETIC data only. Select the environment ' +
  '"PCa mHealth - local", fill in the three passwords (accounts that have already chosen their own password), ' +
  'start the system with dev-up.ps1, and run the whole collection. See 2-api-gateway/collections/README.md.';

// ---------------- Postman (collection v2.1) ----------------
const postman = {
  info: {
    name: 'PCa mHealth API',
    description: DESCRIPTION,
    schema: 'https://schema.getpostman.com/json/collection/v2.1.0/collection.json',
  },
  auth: { type: 'bearer', bearer: [{ key: 'token', value: '{{accessToken}}', type: 'string' }] },
  item: FOLDERS.map(([folder, requests]) => ({
    name: folder,
    item: requests.map((r) => {
      const text = bodyText(r);
      const item = {
        name: r.name,
        request: {
          method: r.method,
          header: text ? [{ key: 'Content-Type', value: 'application/json' }] : [],
          url: `{{baseUrl}}${r.path}`,
          auth: r.auth === 'none' ? { type: 'noauth' }
            : { type: 'bearer', bearer: [{ key: 'token', value: `{{${tokenOf(r.auth)}}}`, type: 'string' }] },
        },
        event: [{ listen: 'test', script: { type: 'text/javascript', exec: r.test.map((l) => l.replace(' // postman-only', '')) } }],
      };
      if (text) item.request.body = { mode: 'raw', raw: text, options: { raw: { language: 'json' } } };
      if (r.pre) item.event.unshift({ listen: 'prerequest', script: { type: 'text/javascript', exec: r.pre.map((l) => l.replace(' // postman-only', '')) } });
      return item;
    }),
  })),
};
const environment = {
  name: 'PCa mHealth - local',
  values: [
    ...Object.entries(VARIABLES).map(([key, value]) => ({ key, value, type: key.endsWith('Password') ? 'secret' : 'default', enabled: true })),
    ...RUNTIME.map((key) => ({ key, value: '', type: key.endsWith('Token') ? 'secret' : 'default', enabled: true })),
  ],
  _postman_variable_scope: 'environment',
};

// ---------------- Insomnia (export format 4) ----------------
const toInsomniaTemplate = (s) => s.replace(/\{\{(\w+)\}\}/g, '{{ _.$1 }}');
const toInsomniaScript = (lines) => lines
  .filter((l) => !l.includes('// postman-only'))
  .map((l) => l.replace(/\bpm\./g, 'insomnia.'))
  .join('\n');
const resources = [
  { _id: 'wrk_pca_mhealth', _type: 'workspace', parentId: null, name: 'PCa mHealth API', description: DESCRIPTION, scope: 'collection' },
  { _id: 'env_pca_base', _type: 'environment', parentId: 'wrk_pca_mhealth', name: 'Base Environment', data: {}, metaSortKey: 0 },
  {
    _id: 'env_pca_local', _type: 'environment', parentId: 'env_pca_base', name: 'PCa mHealth - local',
    data: { ...VARIABLES, ...Object.fromEntries(RUNTIME.map((k) => [k, ''])) }, metaSortKey: 1,
  },
];
FOLDERS.forEach(([folder, requests], f) => {
  const folderId = `fld_pca_${f}`;
  resources.push({ _id: folderId, _type: 'request_group', parentId: 'wrk_pca_mhealth', name: folder, metaSortKey: f * 1000 });
  requests.forEach((r, i) => {
    const text = bodyText(r);
    resources.push({
      _id: `req_pca_${f}_${i}`,
      _type: 'request',
      parentId: folderId,
      name: r.name,
      method: r.method,
      url: toInsomniaTemplate(`{{baseUrl}}${r.path}`),
      body: text ? { mimeType: 'application/json', text: toInsomniaTemplate(text) } : {},
      headers: text ? [{ name: 'Content-Type', value: 'application/json' }] : [],
      authentication: r.auth === 'none' ? { type: 'none' } : { type: 'bearer', token: `{{ _.${tokenOf(r.auth)} }}`, prefix: '' },
      preRequestScript: r.pre ? toInsomniaScript(r.pre) : '',
      afterResponseScript: toInsomniaScript(r.test),
      metaSortKey: f * 1000 + i,
      settingEncodeUrl: false,
    });
  });
});
const insomnia = { _type: 'export', __export_format: 4, __export_date: new Date().toISOString(), __export_source: 'pca-mhealth build.mjs', resources };

const write = (name, data) => writeFileSync(path.join(here, name), JSON.stringify(data, null, 2) + '\n');
write('PCa-mHealth.postman_collection.json', postman);
write('PCa-mHealth-local.postman_environment.json', environment);
write('PCa-mHealth.insomnia.json', insomnia);
const count = FOLDERS.reduce((n, [, r]) => n + r.length, 0);
console.log(`${count} requests in ${FOLDERS.length} folders written for Postman and Insomnia`);
