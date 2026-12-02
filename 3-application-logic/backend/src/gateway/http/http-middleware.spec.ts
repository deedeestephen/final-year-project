import { BadRequestException, PayloadTooLargeException } from '@nestjs/common';
import type { Request, Response } from 'express';
import {
  bodyParserErrorMiddleware,
  MAX_JSON_DEPTH,
  rejectDeepJson,
  requestIdMiddleware,
} from './http-middleware';

describe('rejectDeepJson', () => {
  const check = (text: string) => () =>
    rejectDeepJson(undefined, undefined, Buffer.from(text));
  const nested = (n: number) => '['.repeat(n) + ']'.repeat(n);

  it(`accepts JSON nested ${MAX_JSON_DEPTH} levels deep`, () => {
    expect(check(nested(MAX_JSON_DEPTH))).not.toThrow();
    expect(check('{"a":{"b":[1,{"c":2}]},"d":[]}')).not.toThrow();
  });

  it('refuses one level more, with a type the error middleware knows', () => {
    let thrown: unknown;
    try {
      check(nested(MAX_JSON_DEPTH + 1))();
    } catch (err) {
      thrown = err;
    }
    expect(thrown).toMatchObject({ type: 'entity.too.deep', status: 400 });
    expect(check(`{"operations":${nested(100_000)}}`)).toThrow();
  });

  it('does not count brackets inside strings, even after escaped quotes', () => {
    const inside = '['.repeat(1000);
    expect(check(`{"a":"${inside}","b":"x\\"${inside}"}`)).not.toThrow();
    expect(check(`["\\\\", ${nested(MAX_JSON_DEPTH - 1)}]`)).not.toThrow();
  });
});

describe('requestIdMiddleware', () => {
  it('attaches an id to the request and the response header', () => {
    const req = { headers: {} } as Request & { id?: string };
    const setHeader = jest.fn();
    const res = { setHeader } as unknown as Response;
    const next = jest.fn();
    requestIdMiddleware(req, res, next);
    expect(req.id).toMatch(/^[0-9a-f-]{36}$/);
    expect(setHeader).toHaveBeenCalledWith('x-request-id', req.id);
    expect(next).toHaveBeenCalledWith();
  });
});

describe('bodyParserErrorMiddleware', () => {
  const run = (err: unknown) => {
    const next = jest.fn<void, [unknown?]>();
    bodyParserErrorMiddleware(err, {} as Request, {} as Response, next);
    return next.mock.calls[0][0];
  };

  it('turns a JSON parse failure into MALFORMED_JSON', () => {
    const out = run(
      Object.assign(new SyntaxError('bad'), { type: 'entity.parse.failed' }),
    );
    expect(out).toBeInstanceOf(BadRequestException);
    expect((out as BadRequestException).getResponse()).toMatchObject({
      code: 'MALFORMED_JSON',
    });
  });

  it('turns a body nested too deeply into JSON_TOO_DEEP', () => {
    const out = run(
      Object.assign(new Error('deep'), { type: 'entity.too.deep' }),
    );
    expect(out).toBeInstanceOf(BadRequestException);
    expect((out as BadRequestException).getResponse()).toMatchObject({
      code: 'JSON_TOO_DEEP',
    });
  });

  it('turns an oversize body into PayloadTooLargeException', () => {
    expect(
      run(Object.assign(new Error('too big'), { type: 'entity.too.large' })),
    ).toBeInstanceOf(PayloadTooLargeException);
  });

  it('passes unrelated errors through unchanged', () => {
    const err = new Error('other');
    expect(run(err)).toBe(err);
    expect(run(null)).toBeNull();
  });
});
