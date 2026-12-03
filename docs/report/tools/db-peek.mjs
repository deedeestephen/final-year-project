// MongoDB for the manual's picture (report.ps1 terminals): each collection with
// its document count and whether the server checks its documents, then the
// newest AI report without its patient reference. Read only.
//   node docs/report/tools/db-peek.mjs
// MONGO_URL comes from the project's .env and is never printed.
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const require = createRequire(join(ROOT, '3-application-logic', 'backend', 'package.json'));
const { MongoClient } = require('mongodb');

const env = {};
for (const line of readFileSync(join(ROOT, '.env'), 'utf8').split(/\r?\n/)) {
  const m = line.match(/^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$/);
  if (m) env[m[1]] = m[2].trim().replace(/^(['"])(.*)\1$/, '$2');
}

const client = new MongoClient(env.MONGO_URL, { serverSelectionTimeoutMS: 5000 });
try {
  await client.connect();
  const db = client.db();
  console.log(`Database ${db.databaseName}\n`);
  console.log(`${'Collection'.padEnd(26)}${'Documents'.padStart(10)}  Checked on every write`);
  const infos = (await db.listCollections().toArray()).sort((a, b) => a.name.localeCompare(b.name));
  for (const info of infos) {
    const count = await db.collection(info.name).estimatedDocumentCount();
    const rule = info.options?.validator ? `yes (${info.options.validationLevel ?? 'strict'})` : 'no';
    console.log(`${info.name.padEnd(26)}${String(count).padStart(10)}  ${rule}`);
  }
  const report = await db
    .collection('ai_reports')
    .find({}, { projection: { patientRef: 0, jobId: 0, explanations: 0 } })
    .sort({ createdAt: -1 })
    .limit(1)
    .next();
  if (report) {
    const o = report.outputs ?? {};
    console.log('\nThe newest AI report (ai_reports), without the patient reference:');
    console.log(`  provenance      ${report.provenance}`);
    console.log(`  created         ${report.createdAt?.toISOString?.() ?? report.createdAt}`);
    console.log(`  model versions  ${Object.entries(report.modelVersions ?? {}).map(([k, v]) => `${k}@${v}`).join('\n                  ')}`);
    console.log(`  modules used    ${(o.modulesUsed ?? []).join(', ')}`);
    for (const m of o.moduleResults ?? []) {
      const values = Object.entries(m.values ?? {}).map(([k, v]) => `${k}=${v}`).join(' ');
      console.log(`  ${m.module.padEnd(30)}${m.probability ?? '(no probability)'}  ${values}`.slice(0, 118));
    }
    console.log(`  disclaimer      ${report.disclaimer}`);
  }
} finally {
  await client.close();
}
