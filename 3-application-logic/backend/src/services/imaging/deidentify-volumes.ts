/*
 * De-identified copies of MRI volume files (ADR-015, NFR-10): MetaImage (.mha) and
 * NIfTI-1 (.nii, .nii.gz), one file per sequence, as in the PI-CAI data.
 *
 * Only the image itself and its grid (size, voxel spacing, position, orientation)
 * are kept:
 * - MetaImage: every header line except the grid keys is dropped (PI-CAI's files,
 *   for example, can carry DICOM tags copied from the scanner).
 * - NIfTI-1: the free-text fields (description, auxiliary file, database name) are
 *   cleared and header extensions (which can hold a whole DICOM header) removed.
 * A file that is not a self-contained volume is refused, so the upload fails.
 */
import { promisify } from 'node:util';
import { gunzip as gunzipCb, gzip as gzipCb } from 'node:zlib';

const gunzip = promisify(gunzipCb);
const gzip = promisify(gzipCb);

/** Largest volume copied for the AI (the AI service accepts 256 MB per file). */
export const MAX_VOLUME_BYTES = 256 * 1024 * 1024;
/** Largest uncompressed .nii inside a .nii.gz. */
export const MAX_UNZIPPED_VOLUME_BYTES = 512 * 1024 * 1024;

/** The file is not an acceptable volume; the message is shown to the user. */
export class VolumeError extends Error {}

export interface CleanVolume {
  file: Buffer;
  /** Names of what was removed (never values), for the audit log. */
  removed: string[];
}

/** MetaImage header keys that only describe the image grid and its storage. */
const MHA_GRID_KEYS = new Set([
  'ObjectType',
  'NDims',
  'BinaryData',
  'BinaryDataByteOrderMSB',
  'ElementByteOrderMSB',
  'CompressedData',
  'CompressedDataSize',
  'TransformMatrix',
  'Rotation',
  'Orientation',
  'Offset',
  'Position',
  'Origin',
  'CenterOfRotation',
  'AnatomicalOrientation',
  'ElementSpacing',
  'ElementSize',
  'DimSize',
  'HeaderSize',
  'ElementNumberOfChannels',
  'ElementType',
  'ElementDataFile',
]);

/** Longest MetaImage header read. */
const MHA_MAX_HEADER = 64 * 1024;

export function deidentifyMetaImage(file: Buffer): CleanVolume {
  const head = file.toString(
    'latin1',
    0,
    Math.min(file.length, MHA_MAX_HEADER),
  );
  // ElementDataFile is the last header line; the image data starts after it.
  const match = /(^|\n)ElementDataFile[ \t]*=[ \t]*([^\r\n]*)\r?\n/.exec(head);
  if (!match) {
    throw new VolumeError('The .mha file has no ElementDataFile line');
  }
  if (match[2].trim() !== 'LOCAL') {
    throw new VolumeError(
      'Only self-contained .mha files are accepted (ElementDataFile = LOCAL)',
    );
  }
  const headerEnd = match.index + match[0].length;
  const kept: string[] = [];
  const removed = new Set<string>();
  const values = new Map<string, string>();
  for (const line of head.slice(0, headerEnd).split(/\r?\n/)) {
    if (!line.trim()) continue;
    const eq = line.indexOf('=');
    const key = (eq < 0 ? line : line.slice(0, eq)).trim();
    if (MHA_GRID_KEYS.has(key) && eq >= 0) {
      kept.push(`${key} = ${line.slice(eq + 1).trim()}`);
      values.set(key, line.slice(eq + 1).trim());
    } else {
      removed.add(key.length <= 64 ? key : `${key.slice(0, 61)}...`);
    }
  }
  const dims = Number(values.get('NDims'));
  if (values.get('ObjectType') !== 'Image' || (dims !== 3 && dims !== 4)) {
    throw new VolumeError('The .mha file is not a 3-D (or 4-D) image');
  }
  if (!values.get('DimSize') || !values.get('ElementType')) {
    throw new VolumeError('The .mha header is incomplete');
  }
  return {
    file: Buffer.concat([
      Buffer.from(`${kept.join('\n')}\n`, 'latin1'),
      file.subarray(headerEnd),
    ]),
    removed: [...removed].sort(),
  };
}

/** NIfTI-1 free-text fields: [name, offset, length]. */
const NIFTI_TEXT_FIELDS: readonly [string, number, number][] = [
  ['db_name', 4, 18],
  ['descrip', 148, 80],
  ['aux_file', 228, 24],
];

export function deidentifyNifti(file: Buffer): CleanVolume {
  if (file.length < 352 || file.toString('latin1', 344, 348) !== 'n+1\0') {
    throw new VolumeError(
      'The file is not a single-file NIfTI-1 volume (.nii)',
    );
  }
  const littleEndian = file.readInt32LE(0) === 348;
  if (!littleEndian && file.readInt32BE(0) !== 348) {
    throw new VolumeError('The NIfTI header is damaged');
  }
  const int16 = (at: number) =>
    littleEndian ? file.readInt16LE(at) : file.readInt16BE(at);
  const dims = int16(40);
  if (dims !== 3 && dims !== 4) {
    throw new VolumeError('The NIfTI file is not a 3-D (or 4-D) image');
  }
  const voxOffset = Math.floor(
    littleEndian ? file.readFloatLE(108) : file.readFloatBE(108),
  );
  if (!(voxOffset >= 352 && voxOffset <= file.length)) {
    throw new VolumeError('The NIfTI header is damaged');
  }
  const header = Buffer.from(file.subarray(0, 348));
  const removed: string[] = [];
  for (const [name, at, length] of NIFTI_TEXT_FIELDS) {
    if (header.subarray(at, at + length).some((b) => b !== 0)) {
      removed.push(name);
      header.fill(0, at, at + length);
    }
  }
  // Header extensions sit between byte 352 and the image data; drop them all.
  const hasExtensions = file[348] !== 0 || voxOffset > 352;
  if (hasExtensions) removed.push('extensions');
  if (littleEndian) header.writeFloatLE(352, 108);
  else header.writeFloatBE(352, 108);
  return {
    file: Buffer.concat([header, Buffer.alloc(4), file.subarray(voxOffset)]),
    removed,
  };
}

export async function deidentifyNiftiGz(file: Buffer): Promise<CleanVolume> {
  let inner: Buffer;
  try {
    inner = await gunzip(file, { maxOutputLength: MAX_UNZIPPED_VOLUME_BYTES });
  } catch {
    throw new VolumeError(
      'The .nii.gz file could not be unpacked (damaged, or larger than 512 MB)',
    );
  }
  const clean = deidentifyNifti(inner);
  return { file: await gzip(clean.file), removed: clean.removed };
}
