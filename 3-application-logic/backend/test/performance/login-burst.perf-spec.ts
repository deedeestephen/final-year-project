import { randomUUID } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { PrismaClient } from '@prisma/client';
import { repoRoot } from '../../src/config/repo-root';
import { PasswordHasher } from '../../src/services/auth/password';
import {
  TEST_PASSWORD,
  createFacility,
  createUser,
  ensureSeeded,
} from '../db/helpers';
import {
  removeRunFolder,
  startLiveStack,
  type LiveStack,
} from '../workflows/live-stack';
import { inBatches, stats, timed, type Sample } from './load';

/*
 * A sign-in rush during an AI analysis, on the real system (the built backend
 * in production mode, the AI service with the owner's trained models when they
 * are installed, PostgreSQL and MongoDB in a fresh test database). Synthetic
 * data only. It is skipped unless PERF_BURST=1, so `npm run perf` is unchanged.
 *
 *   PowerShell:  $env:PERF_BURST='1'; npx jest --config ./test/jest-perf.json login-burst
 *
 *   PERF_BURST_USERS     how many clinicians sign in at the same moment (1000)
 *   PERF_BURST_MRI_DIR   optional: a folder with t2w.mha, adc.mha and hbv.mha
 *   PERF_BURST_SLIDE     optional: an H&E slide (.tiff); with the MRI folder, a
 *                        second analysis then runs every model
 *
 * Every sign-in is sent at once (no batching), then each new session opens
 * the app (GET /users/me). The analyses are asked for at the same moment, and
 * the readiness check is timed every half second. Results go to var/perf/.
 * The run fails only on wrong answers: a failed sign-in or request, or an
 * analysis that does not succeed. Speed is reported, not asserted.
 */

const RUN = process.env.PERF_BURST === '1';
const USERS = Number(process.env.PERF_BURST_USERS ?? 1000);
const MRI_DIR = process.env.PERF_BURST_MRI_DIR;
const SLIDE = process.env.PERF_BURST_SLIDE;
const AI_WAIT_MS = 10 * 60_000;

const prisma = new PrismaClient();
let stack: LiveStack;

interface JobBody {
  id: string;
  status: string;
  createdAt?: string;
  startedAt?: string | null;
  finishedAt?: string | null;
  report?: unknown;
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

(RUN ? describe : describe.skip)('a sign-in rush during an AI analysis', () => {
  const results: Record<string, unknown> = {};
  const url = (p: string) => `${stack.baseUrl}/api/v1${p}`;
  const headers = (token: string) => ({
    Authorization: `Bearer ${token}`,
    'Content-Type': 'application/json',
    'X-Client': 'mobile',
  });
  const emails: string[] = [];
  const analyses: { label: string; patientId: string }[] = [];
  let lead = '';

  const signIn = async (email: string): Promise<string> => {
    const res = await timed(url('/auth/login'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Client': 'mobile' },
      body: JSON.stringify({ email, password: TEST_PASSWORD }),
    });
    expect(res.status).toBe(200);
    return (res.body as { accessToken: string }).accessToken;
  };

  const post = async (p: string, body: unknown): Promise<string> => {
    const res = await timed(url(p), {
      method: 'POST',
      headers: headers(lead),
      body: JSON.stringify(body),
    });
    expect(res.status).toBe(201);
    return (res.body as { id: string }).id;
  };

  /** A synthetic patient with one screening record and AI consent. */
  const newPatient = async (
    name: string,
    dateOfBirth: string,
    record: Record<string, unknown>,
  ): Promise<string> => {
    const id = await post('/patients', {
      givenName: 'SYNTHETIC',
      familyName: name,
      dateOfBirth,
      regionClass: 'URBAN',
    });
    await post(`/patients/${id}/clinical-records`, {
      encounterDate: '2026-11-30',
      ...record,
    });
    await post(`/patients/${id}/consents`, {
      type: 'AI_ANALYSIS',
      method: 'WRITTEN',
      consentTextVersion: 'v1',
    });
    return id;
  };

  const upload = async (
    token: string,
    p: string,
    fields: Record<string, string>,
    file: string,
  ): Promise<number> => {
    const form = new FormData();
    for (const [k, v] of Object.entries(fields)) form.append(k, v);
    form.append('file', new Blob([readFileSync(file)]), path.basename(file));
    const res = await fetch(url(p), {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: form,
    });
    await res.text();
    return res.status;
  };

  beforeAll(async () => {
    await ensureSeeded(prisma);
    stack = await startLiveStack(
      {
        LOG_LEVEL: 'info',
        // Every sign-in comes from this one computer's address, so the
        // per-address limits (meant for many phones) are lifted for the run.
        RATE_LIMIT_MAX: '100000000',
        AUTH_RATE_LIMIT_MAX: '100000',
      },
      { aiModels: 'auto' },
    );
    const health = (await (await fetch(`${stack.aiUrl}/v1/health`)).json()) as {
      mode: string;
    };
    results.startup = stack.timings;
    results.aiMode = health.mode;

    const facility = await createFacility(prisma, 'BURST');
    const leadUser = await createUser(prisma, 'CLINICIAN', facility);
    const pathologistUser = await createUser(prisma, 'PATHOLOGIST', facility);
    lead = await signIn(leadUser.email);
    const pathologist = await signIn(pathologistUser.email);

    // The clinicians who rush in: one password hash, made once.
    const hash = await new PasswordHasher().hash(TEST_PASSWORD);
    const role = await prisma.role.findUniqueOrThrow({
      where: { name: 'CLINICIAN' },
    });
    const tag = randomUUID().slice(0, 6);
    await inBatches(
      Array.from({ length: USERS }, (_, i) => i),
      25,
      async (i) => {
        const email = `burst-${tag}-${i}@example.test`;
        await prisma.user.create({
          data: {
            email,
            displayName: `SYNTHETIC Burst ${i}`,
            passwordHash: hash,
            facilityId: facility,
            isSynthetic: true,
            roles: { create: { roleId: role.id } },
          },
        });
        emails[i] = email;
      },
    );

    analyses.push({
      label:
        'Clinical values: age 70, PSA 8.2 ng/mL, free PSA 1.1, PI-RADS 4, prostate 42 mL, DRE nodular',
      patientId: await newPatient('Rush A', '1956-04-12', {
        psaNgMl: 8.2,
        freePsaNgMl: 1.1,
        dreFinding: 'NODULAR',
        piradsScore: 4,
        prostateVolumeMl: 42,
      }),
    });
    if (MRI_DIR && SLIDE) {
      const b = await newPatient('Rush B', '1951-01-20', {
        psaNgMl: 9.4,
        dreFinding: 'NODULAR',
        piradsScore: 5,
        prostateVolumeMl: 50,
      });
      for (const [sequence, file] of [
        ['T2W', 't2w.mha'],
        ['ADC', 'adc.mha'],
        ['DWI_HBV', 'hbv.mha'],
      ]) {
        const status = await upload(
          lead,
          `/patients/${b}/imaging`,
          { modality: 'MRI', sequence, clientUuid: randomUUID() },
          path.join(MRI_DIR, file),
        );
        expect(status).toBe(201);
      }
      const slide = await upload(
        pathologist,
        `/patients/${b}/histopathology`,
        {
          format: 'TIFF',
          stain: 'H&E',
          biopsyDate: '2026-11-28',
          clientUuid: randomUUID(),
        },
        SLIDE,
      );
      expect(slide).toBe(201);
      analyses.push({
        label:
          'Synthetic MRI exam (T2W, ADC, high b-value) and a synthetic H&E slide, with age 75, PSA 9.4, PI-RADS 5, prostate 50 mL',
        patientId: b,
      });
    }
  }, 900_000);

  afterAll(async () => {
    await stack?.stop();
    if (stack) removeRunFolder(stack.backendLog);
    await prisma.$disconnect();
    if (!RUN) return;
    const dir = path.join(repoRoot(), 'var', 'perf');
    mkdirSync(dir, { recursive: true });
    const file = path.join(
      dir,
      `burst-${new Date().toISOString().replace(/[:.]/g, '-')}.json`,
    );
    writeFileSync(
      file,
      JSON.stringify(
        {
          machine: {
            os: `${os.type()} ${os.release()}`,
            cpus: `${os.cpus().length} x ${os.cpus()[0]?.model ?? '?'}`,
            memoryGb: Math.round(os.totalmem() / 2 ** 30),
            freeMemoryGbAtEnd: Math.round((os.freemem() / 2 ** 30) * 10) / 10,
            node: process.version,
          },
          settings: { users: USERS, mri: !!(MRI_DIR && SLIDE) },
          ...results,
        },
        null,
        2,
      ),
    );
    console.log(`Results written to ${file}`);
  });

  it('signs everyone in at the same moment while the AI analyses run', async () => {
    const logins: Sample[] = [];
    const firstRequests: Sample[] = [];
    const health: (Sample & { during: boolean })[] = [];
    let rushing = true;
    let sampling = true;
    const sampler = (async () => {
      while (sampling) {
        const r = await timed(url('/health/ready'));
        health.push({
          name: 'health',
          ms: r.ms,
          status: r.status,
          during: rushing,
        });
        await sleep(500);
      }
    })();

    const start = performance.now();
    const rush = Promise.all(
      emails.map(async (email) => {
        const res = await timed(url('/auth/login'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-Client': 'mobile' },
          body: JSON.stringify({ email, password: TEST_PASSWORD }),
        });
        logins.push({ name: 'login', ms: res.ms, status: res.status });
        const token = (res.body as { accessToken?: string } | null)
          ?.accessToken;
        if (!token) return;
        const me = await timed(url('/users/me'), { headers: headers(token) });
        firstRequests.push({
          name: 'GET /users/me',
          ms: me.ms,
          status: me.status,
        });
      }),
    );
    // The analyses are asked for in the same moment as the rush.
    const requested = await Promise.all(
      analyses.map(async (a) => {
        const at = performance.now();
        const res = await timed(url(`/patients/${a.patientId}/ai-jobs`), {
          method: 'POST',
          headers: headers(lead),
        });
        expect(res.status).toBe(202);
        return { ...a, id: (res.body as JobBody).id, at };
      }),
    );
    // The clinician's screen checks for the results during the rush, as the
    // app does, so the time to a result includes any wait the rush causes.
    const watching = Promise.all(
      requested.map(async (r) => {
        for (;;) {
          const res = await timed(url(`/ai-jobs/${r.id}`), {
            headers: headers(lead),
          });
          const job = res.body as JobBody;
          const done = ['SUCCEEDED', 'FAILED', 'TIMED_OUT'].includes(
            job.status,
          );
          if (done || performance.now() - r.at > AI_WAIT_MS) {
            return { ...r, job, seconds: (performance.now() - r.at) / 1000 };
          }
          await sleep(2000);
        }
      }),
    );
    await rush;
    rushing = false;
    const rushSeconds = (performance.now() - start) / 1000;
    const finished = await watching;
    sampling = false;
    await sampler;

    const login = stats(logins);
    results.rush = {
      users: USERS,
      allSignedInSeconds: Math.round(rushSeconds * 10) / 10,
      signInsPerSecond: Math.round((USERS / rushSeconds) * 10) / 10,
      login,
      firstRequestAfterSignIn: stats(firstRequests),
      readinessCheckDuringRush: stats(health.filter((h) => h.during)),
      readinessCheckAfterRush: stats(health.filter((h) => !h.during)),
    };
    results.analyses = finished.map((f) => ({
      label: f.label,
      status: f.job.status,
      secondsFromRequestToResult: Math.round(f.seconds * 10) / 10,
      server: {
        createdAt: f.job.createdAt,
        startedAt: f.job.startedAt,
        finishedAt: f.job.finishedAt,
      },
      report: f.job.report,
    }));

    expect(logins).toHaveLength(USERS);
    expect(login.errors).toBe(0);
    expect(stats(firstRequests).errors).toBe(0);
    for (const f of finished) expect(f.job.status).toBe('SUCCEEDED');
  }, 1_800_000);
});
