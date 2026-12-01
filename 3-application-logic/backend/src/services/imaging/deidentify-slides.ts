/*
 * De-identified copies of whole-slide images for Model 4 (NFR-10): TIFF and
 * BigTIFF, including Aperio SVS and Hamamatsu NDPI files.
 *
 * A slide file can identify the patient in two ways: a photo of the glass slide's
 * paper label (the "label" and "macro" pictures stored next to the scan), and text
 * in its tags (file name, date, scanner user, barcode, comments). The copy is
 * changed in place, at the same length, so a slide of several gigabytes never has
 * to be held in memory:
 * - the label and macro pictures are blanked (their bytes set to zero);
 * - every tag that is not needed to decode the picture is removed and its value
 *   zeroed, including EXIF, GPS and XMP blocks and vendor tags;
 * - an Aperio description is rewritten with only its first word and numeric scan
 *   values (magnification, microns per pixel), which readers use to find the
 *   pyramid; every other description is removed.
 * A file whose structure cannot be read is not copied: it stays available to
 * clinicians but is never sent to the AI, with the reason recorded.
 *
 * What this cannot do: if the scanner photographed the label as part of the scan
 * itself, it stays in the picture.
 */
import { open, type FileHandle } from 'node:fs/promises';

/** Largest slide sent to the AI (the AI service accepts 2 GB per slide). */
export const MAX_AI_SLIDE_BYTES = 2 * 1024 * 1024 * 1024;

/** The slide cannot be de-identified; the message is shown to the user. */
export class SlideError extends Error {}

export interface CleanSlide {
  /** Names of what was removed or blanked (never values), for the audit log. */
  removed: string[];
}

/** Bytes per value of each TIFF field type (TIFF 6.0 and BigTIFF). */
const TYPE_SIZES: Record<number, number> = {
  1: 1, // BYTE
  2: 1, // ASCII
  3: 2, // SHORT
  4: 4, // LONG
  5: 8, // RATIONAL
  6: 1, // SBYTE
  7: 1, // UNDEFINED
  8: 2, // SSHORT
  9: 4, // SLONG
  10: 8, // SRATIONAL
  11: 4, // FLOAT
  12: 8, // DOUBLE
  13: 4, // IFD
  16: 8, // LONG8
  17: 8, // SLONG8
  18: 8, // IFD8
};

const IMAGE_DESCRIPTION = 270;
const STRIP_OFFSETS = 273;
const STRIP_BYTE_COUNTS = 279;
const TILE_WIDTH = 322;
const TILE_OFFSETS = 324;
const TILE_BYTE_COUNTS = 325;
const SUB_IFDS = 330;
const NDPI_FORMAT_FLAG = 65420;
const NDPI_SOURCE_LENS = 65421;

/** Tags kept: only what is needed to decode the picture and find its levels. */
const KEPT_TAGS = new Set([
  254, // NewSubfileType
  255, // SubfileType
  256, // ImageWidth
  257, // ImageLength
  258, // BitsPerSample
  259, // Compression
  262, // PhotometricInterpretation
  266, // FillOrder
  273, // StripOffsets
  274, // Orientation
  277, // SamplesPerPixel
  278, // RowsPerStrip
  279, // StripByteCounts
  280, // MinSampleValue
  281, // MaxSampleValue
  282, // XResolution
  283, // YResolution
  284, // PlanarConfiguration
  296, // ResolutionUnit
  301, // TransferFunction
  317, // Predictor
  318, // WhitePoint
  319, // PrimaryChromaticities
  320, // ColorMap
  322, // TileWidth
  323, // TileLength
  324, // TileOffsets
  325, // TileByteCounts
  330, // SubIFDs
  338, // ExtraSamples
  339, // SampleFormat
  340, // SMinSampleValue
  341, // SMaxSampleValue
  347, // JPEGTables
  512, // JPEGProc (old-style JPEG)
  513, // JPEGInterchangeFormat
  514, // JPEGInterchangeFormatLength
  515, // JPEGRestartInterval
  517, // JPEGLosslessPredictors
  518, // JPEGPointTransforms
  519, // JPEGQTables
  520, // JPEGDCTables
  521, // JPEGACTables
  529, // YCbCrCoefficients
  530, // YCbCrSubSampling
  531, // YCbCrPositioning
  532, // ReferenceBlackWhite
  32997, // ImageDepth
  32998, // TileDepth
  34675, // ICC colour profile
  NDPI_FORMAT_FLAG,
  NDPI_SOURCE_LENS, // magnification of each level; -1 is the macro picture
  65422, // NDPI X offset from the slide centre
  65423, // NDPI Y offset
  65424, // NDPI Z offset (focal plane)
  65426, // NDPI McuStarts (where each JPEG block starts)
  65432, // NDPI McuStartsHighBytes
]);

/** Names for the audit log; other removed tags are logged by number. */
const TAG_NAMES: Record<number, string> = {
  269: 'DocumentName',
  270: 'ImageDescription',
  271: 'Make',
  272: 'Model',
  285: 'PageName',
  305: 'Software',
  306: 'DateTime',
  315: 'Artist',
  316: 'HostComputer',
  700: 'XMP',
  33432: 'Copyright',
  33723: 'IPTC',
  34377: 'Photoshop',
  34665: 'EXIF',
  34853: 'GPS',
  37724: 'ImageSourceData',
  40965: 'Interoperability',
  65427: 'NDPI slide label',
  65442: 'NDPI scanner serial number',
  65449: 'NDPI comments',
};

/** Tags that point to a block of more tags (EXIF, GPS, interoperability). */
const POINTER_TAGS = new Set([34665, 34853, 40965]);

/** Numeric Aperio values kept in the rewritten description. */
const APERIO_KEYS = new Set([
  'AppMag',
  'MPP',
  'StripeWidth',
  'OriginalWidth',
  'OriginalHeight',
  'Originalheight',
  'Left',
  'Top',
  'LineCameraSkew',
  'LineAreaXOffset',
  'LineAreaYOffset',
  'Focus Offset',
  'Filtered',
  'Exposure Time',
  'Exposure Scale',
  'Gamma',
]);

/** Most IFDs read; a real slide has a few dozen. */
const MAX_IFDS = 4096;
/** Most entries in one IFD. */
const MAX_ENTRIES = 1024;
/** Most strips or tiles blanked in one label or macro picture. */
const MAX_BLOCKS = 1_000_000;
/** Longest description read. */
const MAX_DESCRIPTION = 1024 * 1024;
/** Classic NDPI files past 4 GB use offsets that do not fit the TIFF format. */
const NDPI_MAX_BYTES = 2 ** 32;

interface Entry {
  tag: number;
  type: number;
  count: number;
  /** Where the value is: inside the entry, or the offset it points to. */
  valueAt: number;
  valueBytes: number;
  inline: boolean;
}

interface Ifd {
  at: number;
  entries: Entry[];
  /** Where the next IFD of the chain is (0 for the last, and for SubIFDs). */
  next: number;
  /** True for IFDs in the main chain; false for SubIFDs (reduced levels). */
  main: boolean;
  /** Position in the main chain (SubIFDs come after it). */
  index: number;
}

type Kind = 'aperio' | 'ndpi' | 'generic';

class TiffFile {
  private constructor(
    private readonly fh: FileHandle,
    readonly size: number,
    readonly little: boolean,
    readonly big: boolean,
  ) {}

  static async open(fh: FileHandle): Promise<TiffFile> {
    const size = (await fh.stat()).size;
    const head = await read(fh, 0, Math.min(16, size));
    if (head.length < 8) throw new SlideError('The slide is not a TIFF file');
    const order = head.toString('latin1', 0, 2);
    if (order !== 'II' && order !== 'MM') {
      throw new SlideError('The slide is not a TIFF file');
    }
    const little = order === 'II';
    const magic = little ? head.readUInt16LE(2) : head.readUInt16BE(2);
    if (magic !== 42 && magic !== 43) {
      throw new SlideError('The slide is not a TIFF file');
    }
    return new TiffFile(fh, size, little, magic === 43);
  }

  get offsetSize(): number {
    return this.big ? 8 : 4;
  }

  get entrySize(): number {
    return this.big ? 20 : 12;
  }

  async bytes(at: number, length: number): Promise<Buffer> {
    if (at < 0 || length < 0 || at + length > this.size) {
      throw new SlideError('The slide file is damaged or incomplete');
    }
    return read(this.fh, at, length);
  }

  uint(buf: Buffer, at: number, size: number): number {
    switch (size) {
      case 1:
        return buf.readUInt8(at);
      case 2:
        return this.little ? buf.readUInt16LE(at) : buf.readUInt16BE(at);
      case 4:
        return this.little ? buf.readUInt32LE(at) : buf.readUInt32BE(at);
      default: {
        const v = this.little
          ? buf.readBigUInt64LE(at)
          : buf.readBigUInt64BE(at);
        if (v > BigInt(Number.MAX_SAFE_INTEGER)) {
          throw new SlideError('The slide file is damaged or incomplete');
        }
        return Number(v);
      }
    }
  }

  putUint(buf: Buffer, at: number, size: number, value: number): void {
    if (size === 2) {
      if (this.little) buf.writeUInt16LE(value, at);
      else buf.writeUInt16BE(value, at);
    } else if (size === 4) {
      if (this.little) buf.writeUInt32LE(value, at);
      else buf.writeUInt32BE(value, at);
    } else if (this.little) {
      buf.writeBigUInt64LE(BigInt(value), at);
    } else {
      buf.writeBigUInt64BE(BigInt(value), at);
    }
  }

  async firstIfd(): Promise<number> {
    const head = await this.bytes(0, this.big ? 16 : 8);
    if (this.big) {
      if (this.uint(head, 4, 2) !== 8 || this.uint(head, 6, 2) !== 0) {
        throw new SlideError('The slide is not a TIFF file');
      }
      return this.uint(head, 8, 8);
    }
    return this.uint(head, 4, 4);
  }

  /** The entries of the IFD at `at`, and where the next IFD is. */
  async readIfd(at: number): Promise<{ entries: Entry[]; next: number }> {
    const countSize = this.big ? 8 : 2;
    const count = this.uint(await this.bytes(at, countSize), 0, countSize);
    if (count === 0 || count > MAX_ENTRIES) {
      throw new SlideError('The slide file is damaged or incomplete');
    }
    const block = await this.bytes(
      at + countSize,
      count * this.entrySize + this.offsetSize,
    );
    const entries: Entry[] = [];
    for (let i = 0; i < count; i++) {
      const e = i * this.entrySize;
      const tag = this.uint(block, e, 2);
      const type = this.uint(block, e + 2, 2);
      const n = this.uint(block, e + 4, this.offsetSize);
      const typeSize = TYPE_SIZES[type];
      if (typeSize === undefined) {
        throw new SlideError('The slide has a tag of a type that is not TIFF');
      }
      const valueBytes = n * typeSize;
      const fieldAt = at + countSize + e + 4 + this.offsetSize;
      const inline = valueBytes <= this.offsetSize;
      const valueAt = inline
        ? fieldAt
        : this.uint(block, e + 4 + this.offsetSize, this.offsetSize);
      if (!inline && valueAt + valueBytes > this.size) {
        throw new SlideError('The slide file is damaged or incomplete');
      }
      entries.push({ tag, type, count: n, valueAt, valueBytes, inline });
    }
    const next = this.uint(block, count * this.entrySize, this.offsetSize);
    return { entries, next };
  }

  /** A numeric array value (SHORT, LONG, LONG8, IFD, IFD8 or FLOAT). */
  async numbers(e: Entry): Promise<number[]> {
    const size = TYPE_SIZES[e.type];
    if (e.count > MAX_BLOCKS) {
      throw new SlideError('The slide file is damaged or incomplete');
    }
    const buf = await this.bytes(e.valueAt, e.valueBytes);
    const out: number[] = [];
    for (let i = 0; i < e.count; i++) {
      if (e.type === 11) {
        out.push(this.little ? buf.readFloatLE(i * 4) : buf.readFloatBE(i * 4));
      } else if ([3, 4, 13, 16, 18].includes(e.type)) {
        out.push(this.uint(buf, i * size, size));
      } else {
        throw new SlideError('The slide file is damaged or incomplete');
      }
    }
    return out;
  }

  async text(e: Entry): Promise<string> {
    if (e.type !== 2 || e.valueBytes > MAX_DESCRIPTION) return '';
    return (await this.bytes(e.valueAt, e.valueBytes))
      .toString('latin1')
      .replace(/\0+$/, '');
  }

  async write(at: number, data: Buffer): Promise<void> {
    if (at < 0 || at + data.length > this.size) {
      throw new SlideError('The slide file is damaged or incomplete');
    }
    await this.fh.write(data, 0, data.length, at);
  }

  /** Sets `length` bytes from `at` to zero, in chunks. */
  async zero(at: number, length: number): Promise<void> {
    if (at < 0 || length < 0 || at + length > this.size) {
      throw new SlideError('The slide file is damaged or incomplete');
    }
    const chunk = Buffer.alloc(Math.min(length, 1 << 20));
    for (let done = 0; done < length; done += chunk.length) {
      const n = Math.min(chunk.length, length - done);
      await this.fh.write(chunk, 0, n, at + done);
    }
  }
}

async function read(
  fh: FileHandle,
  at: number,
  length: number,
): Promise<Buffer> {
  const buf = Buffer.alloc(length);
  const { bytesRead } = await fh.read(buf, 0, length, at);
  if (bytesRead !== length) {
    throw new SlideError('The slide file is damaged or incomplete');
  }
  return buf;
}

/** Every IFD: the main chain, and the SubIFDs (reduced levels) it points to. */
async function readIfds(tiff: TiffFile): Promise<Ifd[]> {
  const ifds: Ifd[] = [];
  const seen = new Set<number>();
  const visit = (at: number) => {
    if (seen.has(at) || seen.size >= MAX_IFDS) {
      throw new SlideError('The slide file is damaged or incomplete');
    }
    seen.add(at);
  };
  let at = await tiff.firstIfd();
  if (at === 0) throw new SlideError('The slide file is damaged or incomplete');
  while (at !== 0) {
    visit(at);
    const { entries, next } = await tiff.readIfd(at);
    ifds.push({ at, entries, next, main: true, index: ifds.length });
    at = next;
  }
  for (let i = 0; i < ifds.length; i++) {
    const sub = find(ifds[i], SUB_IFDS);
    if (!sub) continue;
    for (const offset of await tiff.numbers(sub)) {
      // Each SubIFD is one reduced level; its own `next` link is kept as it is.
      if (offset === 0 || seen.has(offset)) continue;
      visit(offset);
      const { entries, next } = await tiff.readIfd(offset);
      ifds.push({ at: offset, entries, next, main: false, index: ifds.length });
    }
  }
  return ifds;
}

const find = (ifd: Ifd, tag: number) => ifd.entries.find((e) => e.tag === tag);

async function slideKind(tiff: TiffFile, first: Ifd): Promise<Kind> {
  if (find(first, NDPI_FORMAT_FLAG)) return 'ndpi';
  const description = find(first, IMAGE_DESCRIPTION);
  if (description && (await tiff.text(description)).startsWith('Aperio ')) {
    return 'aperio';
  }
  return 'generic';
}

/** Whether an IFD is the label or macro picture (the paper label of the slide). */
async function isLabelPicture(
  tiff: TiffFile,
  kind: Kind,
  ifd: Ifd,
): Promise<boolean> {
  const description = find(ifd, IMAGE_DESCRIPTION);
  const text = description ? await tiff.text(description) : '';
  const tiled = find(ifd, TILE_WIDTH) !== undefined;
  if (kind === 'aperio') {
    // As OpenSlide reads them: the description's second line names the picture,
    // and every untiled picture after the thumbnail (the second) is a label or macro.
    return (
      /^(label|macro)\b/.test(text.split(/\r?\n/)[1]?.trim() ?? '') ||
      (ifd.main && ifd.index > 1 && !tiled)
    );
  }
  if (kind === 'ndpi') {
    const lens = find(ifd, NDPI_SOURCE_LENS);
    return lens !== undefined && (await tiff.numbers(lens))[0] === -1;
  }
  // Other slides: a picture named label, macro, barcode or overview, or any
  // picture in the main chain after the first that is not tiled (the levels of a
  // pyramidal slide are tiled; label and overview photos usually are not).
  if (/\b(label|macro|barcode|overview)\b/i.test(text)) return true;
  return ifd.main && ifd.index > 0 && !tiled;
}

/** Sets the picture data of an IFD to zero (every strip or tile). */
async function blankPicture(tiff: TiffFile, ifd: Ifd): Promise<void> {
  const tiled = find(ifd, TILE_OFFSETS);
  const offsets = tiled ?? find(ifd, STRIP_OFFSETS);
  const counts = find(ifd, tiled ? TILE_BYTE_COUNTS : STRIP_BYTE_COUNTS);
  if (!offsets || !counts) {
    throw new SlideError(
      'The slide has a label picture whose data could not be found',
    );
  }
  const at = await tiff.numbers(offsets);
  const length = await tiff.numbers(counts);
  if (at.length !== length.length) {
    throw new SlideError('The slide file is damaged or incomplete');
  }
  for (let i = 0; i < at.length; i++) await tiff.zero(at[i], length[i]);
}

/**
 * The Aperio description with only what readers need: its first word (which is
 * how readers recognise an Aperio slide), whether it is the label or macro
 * picture, and numeric scan values such as AppMag and MPP.
 */
export function cleanAperioDescription(text: string): string {
  const [head, ...pairs] = text.split('|');
  const second = head.split(/\r?\n/)[1]?.trim() ?? '';
  const picture = /^(label|macro)\b/.exec(second)?.[1];
  const kept = pairs
    .map((p) => /^\s*([^=]+?)\s*=\s*(.*?)\s*$/.exec(p))
    .filter(
      (m): m is RegExpExecArray =>
        m !== null &&
        APERIO_KEYS.has(m[1]) &&
        /^-?\d+(\.\d+)?(e-?\d+)?$/i.test(m[2]),
    )
    .map((m) => `${m[1]} = ${m[2]}`);
  return [
    `Aperio Image Library${picture ? `\r\n${picture}` : ''}`,
    ...kept,
  ].join('|');
}

/** Zeroes a block of tags pointed to by an EXIF, GPS or interoperability tag. */
async function zeroPointedBlock(
  tiff: TiffFile,
  at: number,
  depth: number,
): Promise<void> {
  if (at === 0 || at >= tiff.size || depth > 2) return;
  let ifd: { entries: Entry[] };
  try {
    ifd = await tiff.readIfd(at);
  } catch {
    return; // nothing readable there: the pointer itself is removed anyway
  }
  for (const e of ifd.entries) {
    if (POINTER_TAGS.has(e.tag) && [4, 13, 16, 18].includes(e.type)) {
      await zeroPointedBlock(tiff, (await tiff.numbers(e))[0], depth + 1);
    }
    if (!e.inline) await tiff.zero(e.valueAt, e.valueBytes);
  }
  const countSize = tiff.big ? 8 : 2;
  await tiff.zero(
    at,
    countSize + ifd.entries.length * tiff.entrySize + tiff.offsetSize,
  );
}

/** Rewrites an IFD in place with only `kept` entries; the freed bytes are zeroed. */
async function rewriteIfd(
  tiff: TiffFile,
  ifd: Ifd,
  kept: Entry[],
  next: number,
): Promise<void> {
  const countSize = tiff.big ? 8 : 2;
  const raw = await tiff.bytes(
    ifd.at + countSize,
    ifd.entries.length * tiff.entrySize,
  );
  const out = Buffer.alloc(
    countSize + ifd.entries.length * tiff.entrySize + tiff.offsetSize,
  );
  tiff.putUint(out, 0, countSize, kept.length);
  kept.forEach((e, i) => {
    const from = ifd.entries.indexOf(e) * tiff.entrySize;
    raw.copy(out, countSize + i * tiff.entrySize, from, from + tiff.entrySize);
  });
  tiff.putUint(
    out,
    countSize + kept.length * tiff.entrySize,
    tiff.offsetSize,
    next,
  );
  await tiff.write(ifd.at, out);
}

/** De-identifies the slide file at `path` in place; throws SlideError if it cannot. */
export async function deidentifySlideFile(path: string): Promise<CleanSlide> {
  const fh = await open(path, 'r+');
  try {
    const tiff = await TiffFile.open(fh);
    const ifds = await readIfds(tiff);
    const kind = await slideKind(tiff, ifds[0]);
    if (kind === 'ndpi' && !tiff.big && tiff.size > NDPI_MAX_BYTES) {
      throw new SlideError('NDPI slides larger than 4 GB are not supported');
    }
    const removed = new Set<string>();
    // Decide everything before changing anything: blanking reads the original tags.
    const labels: Ifd[] = [];
    for (const ifd of ifds) {
      if (await isLabelPicture(tiff, kind, ifd)) labels.push(ifd);
    }
    for (const ifd of labels) {
      await blankPicture(tiff, ifd);
      removed.add('Label or macro picture');
    }
    for (const ifd of ifds) {
      const kept: Entry[] = [];
      let description: { entry: Entry; text: string } | null = null;
      for (const e of ifd.entries) {
        if (KEPT_TAGS.has(e.tag)) {
          kept.push(e);
        } else if (
          kind === 'aperio' &&
          e.tag === IMAGE_DESCRIPTION &&
          e.type === 2
        ) {
          const original = await tiff.text(e);
          const text = cleanAperioDescription(original);
          if (text.length + 1 <= e.valueBytes && !e.inline) {
            kept.push(e);
            description = { entry: e, text };
            if (text !== original) removed.add('ImageDescription (part)');
          } else {
            removed.add('ImageDescription');
            if (!e.inline) await tiff.zero(e.valueAt, e.valueBytes);
          }
        } else {
          removed.add(TAG_NAMES[e.tag] ?? `tag ${e.tag}`);
          if (POINTER_TAGS.has(e.tag) && [4, 13, 16, 18].includes(e.type)) {
            await zeroPointedBlock(tiff, (await tiff.numbers(e))[0], 0);
          }
          if (!e.inline) await tiff.zero(e.valueAt, e.valueBytes);
        }
      }
      if (description) {
        // The shorter text, then zeros; the count is changed to the new length.
        const { entry, text } = description;
        const value = Buffer.alloc(entry.valueBytes);
        value.write(text, 'latin1');
        await tiff.write(entry.valueAt, value);
      }
      await rewriteIfd(tiff, ifd, kept, ifd.next);
      if (description) {
        const i = kept.indexOf(description.entry);
        const countSize = tiff.big ? 8 : 2;
        const field = Buffer.alloc(tiff.offsetSize);
        tiff.putUint(
          field,
          0,
          tiff.offsetSize,
          Math.max(description.text.length + 1, tiff.offsetSize + 1),
        );
        await tiff.write(ifd.at + countSize + i * tiff.entrySize + 4, field);
      }
    }
    return { removed: [...removed].sort() };
  } finally {
    await fh.close();
  }
}
