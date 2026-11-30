/**
 * Stores evaluation files on their model versions (ADR-015), with an audit entry.
 *
 *   npm run ai:evaluation                    -> every file in model-registry/evaluations
 *   npm run ai:evaluation -- <file.json> ...  -> the files named
 *   npm run ai:evaluation -- --replace ...    -> replace a different stored evaluation
 *
 * The files are made from a real evaluation run (python -m app.research.evaluation);
 * this tool never computes a figure.
 */
import { readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { PrismaClient } from '@prisma/client';
import { loadRootEnv, repoRoot } from '../src/config/repo-root';
import {
  EvaluationFileError,
  storeEvaluation,
} from '../src/services/ai/evaluation-file';

async function main(): Promise<number> {
  loadRootEnv();
  const args = process.argv.slice(2);
  const replace = args.includes('--replace');
  let files = args.filter((a) => a !== '--replace');
  if (files.length === 0) {
    const dir = path.join(
      repoRoot(),
      '4-ai-intelligence-layer',
      'model-registry',
      'evaluations',
    );
    files = readdirSync(dir)
      .filter((f) => f.endsWith('.json'))
      .sort()
      .map((f) => path.join(dir, f));
  }
  const prisma = new PrismaClient();
  let failed = 0;
  try {
    for (const file of files) {
      try {
        const result = await storeEvaluation(
          prisma,
          readFileSync(file, 'utf8'),
          path.basename(file),
          { replace },
        );
        console.log(`${path.basename(file)}: ${result.outcome}`);
      } catch (err) {
        if (!(err instanceof EvaluationFileError)) throw err;
        console.error(`${path.basename(file)}: not stored. ${err.message}`);
        failed++;
      }
    }
  } finally {
    await prisma.$disconnect();
  }
  return failed === 0 ? 0 : 1;
}

main().then(
  (code) => process.exit(code),
  (err: unknown) => {
    console.error(err);
    process.exit(1);
  },
);
