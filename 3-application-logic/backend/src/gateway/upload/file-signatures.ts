/**
 * File-type detection from magic bytes. The declared Content-Type and the
 * file name are never trusted.
 */
export type FileKind =
  'DICOM' | 'JPEG' | 'PNG' | 'TIFF' | 'BIGTIFF' | 'MHA' | 'NIFTI' | 'NIFTI_GZ';

/** MRI volumes (ADR-015): one file per sequence, as in the PI-CAI data. */
export const VOLUME_KINDS: readonly FileKind[] = ['MHA', 'NIFTI', 'NIFTI_GZ'];

export interface DetectedFile {
  kind: FileKind;
  mimeType: string;
  extension: string;
}

const TYPES: Record<FileKind, Omit<DetectedFile, 'kind'>> = {
  DICOM: { mimeType: 'application/dicom', extension: '.dcm' },
  JPEG: { mimeType: 'image/jpeg', extension: '.jpg' },
  PNG: { mimeType: 'image/png', extension: '.png' },
  TIFF: { mimeType: 'image/tiff', extension: '.tif' },
  BIGTIFF: { mimeType: 'image/tiff', extension: '.tif' },
  MHA: { mimeType: 'application/octet-stream', extension: '.mha' },
  NIFTI: { mimeType: 'application/octet-stream', extension: '.nii' },
  // Only a gzip wrapper here; the upload checks the NIfTI header inside.
  NIFTI_GZ: { mimeType: 'application/gzip', extension: '.nii.gz' },
};

/** Bytes needed before {@link sniffFile} can decide (DICOM's marker is at 128,
 * NIfTI-1's at 344). */
export const SNIFF_BYTES = 352;

/** A MetaImage file starts with its text header (usually ObjectType or NDims). */
const MHA_START = /^(ObjectType|NDims)\s*=/;

const PNG_SIGNATURE = Buffer.from([
  0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a,
]);

function startsWith(head: Buffer, bytes: number[]): boolean {
  return bytes.every((b, i) => head[i] === b);
}

export function sniffFile(head: Buffer): DetectedFile | null {
  let kind: FileKind | null = null;
  if (head.length >= 132 && head.toString('latin1', 128, 132) === 'DICM') {
    kind = 'DICOM';
  } else if (head.subarray(0, 8).equals(PNG_SIGNATURE)) {
    kind = 'PNG';
  } else if (startsWith(head, [0xff, 0xd8, 0xff])) {
    kind = 'JPEG';
  } else if (
    startsWith(head, [0x49, 0x49, 0x2a, 0x00]) ||
    startsWith(head, [0x4d, 0x4d, 0x00, 0x2a])
  ) {
    kind = 'TIFF';
  } else if (
    startsWith(head, [0x49, 0x49, 0x2b, 0x00]) ||
    startsWith(head, [0x4d, 0x4d, 0x00, 0x2b])
  ) {
    kind = 'BIGTIFF';
  } else if (startsWith(head, [0x1f, 0x8b])) {
    kind = 'NIFTI_GZ';
  } else if (
    head.length >= 348 &&
    head.toString('latin1', 344, 348) === 'n+1\0'
  ) {
    kind = 'NIFTI';
  } else if (MHA_START.test(head.toString('latin1', 0, 64))) {
    kind = 'MHA';
  }
  return kind ? { kind, ...TYPES[kind] } : null;
}
