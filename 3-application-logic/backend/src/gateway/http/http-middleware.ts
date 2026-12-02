import { BadRequestException, PayloadTooLargeException } from '@nestjs/common';
import type { NextFunction, Request, Response } from 'express';
import { resolveRequestId } from '../logging/logger-options';

/**
 * Assigns the request id before anything else runs, so even requests that
 * never reach a route (404 outside /api, parser errors) carry one.
 */
export function requestIdMiddleware(
  req: Request & { id?: string },
  res: Response,
  next: NextFunction,
): void {
  req.id = resolveRequestId(req, res);
  next();
}

/** Far deeper than any request of this API needs (a sync batch is about 5 levels). */
export const MAX_JSON_DEPTH = 32;

/**
 * body-parser `verify` hook: refuses JSON nested deeper than MAX_JSON_DEPTH
 * before it is parsed. The validation pipe walks a body recursively, so a body
 * nested tens of thousands of levels deep (still under the size limit) would
 * overflow its stack and end as a 500. One pass over the bytes; brackets
 * inside strings do not count.
 */
export function rejectDeepJson(
  _req: unknown,
  _res: unknown,
  buf: Buffer,
): void {
  let depth = 0;
  let inString = false;
  for (let i = 0; i < buf.length; i++) {
    const c = buf[i];
    if (inString) {
      // A backslash escapes the next character; a quote ends the string.
      if (c === 0x5c) {
        i++;
      } else if (c === 0x22) {
        inString = false;
      }
    } else if (c === 0x22) {
      inString = true;
    } else if (c === 0x7b || c === 0x5b) {
      if (++depth > MAX_JSON_DEPTH) {
        throw Object.assign(new Error('JSON nested too deeply'), {
          type: 'entity.too.deep',
          status: 400,
        });
      }
    } else if (c === 0x7d || c === 0x5d) {
      depth--;
    }
  }
}

/**
 * Translates body-parser failures into typed HTTP exceptions. Without this,
 * Nest turns every JSON SyntaxError into a generic BadRequest and the
 * MALFORMED_JSON code is lost.
 */
export function bodyParserErrorMiddleware(
  err: unknown,
  _req: Request,
  _res: Response,
  next: NextFunction,
): void {
  const type = (err as { type?: unknown } | null)?.type;
  if (type === 'entity.parse.failed') {
    next(
      new BadRequestException({
        code: 'MALFORMED_JSON',
        message: 'Request body is not valid JSON',
      }),
    );
    return;
  }
  if (type === 'entity.too.deep') {
    next(
      new BadRequestException({
        code: 'JSON_TOO_DEEP',
        message: `Request body is nested more than ${MAX_JSON_DEPTH} levels deep`,
      }),
    );
    return;
  }
  if (type === 'entity.too.large') {
    next(
      new PayloadTooLargeException({
        code: 'PAYLOAD_TOO_LARGE',
        message: 'Request body is too large',
      }),
    );
    return;
  }
  next(err);
}
