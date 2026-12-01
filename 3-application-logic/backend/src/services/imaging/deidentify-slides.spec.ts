import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import {
  cleanAperioDescription,
  deidentifySlideFile,
  SlideError,
} from './deidentify-slides';

/*
 * Synthetic slides built byte by byte: the layouts of Aperio SVS, Hamamatsu NDPI
 * and generic pyramidal TIFF / BigTIFF files, with planted identifying text.
 */

type Value = string | { type: number; values: number[] };

interface Page {
  tags: Record<number, Value>;
  /** The picture's bytes: tiled pages get one tile, others one strip. */
  data: Buffer;
  tiled?: boolean;
  /** Reduced levels stored as SubIFDs (tag 330). */
  sub?: Page[];
  /** A block of more tags pointed to by tag 34665 (EXIF). */
  exif?: Record<number, Value>;
}

const SIZES: Record<number, number> = {
  1: 1,
  2: 1,
  3: 2,
  4: 4,
  11: 4,
  13: 4,
  16: 8,
  18: 8,
};

class Writer {
  private parts: Buffer[] = [];
  size = 0;
  constructor(
    readonly little: boolean,
    readonly big: boolean,
  ) {}

  get offsetSize(): number {
    return this.big ? 8 : 4;
  }

  append(buf: Buffer): number {
    // Word-aligned, as TIFF writers do.
    if (this.size % 2) {
      this.parts.push(Buffer.alloc(1));
      this.size += 1;
    }
    const at = this.size;
    this.parts.push(buf);
    this.size += buf.length;
    return at;
  }

  num(value: number, size: number, type = 0): Buffer {
    const b = Buffer.alloc(size);
    if (type === 11) {
      if (this.little) b.writeFloatLE(value);
      else b.writeFloatBE(value);
    } else if (size === 1) b.writeUInt8(value);
    else if (size === 2) {
      if (this.little) b.writeUInt16LE(value);
      else b.writeUInt16BE(value);
    } else if (size === 4) {
      if (this.little) b.writeUInt32LE(value);
      else b.writeUInt32BE(value);
    } else if (this.little) b.writeBigUInt64LE(BigInt(value));
    else b.writeBigUInt64BE(BigInt(value));
    return b;
  }

  /** Writes an IFD (its values first) and returns its offset and where its `next` field is. */
  ifd(tags: Record<number, Value>): { at: number; nextAt: number } {
    const entries = Object.entries(tags)
      .map(([tag, v]) => [Number(tag), v] as const)
      .sort((a, b) => a[0] - b[0]);
    const fields: Buffer[] = [];
    for (const [tag, v] of entries) {
      const type = typeof v === 'string' ? 2 : v.type;
      const value =
        typeof v === 'string'
          ? Buffer.from(`${v}\0`, 'latin1')
          : Buffer.concat(v.values.map((n) => this.num(n, SIZES[type], type)));
      const count = typeof v === 'string' ? value.length : v.values.length;
      let field: Buffer = Buffer.alloc(this.offsetSize);
      if (value.length <= this.offsetSize) value.copy(field);
      else field = this.num(this.append(value), this.offsetSize);
      fields.push(
        Buffer.concat([
          this.num(tag, 2),
          this.num(type, 2),
          this.num(count, this.offsetSize),
          field,
        ]),
      );
    }
    const block = Buffer.concat([
      this.num(entries.length, this.big ? 8 : 2),
      ...fields,
      Buffer.alloc(this.offsetSize),
    ]);
    const at = this.append(block);
    return { at, nextAt: at + block.length - this.offsetSize };
  }

  page(p: Page): { at: number; nextAt: number } {
    const dataAt = this.append(p.data);
    const offsetType = this.big ? 16 : 4;
    const tags: Record<number, Value> = {
      256: { type: 3, values: [4] },
      257: { type: 3, values: [4] },
      258: { type: 3, values: [8] },
      259: { type: 3, values: [1] },
      262: { type: 3, values: [1] },
      ...(p.tiled
        ? {
            322: { type: 3, values: [16] },
            323: { type: 3, values: [16] },
            324: { type: offsetType, values: [dataAt] },
            325: { type: 4, values: [p.data.length] },
          }
        : {
            273: { type: offsetType, values: [dataAt] },
            279: { type: 4, values: [p.data.length] },
          }),
      ...p.tags,
    };
    if (p.sub) {
      tags[330] = {
        type: this.big ? 18 : 13,
        values: p.sub.map((s) => this.page(s).at),
      };
    }
    if (p.exif) {
      tags[34665] = { type: this.big ? 18 : 13, values: [this.ifd(p.exif).at] };
    }
    return this.ifd(tags);
  }

  file(pages: Page[]): Buffer {
    const head = this.big
      ? Buffer.concat([
          Buffer.from(this.little ? 'II' : 'MM'),
          this.num(43, 2),
          this.num(8, 2),
          this.num(0, 2),
          Buffer.alloc(8),
        ])
      : Buffer.concat([
          Buffer.from(this.little ? 'II' : 'MM'),
          this.num(42, 2),
          Buffer.alloc(4),
        ]);
    this.append(head);
    const written = pages.map((p) => this.page(p));
    const out = Buffer.concat(this.parts);
    this.num(written[0].at, this.offsetSize).copy(out, this.big ? 8 : 4);
    for (let i = 0; i + 1 < written.length; i++) {
      this.num(written[i + 1].at, this.offsetSize).copy(out, written[i].nextAt);
    }
    return out;
  }
}

/** Every tag of every IFD in the main chain (with the SubIFDs after them). */
function readTags(file: Buffer): Map<number, Buffer | string | number[]>[] {
  const little = file.toString('latin1', 0, 2) === 'II';
  const big = (little ? file.readUInt16LE(2) : file.readUInt16BE(2)) === 43;
  const off = big ? 8 : 4;
  const uint = (at: number, size: number): number =>
    size === 2
      ? little
        ? file.readUInt16LE(at)
        : file.readUInt16BE(at)
      : size === 4
        ? little
          ? file.readUInt32LE(at)
          : file.readUInt32BE(at)
        : Number(little ? file.readBigUInt64LE(at) : file.readBigUInt64BE(at));
  const pages: Map<number, Buffer | string | number[]>[] = [];
  const queue: number[] = [];
  for (let at = uint(big ? 8 : 4, off); at !== 0;) {
    queue.push(at);
    const n = uint(at, big ? 8 : 2);
    at = uint(at + (big ? 8 : 2) + n * (big ? 20 : 12), off);
  }
  for (let q = 0; q < queue.length; q++) {
    const at = queue[q];
    const n = uint(at, big ? 8 : 2);
    const tags = new Map<number, Buffer | string | number[]>();
    for (let i = 0; i < n; i++) {
      const e = at + (big ? 8 : 2) + i * (big ? 20 : 12);
      const tag = uint(e, 2);
      const type = uint(e + 2, 2);
      const count = uint(e + 4, off);
      const bytes = count * (SIZES[type] ?? 1);
      const valueAt = bytes <= off ? e + 4 + off : uint(e + 4 + off, off);
      const raw = file.subarray(valueAt, valueAt + bytes);
      if (type === 2) tags.set(tag, raw.toString('latin1').replace(/\0+$/, ''));
      else if ([3, 4, 13, 16, 18].includes(type)) {
        const values = Array.from({ length: count }, (_, k) =>
          uint(valueAt + k * SIZES[type], SIZES[type]),
        );
        tags.set(tag, values);
        if (tag === 330) queue.push(...values);
      } else tags.set(tag, Buffer.from(raw));
    }
    pages.push(tags);
  }
  return pages;
}

const pixels = (value: number, length = 64) => Buffer.alloc(length, value);
const isZero = (b: Buffer) => b.every((x) => x === 0);

describe('slide de-identification', () => {
  let folder: string;
  beforeAll(async () => {
    folder = await mkdtemp(join(tmpdir(), 'slide-test-'));
  });
  afterAll(async () => {
    await rm(folder, { recursive: true, force: true });
  });

  async function clean(file: Buffer, name: string) {
    const path = join(folder, name);
    await writeFile(path, file);
    const result = await deidentifySlideFile(path);
    return { ...result, file: await readFile(path) };
  }

  /** Where a page's picture is, from the original file's tags. */
  function picture(file: Buffer, page: number): Buffer {
    const tags = readTags(file)[page];
    const at = (tags.get(324) ?? tags.get(273)) as number[];
    const length = (tags.get(325) ?? tags.get(279)) as number[];
    return file.subarray(at[0], at[0] + length[0]);
  }

  it('blanks an Aperio label and macro and keeps only scan values in the description', async () => {
    const description =
      'Aperio Image Library v11.2.1 \r\n46000x32914 [0,0 46000x32914] (256x256) JPEG/RGB Q=70' +
      '|AppMag = 20|Filename = SMITH-JOHN-12345|Date = 12/29/25|User = jdoe|MPP = 0.4990|Barcode = ZM-0042';
    const original = new Writer(true, false).file([
      {
        tiled: true,
        data: pixels(11),
        tags: {
          270: description,
          306: '2025:12:29 09:59:15',
          315: 'Dr Jane Doe',
        },
      },
      {
        data: pixels(22),
        tags: {
          270: 'Aperio Image Library v11.2.1 \r\n80x64 -> 80x64 - |AppMag = 20',
        },
      },
      {
        data: pixels(33),
        tags: { 270: 'Aperio Image Library v11.2.1\r\nlabel 415x422' },
      },
      // An untiled picture after the thumbnail, not named: OpenSlide calls it a macro.
      { data: pixels(44), tags: {} },
    ]);
    const { file, removed } = await clean(original, 'aperio.svs');

    expect(file.length).toBe(original.length);
    expect(isZero(picture(file, 2))).toBe(true);
    expect(isZero(picture(file, 3))).toBe(true);
    expect(picture(file, 0)).toEqual(pixels(11)); // the scan itself is untouched
    expect(picture(file, 1)).toEqual(pixels(22)); // the thumbnail shows no label
    const tags = readTags(file);
    expect(tags[0].get(270)).toBe(
      'Aperio Image Library|AppMag = 20|MPP = 0.4990',
    );
    expect(tags[2].get(270)).toBe('Aperio Image Library\r\nlabel');
    expect(tags[0].has(306)).toBe(false);
    expect(tags[0].has(315)).toBe(false);
    for (const text of ['SMITH', 'Jane', 'ZM-0042', '12/29', 'jdoe', '2025:']) {
      expect(file.includes(text)).toBe(false);
    }
    expect(removed).toEqual(
      expect.arrayContaining(['Artist', 'DateTime', 'Label or macro picture']),
    );
  });

  it('blanks the NDPI macro picture and removes the slide label and comments', async () => {
    const original = new Writer(true, false).file([
      {
        data: pixels(11),
        tags: {
          65420: { type: 4, values: [1] },
          65421: { type: 11, values: [20] },
          65427: 'SLIDE-SMITH-0042',
          65449: '[NDP.S/N]=12345\r\nBarcode=SMITH',
        },
      },
      {
        data: pixels(22),
        tags: {
          65420: { type: 4, values: [1] },
          65421: { type: 11, values: [-1] },
        },
      },
      {
        data: pixels(33),
        tags: {
          65420: { type: 4, values: [1] },
          65421: { type: 11, values: [-2] },
        },
      },
    ]);
    const { file, removed } = await clean(original, 'slide.ndpi');

    expect(picture(file, 0)).toEqual(pixels(11));
    expect(isZero(picture(file, 1))).toBe(true); // the macro photo shows the label
    expect(picture(file, 2)).toEqual(pixels(33)); // the map of tissue is kept
    const tags = readTags(file);
    expect(tags[0].has(65420)).toBe(true);
    expect(tags[0].has(65421)).toBe(true);
    expect(tags[0].has(65427)).toBe(false);
    expect(file.includes('SMITH')).toBe(false);
    expect(removed).toEqual(
      expect.arrayContaining(['NDPI comments', 'NDPI slide label']),
    );
  });

  it('cleans a big-endian BigTIFF with SubIFD levels, EXIF and XMP', async () => {
    const original = new Writer(false, true).file([
      {
        tiled: true,
        data: pixels(11),
        tags: {
          270: 'Patient: SMITH JOHN, MRN 12345',
          700: {
            type: 1,
            values: [...Buffer.from('<x:xmpmeta>SMITH</x:xmpmeta>')],
          },
        },
        exif: { 36867: '2025:01:02 03:04:05', 37510: 'SMITH' },
        sub: [
          {
            tiled: true,
            data: pixels(12),
            tags: { 254: { type: 4, values: [1] }, 270: 'MRN 12345' },
          },
        ],
      },
      { data: pixels(22), tags: {} }, // an untiled overview photo
    ]);
    const { file, removed } = await clean(original, 'big.tif');

    expect(picture(file, 0)).toEqual(pixels(11));
    expect(isZero(picture(file, 1))).toBe(true);
    const tags = readTags(file);
    expect(tags[0].has(270)).toBe(false);
    expect(tags[0].has(700)).toBe(false);
    expect(tags[0].has(34665)).toBe(false);
    expect(tags[2].get(254)).toEqual([1]); // the SubIFD level, still linked
    expect(tags[2].has(270)).toBe(false);
    expect(picture(file, 2)).toEqual(pixels(12));
    for (const text of ['SMITH', '12345', '2025:']) {
      expect(file.includes(text)).toBe(false);
    }
    expect(removed).toEqual(
      expect.arrayContaining(['EXIF', 'ImageDescription', 'XMP']),
    );
  });

  it('refuses files that are not TIFF or whose structure is broken', async () => {
    await expect(
      clean(Buffer.from('not a slide at all'), 'text.tif'),
    ).rejects.toThrow(new SlideError('The slide is not a TIFF file'));
    const looped = new Writer(true, false).file([
      { data: pixels(1), tags: {} },
    ]);
    const first = looped.readUInt32LE(4);
    const n = looped.readUInt16LE(first);
    looped.writeUInt32LE(first, first + 2 + n * 12); // the IFD points to itself
    await expect(clean(looped, 'loop.tif')).rejects.toThrow(
      /damaged or incomplete/,
    );
    const truncated = new Writer(true, false).file([
      {
        tiled: true,
        data: pixels(1),
        tags: { 270: 'a description long enough' },
      },
    ]);
    await expect(
      clean(truncated.subarray(0, truncated.length - 20), 'short.tif'),
    ).rejects.toThrow(/damaged or incomplete/);
  });

  it('keeps only numeric scan values of an Aperio description', () => {
    expect(
      cleanAperioDescription(
        'Aperio Image Library v12\r\n100x100 JPEG/RGB Q=70|AppMag = 40|MPP = 0.2527|Filename = 2026-ABC|ScanScope ID = SS1|Left = 25.6',
      ),
    ).toBe('Aperio Image Library|AppMag = 40|MPP = 0.2527|Left = 25.6');
    expect(
      cleanAperioDescription('Aperio Image Library v12\r\nmacro 1280x431'),
    ).toBe('Aperio Image Library\r\nmacro');
  });
});
