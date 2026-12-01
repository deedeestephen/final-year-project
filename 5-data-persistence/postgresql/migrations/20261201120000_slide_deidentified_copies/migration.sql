-- De-identified copies of slides for Model 4 (ADR-015): label pictures blanked,
-- identifying tags removed. The original is never sent to the AI.
ALTER TABLE "histopathology_specimens" ADD COLUMN "deid_storage_key" TEXT;
ALTER TABLE "histopathology_specimens" ADD COLUMN "ai_excluded_reason" TEXT;
CREATE UNIQUE INDEX "histopathology_specimens_deid_storage_key_key" ON "histopathology_specimens"("deid_storage_key");
