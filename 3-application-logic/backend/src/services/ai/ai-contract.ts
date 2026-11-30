import { z } from 'zod';

/**
 * The backend's own check of what ai-services sends back
 * (2-api-gateway/openapi/ai-contract.yaml). Nothing from the AI service is stored or shown
 * until it passes this schema.
 */
export const MOCK_DISCLAIMER = 'DEVELOPMENT MOCK DATA — NOT A CLINICAL RESULT.';

export const provenanceSchema = z.enum(['MOCK', 'RESEARCH_MODEL']);

/** Largest explanation image accepted, as base64 (about 2 MB of PNG). */
export const MAX_ARTIFACT_BASE64 = 2_800_000;

const explanationSchema = z
  .object({
    kind: z.enum(['GRADCAM', 'SHAP', 'MIL_ATTENTION']),
    module: z.string().min(1).max(100),
    storageKey: z.string().max(512).nullable().optional(),
    artifact: z
      .object({
        contentType: z.literal('image/png'),
        dataBase64: z.string().min(8).max(MAX_ARTIFACT_BASE64),
      })
      .nullable()
      .optional(),
    values: z.record(z.string(), z.number()).nullable().optional(),
    unavailableReason: z.string().min(1).max(500).nullable().optional(),
  })
  .refine(
    (e) =>
      (e.storageKey != null || e.artifact != null || e.values != null) !==
      (e.unavailableReason != null),
    'an explanation needs an artifact or an unavailableReason',
  );

export type ContractExplanation = z.infer<typeof explanationSchema>;

export const inferenceResultSchema = z
  .object({
    jobId: z.uuid(),
    provenance: provenanceSchema,
    disclaimer: z.string().min(20).max(500),
    modelVersions: z.record(z.string(), z.string().max(100)),
    outputs: z.object({
      pcaProbability: z.number().min(0).max(1).nullable().optional(),
      probabilityInterval: z
        .tuple([z.number().min(0).max(1), z.number().min(0).max(1)])
        .nullable()
        .optional(),
      gleasonGradeGroup: z.number().int().min(1).max(5).nullable().optional(),
      segmentationMaskKey: z.string().max(512).nullable().optional(),
      modulesUsed: z.array(z.string().max(100)).default([]),
      modulesSkipped: z
        .array(z.object({ module: z.string(), reason: z.string().max(500) }))
        .default([]),
      // v0.7: each module's own score, named values and notes (ADR-015).
      moduleResults: z
        .array(
          z.object({
            module: z.string().min(1).max(100),
            probability: z.number().min(0).max(1).nullable().optional(),
            values: z.record(z.string().max(100), z.number()).default({}),
            notes: z.array(z.string().max(400)).max(10).default([]),
          }),
        )
        .max(10)
        .default([]),
    }),
    explanations: z.array(explanationSchema).max(50),
  })
  .refine(
    (r) => r.provenance !== 'MOCK' || r.disclaimer === MOCK_DISCLAIMER,
    'a MOCK result must carry the mock disclaimer',
  );

export type InferenceResult = z.infer<typeof inferenceResultSchema>;

export const modelInfoSchema = z.object({
  name: z.string().min(1).max(100),
  architecture: z.enum([
    'UNET',
    'RESNET50',
    'ANN',
    'PATCH_CNN_MIL',
    'XGBOOST_FUSION',
  ]),
  version: z.string().min(1).max(100),
  provenance: provenanceSchema,
  evaluation: z.record(z.string(), z.unknown()).nullable().optional(),
});

export type ModelInfo = z.infer<typeof modelInfoSchema>;

/** Yes/no symptom answers (contract v0.6); a missing key was not recorded. */
export const AI_SYMPTOM_KEYS = [
  'nocturia',
  'frequency',
  'urgency',
  'weakStream',
  'haematuria',
  'bonePain',
  'weightLoss',
] as const;
export type AiSymptoms = Partial<
  Record<(typeof AI_SYMPTOM_KEYS)[number], boolean>
>;

/** What the backend sends: de-identified values and storage references only. */
export interface InferenceRequest {
  jobId: string;
  patientRef: string;
  inputs: {
    clinical?: {
      ageYears?: number;
      psaNgMl?: number;
      freePsaNgMl?: number;
      dreFinding?: string;
      piradsScore?: number;
      prostateVolumeMl?: number;
      biopsyHistory?: string;
      familyHistory?: boolean;
      symptoms?: AiSymptoms;
    };
    /** v0.7: an MRI volume says its sequence; the file goes as a multipart part. */
    imaging: { storageKey: string; modality: string; sequence?: string }[];
    histopathology: { storageKey: string; stain?: string }[];
  };
}

/** POST /v1/chat/answer (contract v0.3): whole passages quoted, or no match. */
export const chatAnswerResultSchema = z
  .object({
    mode: z.enum(['EXTRACTIVE', 'GENERATED']),
    matched: z.boolean(),
    text: z.string().min(1).max(4000).nullable(),
    passages: z
      .array(
        z.object({
          articleId: z.string().min(1).max(100),
          title: z.string().min(1).max(300),
          heading: z.string().min(1).max(300),
          score: z.number(),
        }),
      )
      .max(5),
    sources: z
      .array(
        z.object({
          name: z.string().min(1).max(500),
          url: z.string().max(500),
        }),
      )
      .max(10),
    knowledgeBase: z.object({
      version: z.string().min(1).max(50),
      reviewStatus: z.string().min(1).max(500),
    }),
    /** The Claude model that wrote a GENERATED answer (ADR-010). */
    model: z.string().min(1).max(100).nullable().optional(),
  })
  .refine(
    (a) =>
      a.matched ? a.text !== null && a.sources.length > 0 : a.text === null,
    'a matched answer needs text and at least one source',
  );

export type ChatAnswerResult = z.infer<typeof chatAnswerResultSchema>;
export type ChatAudience = 'patient' | 'clinician';

/** Earlier messages sent with a question, oldest first (at most 6). */
export interface ChatTurn {
  role: 'user' | 'assistant';
  text: string;
}
