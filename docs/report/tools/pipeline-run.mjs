// One AI analysis through the running backend, step by step, for the manual's
// "backend pipeline" picture (report.ps1 terminals). Synthetic data only.
//
// It makes a throwaway synthetic clinician (npm run e2e:user), registers a
// synthetic patient, adds a screening record, shows that an analysis is refused
// without consent, records consent, asks for the analysis, follows the job until
// it has finished, and reads the report and its explanations. Tokens and the
// password are never printed.
//   node docs/report/tools/pipeline-run.mjs        (dev-up.ps1 must be running)
import { execSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const API = (process.env.API_URL ?? 'http://localhost:3000') + '/api/v1';

const account = JSON.parse(
  execSync('npm run --silent e2e:user', {
    cwd: join(ROOT, '3-application-logic', 'backend'),
    encoding: 'utf8',
  })
    .trim()
    .split('\n')
    .pop(),
);

let token = '';
let step = 0;

async function call(method, path, body) {
  const started = performance.now();
  const res = await fetch(API + path, {
    method,
    headers: {
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(body ? { 'Content-Type': 'application/json' } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await res.text();
  return {
    status: res.status,
    ms: Math.round(performance.now() - started),
    json: text ? JSON.parse(text) : null,
  };
}

const COLUMNS = [2, 2, 5, 33, 5, 8, 2];
const INDENT = ' '.repeat(COLUMNS.reduce((a, b) => a + b, 0));

function row(n, method, path, status, time, what) {
  return `${String(n).padStart(2)}  ${method.padEnd(5)}${path.padEnd(33)}${String(status).padEnd(5)}${time.padStart(8)}  ${what}`;
}

function show(method, path, r, what, more = []) {
  step += 1;
  console.log(row(step, method, path, r.status, r.ms === undefined ? '' : `${r.ms} ms`, what));
  for (const line of more) console.log(INDENT + line);
}

const seconds = (a, b) => ((new Date(b) - new Date(a)) / 1000).toFixed(2);

console.log('Synthetic data; a throwaway clinician account made for this run.');
console.log('Every path starts with /api/v1. Tokens and the password are not shown.\n');
console.log(row('#', 'Call', '', 'Code', 'Time', 'What happened'));

let r = await call('GET', '/health/ready');
show('GET', '/health/ready', r, Object.entries(r.json.checks).map(([k, v]) => `${k} ${v}`).join(', '));

r = await call('POST', '/auth/login', { email: account.email, password: account.password });
token = r.json.accessToken;
show('POST', '/auth/login', r, `signed in as ${r.json.user.roles.join(', ')}; a 15-minute token`);

r = await call('POST', '/patients', {
  givenName: 'SYNTHETIC', familyName: 'Pipeline Example', dateOfBirth: '1956-04-12',
  regionClass: 'URBAN', district: 'Lusaka',
});
const patient = r.json;
show('POST', '/patients', r, `${patient.mrn} registered (name stored encrypted)`);

r = await call('POST', `/patients/${patient.id}/clinical-records`, {
  encounterDate: '2026-12-02', psaNgMl: 8.2, freePsaNgMl: 1.1, dreFinding: 'NODULAR',
  piradsScore: 4, prostateVolumeMl: 42,
});
show('POST', '/patients/{id}/clinical-records', r, `PSA 8.2, PI-RADS 4; PSA density ${r.json.psaDensity}`);

r = await call('POST', `/patients/${patient.id}/ai-jobs`);
show('POST', '/patients/{id}/ai-jobs', r, `refused: ${r.json.error?.code ?? r.json.code}`);

r = await call('POST', `/patients/${patient.id}/consents`, {
  type: 'AI_ANALYSIS', method: 'WRITTEN', consentTextVersion: 'v1',
});
show('POST', '/patients/{id}/consents', r, `consent ${r.json.type} (${r.json.method})`);

r = await call('POST', `/patients/${patient.id}/ai-jobs`);
const job = r.json;
show('POST', '/patients/{id}/ai-jobs', r, `${job.status}: waits in PostgreSQL (ai_jobs)`);

let polls = 0;
const seen = [job.status];
const pollStarted = performance.now();
let done;
for (;;) {
  polls += 1;
  done = await call('GET', `/ai-jobs/${job.id}`);
  if (seen.at(-1) !== done.json.status) seen.push(done.json.status);
  if (!['QUEUED', 'RUNNING'].includes(done.json.status) || polls > 600) break;
  await new Promise((resolve) => setTimeout(resolve, 250));
}
const j = done.json;
show('GET', `/ai-jobs/{id} (${polls} ${polls === 1 ? 'time' : 'times'})`,
  { status: done.status, ms: Math.round(performance.now() - pollStarted) }, seen.join(' -> '), [
    `server: ${seconds(j.createdAt, j.startedAt)} s queued, ${seconds(j.startedAt, j.finishedAt)} s to run and store`,
    'the report is in MongoDB (ai_reports)',
  ]);

const report = j.report;
const out = report.outputs;
const noMri = (e) => (e.testSet.includes('without MRI') ? ' (without MRI)' : '');
show('', '  the report in that answer', { status: '' }, `${report.provenance}`, [
  ...out.moduleResults.map((m) =>
    `${m.module}: ${m.probability === null ? m.notes[0].split('. ').slice(0, 2).join('. ') : `score ${m.probability}`}`),
  `${out.modulesSkipped.length} models not used, each with its reason`,
  ...(report.evaluations ?? []).map((e) => `accuracy: ${e.module} AUC ${e.auc}${noMri(e)}`),
]);

r = await call('GET', `/ai-jobs/${job.id}/explanations`);
show('GET', '/ai-jobs/{id}/explanations', r, r.json.map((e) => `${e.kind} for ${e.module}`).join(', '));

r = await call('POST', '/auth/logout');
show('POST', '/auth/logout', r, 'signed out; the token no longer works');
