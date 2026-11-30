-- MRI volume files carry their sequence (ADR-015).
CREATE TYPE "MriSequence" AS ENUM ('T2W', 'ADC', 'DWI_HBV');

ALTER TABLE "imaging_studies" ADD COLUMN "sequence" "MriSequence";
