import type { RouteAccess } from './access/access-matrix';

/*
 * The API as a plain-text list for testing by hand in Insomnia or Postman
 * (2-api-gateway/api-endpoints.txt). Written with openapi.json by
 * `npm run openapi:export` from the same running app, and checked with it by
 * `npm run openapi:check`, so it never drifts from the code.
 */

interface Schema {
  $ref?: string;
  type?: string;
  format?: string;
  enum?: unknown[];
  example?: unknown;
  default?: unknown;
  description?: string;
  properties?: Record<string, Schema>;
  required?: string[];
  items?: Schema;
  allOf?: Schema[];
  minimum?: number;
}

interface Parameter {
  name: string;
  in: string;
  required?: boolean;
  description?: string;
  schema?: Schema;
}

interface Operation {
  summary?: string;
  description?: string;
  tags?: string[];
  parameters?: Parameter[];
  requestBody?: { content?: Record<string, { schema?: Schema }> };
  responses?: Record<
    string,
    { description?: string; content?: Record<string, { schema?: Schema }> }
  >;
}

/** The parts of an OpenAPI 3.0 document this list reads. */
export interface ApiDocument {
  paths: Record<string, Record<string, unknown>>;
  components?: { schemas?: Record<string, unknown> };
}

const METHODS = ['get', 'post', 'put', 'patch', 'delete'] as const;

/** Areas in the order a tester meets them, with plain titles. */
const AREAS: [tag: string, title: string][] = [
  ['health', 'Health checks (no sign-in)'],
  ['auth', 'Sign-in, tokens and passwords'],
  ['users', 'User accounts'],
  ['patients', 'Patients'],
  ['clinical', 'Screening records and consent'],
  ['imaging', 'MRI, ultrasound and biopsy slides'],
  ['ai', 'AI analysis, explanations and model accuracy'],
  ['chat', 'Chatbot'],
  ['notifications', 'Notifications and push devices'],
  ['sync', 'Offline sync (phone app)'],
  ['fhir', 'FHIR export and SmartCare Pro'],
  ['admin', 'Administration'],
];

const RULE = '-'.repeat(78);

function refName(ref: string): string {
  return ref.slice(ref.lastIndexOf('/') + 1);
}

class Examples {
  constructor(private readonly schemas: Record<string, Schema>) {}

  resolve(s: Schema | undefined): Schema {
    if (!s) return {};
    if (s.$ref) return this.resolve(this.schemas[refName(s.$ref)]);
    if (s.allOf?.length === 1 && s.allOf[0]) {
      return { ...this.resolve(s.allOf[0]), ...s, allOf: undefined };
    }
    return s;
  }

  /** A value a tester can send: the schema's example, else a clear placeholder. */
  value(raw: Schema | undefined, name: string, depth = 0): unknown {
    const s = this.resolve(raw);
    if (s.example !== undefined) return s.example;
    if (s.enum?.length) return s.enum[0];
    if (s.default !== undefined) return s.default;
    if (s.type === 'array') return [this.value(s.items, name, depth + 1)];
    if (s.type === 'object' || s.properties) {
      return depth > 3 ? {} : this.object(s, depth + 1);
    }
    if (s.type === 'number' || s.type === 'integer') return s.minimum ?? 1;
    if (s.type === 'boolean') return false;
    if (s.format === 'date') return '2026-09-20';
    if (s.format === 'date-time') return '2026-09-20T10:00:00.000Z';
    if (s.format === 'uuid') return '00000000-0000-4000-8000-000000000001';
    return `<${name}>`;
  }

  /** Required fields, plus optional ones that come with an example (or every
   *  field when none is required, so the body is never empty). */
  object(s: Schema, depth: number): Record<string, unknown> {
    const out: Record<string, unknown> = {};
    const required = new Set(s.required ?? []);
    for (const [key, prop] of Object.entries(s.properties ?? {})) {
      const p = this.resolve(prop);
      if (required.size === 0 || required.has(key) || p.example !== undefined) {
        out[key] = this.value(prop, key, depth);
      }
    }
    return out;
  }

  /** One line per field: name, type or choices, required or optional, meaning. */
  fields(raw: Schema): string[] {
    const s = this.resolve(raw);
    const required = new Set(s.required ?? []);
    return Object.entries(s.properties ?? {}).map(([key, prop]) => {
      const p = this.resolve(prop);
      const kind = p.enum?.length
        ? p.enum.join(' | ')
        : p.format === 'binary'
          ? 'file'
          : p.$ref
            ? refName(p.$ref)
            : prop.$ref
              ? refName(prop.$ref)
              : (p.type ?? 'object') + (p.format ? ` (${p.format})` : '');
      const text = p.description ? ` - ${p.description}` : '';
      return `${key}: ${kind}, ${required.has(key) ? 'required' : 'optional'}${text}`;
    });
  }
}

function indent(text: string, by: string): string {
  return text
    .split('\n')
    .map((line) => `${by}${line}`)
    .join('\n');
}

function who(route: RouteAccess | undefined): string {
  if (!route) return 'see docs/access-matrix.md';
  if (route.access === 'public') return 'anyone, no token';
  const roles = route.defaultRoles.join(', ');
  if (route.access === 'signed-in') return `any signed-in account (${roles})`;
  return `${roles} (permission ${route.permissions.join(' + ')})`;
}

function describeOperation(
  method: string,
  path: string,
  op: Operation,
  route: RouteAccess | undefined,
  ex: Examples,
): string {
  const lines = [`${method.toUpperCase()} {{baseUrl}}${path}`];
  const about = op.summary ?? op.description;
  if (about) lines.push(`  What: ${about}`);
  lines.push(`  Who: ${who(route)}`);
  const notes = [
    route?.authRateLimited ? 'stricter sign-in rate limit' : '',
    route?.passwordChangePending
      ? 'works before the first password change'
      : '',
  ].filter(Boolean);
  if (notes.length) lines.push(`  Note: ${notes.join('; ')}`);

  const params = op.parameters ?? [];
  for (const where of ['path', 'query'] as const) {
    const list = params.filter((p) => p.in === where);
    if (!list.length) continue;
    lines.push(
      where === 'path' ? '  Path values:' : '  Query (optional unless marked):',
    );
    for (const p of list) {
      const s = ex.resolve(p.schema);
      const choices = s.enum?.length ? ` (${s.enum.join(' | ')})` : '';
      const dflt =
        s.default !== undefined
          ? ` (default ${JSON.stringify(s.default)})`
          : '';
      const mark = where === 'query' && p.required ? ' [required]' : '';
      const text = p.description ? ` - ${p.description}` : '';
      lines.push(`    ${p.name}${mark}${choices}${dflt}${text}`);
    }
  }

  const content = op.requestBody?.content ?? {};
  const json = content['application/json']?.schema;
  const form = content['multipart/form-data']?.schema;
  if (json) {
    const body = JSON.stringify(ex.value(json, 'body'), null, 2);
    lines.push('  Body (JSON):', indent(body, '    '));
    const fields = ex.fields(json);
    if (fields.length) {
      lines.push('  Body fields:', ...fields.map((f) => `    ${f}`));
    }
  } else if (form) {
    lines.push(
      '  Body (form-data: in Postman Body > form-data, in Insomnia Multipart; put the file last):',
      ...ex.fields(form).map((f) => `    ${f}`),
    );
  }

  const successes = Object.entries(op.responses ?? {})
    .filter(([code]) => code.startsWith('2'))
    .sort(([a], [b]) =>
      a === '201' ? -1 : b === '201' ? 1 : a.localeCompare(b),
    );
  for (const [code, res] of successes) {
    const schema = Object.values(res.content ?? {})[0]?.schema;
    const shape = schema?.$ref
      ? refName(schema.$ref)
      : schema?.type === 'array' && schema.items?.$ref
        ? `list of ${refName(schema.items.$ref)}`
        : schema
          ? (schema.type ?? 'JSON')
          : 'no body';
    const note = res.description ? ` (${res.description})` : '';
    lines.push(`  Success: ${code}, ${shape}${note}`);
  }
  return lines.join('\n');
}

/** The whole text file. */
export function toApiList(doc: ApiDocument, routes: RouteAccess[]): string {
  const ex = new Examples(
    (doc.components?.schemas ?? {}) as Record<string, Schema>,
  );
  const byKey = new Map(routes.map((r) => [`${r.method} ${r.path}`, r]));
  const grouped = new Map<string, string[]>();
  let count = 0;
  for (const [path, item] of Object.entries(doc.paths)) {
    for (const method of METHODS) {
      const op = item[method] as Operation | undefined;
      if (!op) continue;
      count += 1;
      const route = byKey.get(
        `${method.toUpperCase()} ${path.replace(/\{(\w+)\}/g, ':$1')}`,
      );
      const tag = op.tags?.[0] ?? 'other';
      const list = grouped.get(tag) ?? [];
      list.push(describeOperation(method, path, op, route, ex));
      grouped.set(tag, list);
    }
  }
  const known = new Set(AREAS.map(([tag]) => tag));
  const areas = [
    ...AREAS,
    ...[...grouped.keys()]
      .filter((tag) => !known.has(tag))
      .map((tag): [string, string] => [tag, tag]),
  ];
  const sections = areas
    .filter(([tag]) => grouped.has(tag))
    .map(([tag, title]) => {
      const heading = `${title} [${tag}]`;
      return [
        heading,
        '~'.repeat(heading.length),
        '',
        grouped.get(tag)!.join('\n\n'),
        '',
      ].join('\n');
    });
  return [...HEADER(count), ...sections, ...FOOTER, ''].join('\n');
}

const HEADER = (count: number): string[] => [
  'PCa mHealth: every API, for testing in Insomnia or Postman',
  '='.repeat(58),
  '',
  'Generated from the code by `npm run openapi:export` (3-application-logic/backend),',
  'together with 2-api-gateway/openapi/openapi.json. Do not edit by hand: the quality',
  'gate fails when this file is out of date.',
  '',
  'Use synthetic (made-up) patients only. AI results are research output, not a',
  'diagnosis.',
  '',
  RULE,
  '1. BEFORE YOU START',
  RULE,
  '',
  '- Start the system (6-infrastructure/scripts/dev-up.ps1). The backend answers on',
  '  http://localhost:3000 and the AI service on http://127.0.0.1:8000.',
  '- Quickest: import every request at once instead of typing them.',
  '    Postman:  Import > Files > 2-api-gateway/openapi/openapi.json, or Import > Link',
  '              http://localhost:3000/api/docs/openapi.json while the backend runs.',
  '    Insomnia: Import > From File (the same file) or From URL (the same link).',
  '  A page to try requests in the browser: http://localhost:3000/api/docs',
  '  (development only).',
  '- Make an environment with three variables:',
  '    baseUrl = http://localhost:3000    accessToken = (empty)    refreshToken = (empty)',
  '- Headers: Content-Type: application/json for JSON bodies. File uploads use',
  '  form-data (the tool sets the header itself). Do not send "X-Client: web": with it',
  '  the refresh token goes into a browser cookie instead of the answer.',
  '- Errors always look like: { "error": { "status", "code", "message", "details",',
  '  "requestId" } }. 401 = no or expired token; 403 = this role may not do it;',
  '  429 = too many requests (wait a minute).',
  '',
  RULE,
  '2. SIGN IN AND USE THE TOKEN',
  RULE,
  '',
  'POST {{baseUrl}}/api/v1/auth/login',
  '  Body (JSON):',
  '    {',
  '      "email": "clinician@demo.pca-mhealth.test",',
  '      "password": "<the value of SEED_DEMO_PASSWORD in your .env>"',
  '    }',
  '  The answer holds "accessToken" and "refreshToken". In every other request,',
  '  open Auth, choose Bearer Token and enter {{accessToken}}.',
  "  Postman: to save the token by itself, put this in the login request's",
  '  Scripts > Post-response (Tests in older versions):',
  '    pm.environment.set("accessToken", pm.response.json().accessToken);',
  '    pm.environment.set("refreshToken", pm.response.json().refreshToken);',
  '  Insomnia: in Bearer Token, use Response > Body Attribute on the login request',
  '  with the path $.accessToken.',
  '',
  'The access token lasts 15 minutes by default ("expiresIn" in the answer gives the',
  'seconds; ACCESS_TOKEN_TTL_SEC changes it). Then:',
  '  POST {{baseUrl}}/api/v1/auth/refresh  with  { "refreshToken": "{{refreshToken}}" }',
  '',
  'Demo accounts (synthetic, made by `npm run db:seed`), all with the password in',
  'SEED_DEMO_PASSWORD in .env:',
  '  admin@demo.pca-mhealth.test        ADMIN',
  '  clinician@demo.pca-mhealth.test    CLINICIAN',
  '  pathologist@demo.pca-mhealth.test  PATHOLOGIST',
  '  patient@demo.pca-mhealth.test      PATIENT',
  'Under "Who" each request lists the roles that may call it (with the default',
  'permissions; an administrator can change them). Replace {id} and other {values}',
  'in a path with a real id from an earlier answer.',
  '',
  RULE,
  `3. THE BACKEND API: ${count} requests`,
  RULE,
  '',
];

const FOOTER: string[] = [
  RULE,
  '4. THE AI SERVICE (normally called only by the backend)',
  RULE,
  '',
  'You can test it directly. Base address: http://127.0.0.1:8000. Every request',
  'except /v1/health needs the header',
  '  Authorization: Bearer <the value of AI_SERVICE_TOKEN in your .env>',
  'Its own page to try requests: http://127.0.0.1:8000/docs (import',
  'http://127.0.0.1:8000/openapi.json into Postman or Insomnia the same way).',
  '',
  'GET http://127.0.0.1:8000/v1/health',
  '  Who: anyone. Shows "mode": "research-model" when the trained models are used.',
  '',
  'GET http://127.0.0.1:8000/v1/models',
  '  The models and versions in use.',
  '',
  'POST http://127.0.0.1:8000/v1/infer',
  '  Clinical values only (Models 3 and 5; answers at once):',
  '    {',
  '      "jobId": "00000000-0000-4000-8000-000000000001",',
  '      "patientRef": "p_test_01",',
  '      "inputs": {',
  '        "clinical": { "ageYears": 62, "psaNgMl": 5.5, "prostateVolumeMl": 40 }',
  '      }',
  '    }',
  '  Add "piradsScore": 4 to clinical to use the ANN with PI-RADS too.',
  '  With MRI volumes or slides (Models 1, 2 and 4) send form-data instead:',
  '    request: the JSON above as text, with inputs.imaging =',
  '      [ { "storageKey": "imaging-deid/t2w.mha", "modality": "MRI", "sequence": "T2W" },',
  '        ... "ADC" ..., ... "DWI_HBV" ... ]',
  '      and/or inputs.histopathology = [ { "storageKey": "slides-deid/a.tiff", "stain": "H&E" } ]',
  '    then one file field per file, named exactly as its storageKey',
  '    (for example a field called imaging-deid/t2w.mha holding the T2W .mha file).',
  '  An MRI exam takes about 1 minute and each slide about 45 seconds: set the',
  "  tool's request timeout to 5 minutes.",
  '',
  'POST http://127.0.0.1:8000/v1/chat/answer',
  '    { "question": "What is a PSA test?", "audience": "patient", "language": "en" }',
  '  audience: patient | clinician. Answers come from reviewed passages.',
  '',
  RULE,
  '5. OUTSIDE SERVICES THE PROJECT CALLS (not for testing by hand)',
  RULE,
  '',
  'These need secret keys from .env and some cost money, so test them only through',
  'the app.',
  '- Anthropic Claude Messages API, https://api.anthropic.com/v1/messages: the AI',
  '  service words chatbot answers from the reviewed passages when',
  '  ANTHROPIC_API_KEY is set. Paid per use.',
  '- Firebase Cloud Messaging HTTP v1, https://fcm.googleapis.com (signed in through',
  '  https://oauth2.googleapis.com/token): push notifications to phones; needs',
  '  FCM_SERVICE_ACCOUNT_FILE.',
  '- SmartCare Pro FHIR R4 at SMARTCARE_FHIR_URL: the national-EHR export. For',
  '  testing, run the stand-in with `npm run smartcare:mock` in the backend.',
];
