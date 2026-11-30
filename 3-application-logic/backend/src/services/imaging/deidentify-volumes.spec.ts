import { gunzipSync, gzipSync } from 'node:zlib';
import {
  deidentifyMetaImage,
  deidentifyNifti,
  deidentifyNiftiGz,
  VolumeError,
} from './deidentify-volumes';

const PIXELS = Buffer.from([1, 2, 3, 4, 5, 6, 7, 8]);

function metaImage(extra: string[], dataFile = 'LOCAL'): Buffer {
  const header = [
    'ObjectType = Image',
    'NDims = 3',
    'BinaryData = True',
    'DimSize = 2 2 1',
    'ElementSpacing = 0.5 0.5 3',
    ...extra,
    'ElementType = MET_UCHAR',
    `ElementDataFile = ${dataFile}`,
  ];
  return Buffer.concat([Buffer.from(`${header.join('\n')}\n`), PIXELS]);
}

/** A minimal little-endian NIfTI-1 file: 348-byte header, extension flag, data. */
function nifti(options: { descrip?: string; extension?: Buffer } = {}): Buffer {
  const header = Buffer.alloc(348);
  header.writeInt32LE(348, 0);
  header.writeInt16LE(3, 40); // dim[0]: three dimensions
  header.write('SYNTHETIC^Patient', 4, 'latin1'); // db_name
  if (options.descrip) header.write(options.descrip, 148, 'latin1');
  const extension = options.extension ?? Buffer.alloc(0);
  header.writeFloatLE(352 + extension.length, 108); // vox_offset
  header.write('n+1\0', 344, 'latin1');
  const flag = Buffer.from([extension.length ? 1 : 0, 0, 0, 0]);
  return Buffer.concat([header, flag, extension, PIXELS]);
}

describe('MetaImage (.mha) volumes', () => {
  it('keeps the grid and the pixels and drops every other header line', () => {
    const { file, removed } = deidentifyMetaImage(
      metaImage(['PatientName = SYNTHETIC^Patient', '0008|0020 = 20260101']),
    );
    const text = file.toString('latin1');
    expect(text).not.toContain('SYNTHETIC');
    expect(text).not.toContain('20260101');
    expect(text).toContain('ElementSpacing = 0.5 0.5 3');
    expect(file.subarray(file.length - PIXELS.length)).toEqual(PIXELS);
    expect(removed).toEqual(['0008|0020', 'PatientName']);
  });

  it('refuses a header that points at another file', () => {
    expect(() =>
      deidentifyMetaImage(metaImage([], 'C:\\Windows\\win.ini')),
    ).toThrow(/self-contained/);
    expect(() =>
      deidentifyMetaImage(Buffer.from('ObjectType = Image\n')),
    ).toThrow(VolumeError);
  });

  it('refuses something that is not a 3-D image', () => {
    const flat = Buffer.from(
      'ObjectType = Image\nNDims = 2\nDimSize = 2 2\nElementType = MET_UCHAR\nElementDataFile = LOCAL\n',
    );
    expect(() => deidentifyMetaImage(flat)).toThrow(/3-D/);
  });
});

describe('NIfTI volumes', () => {
  it('clears the free-text fields and removes the extensions', () => {
    const original = nifti({
      descrip: 'Scanned 2026-01-01 at a named clinic',
      extension: Buffer.concat([Buffer.alloc(8), Buffer.from('DICOM header')]),
    });
    const { file, removed } = deidentifyNifti(original);
    expect(removed).toEqual(['db_name', 'descrip', 'extensions']);
    expect(file.toString('latin1')).not.toMatch(/SYNTHETIC|clinic|DICOM/);
    expect(file.readFloatLE(108)).toBe(352);
    expect(file.subarray(352)).toEqual(PIXELS);
    expect(file.toString('latin1', 344, 348)).toBe('n+1\0');
  });

  it('unpacks and repacks .nii.gz', async () => {
    const { file, removed } = await deidentifyNiftiGz(
      gzipSync(nifti({ descrip: 'named clinic' })),
    );
    const inner = gunzipSync(file);
    expect(inner.toString('latin1')).not.toContain('clinic');
    expect(removed).toContain('descrip');
  });

  it('refuses damaged or non-NIfTI files', async () => {
    expect(() => deidentifyNifti(Buffer.alloc(400))).toThrow(VolumeError);
    const twoD = nifti();
    twoD.writeInt16LE(2, 40);
    expect(() => deidentifyNifti(twoD)).toThrow(/3-D/);
    await expect(
      deidentifyNiftiGz(gzipSync(Buffer.from('not nifti'))),
    ).rejects.toThrow(VolumeError);
    await expect(
      deidentifyNiftiGz(Buffer.from([0x1f, 0x8b, 1, 2])),
    ).rejects.toThrow(/could not be unpacked/);
  });
});
