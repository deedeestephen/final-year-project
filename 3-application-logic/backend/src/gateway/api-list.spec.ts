import type { RouteAccess } from './access/access-matrix';
import { toApiList, type ApiDocument } from './api-list';

const doc: ApiDocument = {
  paths: {
    '/api/v1/health': {
      get: { tags: ['health'], responses: { '200': { description: 'Alive' } } },
    },
    '/api/v1/patients/{id}/records': {
      post: {
        tags: ['clinical'],
        summary: 'Record a screening visit',
        parameters: [{ name: 'id', in: 'path', required: true }],
        requestBody: {
          content: {
            'application/json': {
              schema: { $ref: '#/components/schemas/RecordDto' },
            },
          },
        },
        responses: {
          '200': { description: 'Same clientUuid already recorded' },
          '201': {
            description: 'Recorded',
            content: {
              'application/json': {
                schema: { $ref: '#/components/schemas/RecordView' },
              },
            },
          },
        },
      },
    },
    '/api/v1/patients': {
      get: {
        tags: ['patients'],
        parameters: [
          { name: 'page', in: 'query', schema: { default: 1 } },
          { name: 'mrn', in: 'query', required: true, description: 'Exact' },
        ],
        responses: {
          '200': {
            description: 'Found',
            content: {
              'application/json': {
                schema: {
                  type: 'array',
                  items: { $ref: '#/components/schemas/RecordView' },
                },
              },
            },
          },
        },
      },
    },
    '/api/v1/patients/{id}/slides': {
      post: {
        tags: ['imaging'],
        requestBody: {
          content: {
            'multipart/form-data': {
              schema: {
                type: 'object',
                properties: {
                  stain: { type: 'string', example: 'H&E' },
                  file: {
                    type: 'string',
                    format: 'binary',
                    description: 'The slide',
                  },
                },
                required: ['file'],
              },
            },
          },
        },
        responses: { '201': { description: 'Stored' } },
      },
    },
    '/api/v1/auth/refresh': {
      post: {
        tags: ['auth'],
        requestBody: {
          content: {
            'application/json': {
              schema: {
                type: 'object',
                properties: { refreshToken: { type: 'string' } },
              },
            },
          },
        },
        responses: { '200': { description: 'Rotated' } },
      },
    },
  },
  components: {
    schemas: {
      RecordDto: {
        type: 'object',
        properties: {
          encounterDate: { type: 'string', format: 'date' },
          psaNgMl: { type: 'number', example: 6.8, description: 'Total PSA' },
          dreFinding: { type: 'string', enum: ['NORMAL', 'NODULAR'] },
          notes: { type: 'string' },
        },
        required: ['encounterDate', 'dreFinding'],
      },
      RecordView: { type: 'object' },
    },
  },
};

const route = (
  method: string,
  path: string,
  extra: Partial<RouteAccess>,
): RouteAccess => ({
  method,
  path,
  access: 'permission',
  permissions: [],
  defaultRoles: [],
  passwordChangePending: false,
  authRateLimited: false,
  ...extra,
});

const routes: RouteAccess[] = [
  route('GET', '/api/v1/health', { access: 'public' }),
  route('POST', '/api/v1/patients/:id/records', {
    permissions: ['clinical:create'],
    defaultRoles: ['CLINICIAN'],
  }),
];

describe('toApiList', () => {
  const text = toApiList(doc, routes);

  it('counts every request and lists the areas in a fixed order', () => {
    expect(text).toContain('3. THE BACKEND API: 5 requests');
    const order = [
      '[health]',
      '[auth]',
      '[patients]',
      '[clinical]',
      '[imaging]',
    ].map((tag) => text.indexOf(tag));
    expect(order).toEqual([...order].sort((a, b) => a - b));
  });

  it('says who may call each request, from the route rules', () => {
    expect(text).toContain(
      'GET {{baseUrl}}/api/v1/health\n  Who: anyone, no token',
    );
    expect(text).toContain('Who: CLINICIAN (permission clinical:create)');
    // A route the rules do not know points to the access matrix.
    expect(text).toContain('Who: see docs/access-matrix.md');
  });

  it('gives a JSON body with required fields and examples, then every field', () => {
    expect(text).toContain(
      [
        '  Body (JSON):',
        '    {',
        '      "encounterDate": "2026-09-20",',
        '      "psaNgMl": 6.8,',
        '      "dreFinding": "NORMAL"',
        '    }',
      ].join('\n'),
    );
    expect(text).toContain('    dreFinding: NORMAL | NODULAR, required');
    expect(text).toContain('    psaNgMl: number, optional - Total PSA');
    expect(text).toContain('    notes: string, optional');
  });

  it('fills a body that has no required field, so it is never empty', () => {
    expect(text).toContain('"refreshToken": "<refreshToken>"');
  });

  it('lists form-data fields, query values and every success code', () => {
    expect(text).toContain('    file: file, required - The slide');
    expect(text).toContain('    mrn [required] - Exact');
    expect(text).toContain('    page (default 1)');
    expect(text).toMatch(
      /Success: 201, RecordView \(Recorded\)\n {2}Success: 200, no body/,
    );
    expect(text).toContain('Success: 200, list of RecordView (Found)');
  });
});
