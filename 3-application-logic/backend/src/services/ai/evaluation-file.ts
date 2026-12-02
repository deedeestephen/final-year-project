/*
 * Storing a model version's evaluation (ADR-015, docs/ai-model-integration-guide.md
 * section 3). The figures come from a file made from a real evaluation run
 * (4-ai-intelligence-layer/model-registry/evaluations); this checks its shape and
 * stores it on that model version, with an audit entry. Nothing here computes or
 * estimates a figure, and a mock model never gets one.
 */
import { createHash } from 'node:crypto';
import type { PrismaClient } from '@prisma/client';
import { Prisma } from '@prisma/client';
import { z } from 'zod';
import type { PrismaService } from '../../persistence/database/prisma.service';
import { AuditService } from '../audit/audit.service';

const unit = z.number().min(0).max(1);

const groupFigures = z.object({
  auc: unit.nullable(),
  cases: z.number().int().min(0),
});

export const evaluationFileSchema = z
  .object({
    model: z.string().min(1).max(100),
    architecture: z.enum([
      'UNET',
      'RESNET50',
      'ANN',
      'PATCH_CNN_MIL',
      'XGBOOST_FUSION',
    ]),
    version: z.string().min(1).max(100),
    testSet: z
      .object({
        name: z.string().min(1).max(300),
        cases: z.number().int().positive(),
        positives: z.number().int().min(0),
        source: z.string().min(1).max(300),
      })
      .loose(),
    overall: z
      .object({
        auc: unit,
        auc95ci: z.tuple([unit, unit]).optional(),
        sensitivity: unit.optional(),
        specificity: unit.optional(),
        threshold: unit.optional(),
      })
      .loose(),
    byGroup: z
      .record(z.string().max(50), z.record(z.string().max(50), groupFigures))
      .optional(),
    // The version of the model used when there is no MRI (the clinical ANN and
    // the fusion have one), with its own, lower, accuracy.
    withoutMri: z
      .object({ auc: unit, auc95ci: z.tuple([unit, unit]).optional() })
      .loose()
      .optional(),
    notes: z.string().min(1).max(2000),
  })
  .loose();

export type EvaluationFile = z.infer<typeof evaluationFileSchema>;

export class EvaluationFileError extends Error {}

export interface StoreResult {
  modelId: string;
  outcome: 'stored' | 'unchanged' | 'replaced';
}

/**
 * Stores the evaluation on its model version (created as REGISTERED when the AI
 * service has not announced it yet). An evaluation already stored is replaced only
 * when `replace` is set.
 */
export async function storeEvaluation(
  prisma: PrismaClient,
  raw: string,
  fileName: string,
  options: { replace?: boolean } = {},
): Promise<StoreResult> {
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    throw new EvaluationFileError(`${fileName} is not JSON`);
  }
  const result = evaluationFileSchema.safeParse(parsed);
  if (!result.success) {
    throw new EvaluationFileError(
      `${fileName} is not an evaluation file: ${result.error.issues
        .map((i) => `${i.path.join('.')} ${i.message}`)
        .join('; ')}`,
    );
  }
  const doc = result.data;
  if (doc.testSet.positives > doc.testSet.cases) {
    throw new EvaluationFileError(`${fileName}: more positives than cases`);
  }
  const sha256 = createHash('sha256').update(raw).digest('hex');
  const evaluation = JSON.parse(
    JSON.stringify({ ...doc, storedFrom: { file: fileName, sha256 } }),
  ) as Prisma.InputJsonObject;

  return prisma.$transaction(async (tx) => {
    const existing = await tx.aiModel.findUnique({
      where: { name_version: { name: doc.model, version: doc.version } },
    });
    if (existing?.provenance === 'MOCK') {
      throw new EvaluationFileError(
        `${doc.model} ${doc.version} is a development mock; it has no accuracy`,
      );
    }
    if (existing && existing.architecture !== doc.architecture) {
      throw new EvaluationFileError(
        `${doc.model} ${doc.version} is ${existing.architecture}, the file says ${doc.architecture}`,
      );
    }
    const stored = existing?.evaluation as {
      storedFrom?: { sha256?: string };
    } | null;
    if (stored?.storedFrom?.sha256 === sha256) {
      return { modelId: existing!.id, outcome: 'unchanged' as const };
    }
    if (existing?.evaluation != null && !options.replace) {
      throw new EvaluationFileError(
        `${doc.model} ${doc.version} already has a different evaluation; pass --replace to change it`,
      );
    }
    const model = existing
      ? await tx.aiModel.update({
          where: { id: existing.id },
          data: { evaluation },
        })
      : await tx.aiModel.create({
          data: {
            name: doc.model,
            architecture: doc.architecture,
            version: doc.version,
            provenance: 'RESEARCH_MODEL',
            status: 'REGISTERED',
            evaluation,
          },
        });
    const outcome = existing?.evaluation != null ? 'replaced' : 'stored';
    await new AuditService(tx as unknown as PrismaService).record(
      {
        action: 'ai_model.evaluation_stored',
        entityType: 'ai_model',
        entityId: model.id,
        outcome: 'SUCCESS',
        actorRole: 'CLI',
        details: {
          name: doc.model,
          version: doc.version,
          file: fileName,
          sha256,
          auc: doc.overall.auc,
          cases: doc.testSet.cases,
          replaced: outcome === 'replaced',
        },
      },
      tx,
    );
    return { modelId: model.id, outcome };
  });
}
