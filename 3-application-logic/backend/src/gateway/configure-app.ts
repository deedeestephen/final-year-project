import { VersioningType } from '@nestjs/common';
import type { NestExpressApplication } from '@nestjs/platform-express';
import helmet from 'helmet';
import {
  bodyParserErrorMiddleware,
  rejectDeepJson,
  requestIdMiddleware,
} from './http/http-middleware';
import type { AppConfig } from '../config/app-config';

export const API_PREFIX = 'api';

/**
 * HTTP-level gateway configuration shared by `main.ts` and the e2e tests,
 * so tests exercise exactly what production serves. Routes live under /api/v{n}.
 * TLS 1.3 is terminated by the reverse proxy in front of this process
 * (see infrastructure/); HSTS is set here.
 */
export function configureApp(
  app: NestExpressApplication,
  config: AppConfig,
): void {
  app.use(requestIdMiddleware);
  app.setGlobalPrefix(API_PREFIX);
  app.enableVersioning({ type: VersioningType.URI, defaultVersion: '1' });

  app.use(
    helmet({
      hsts: { maxAge: 31_536_000, includeSubDomains: true },
      frameguard: { action: 'deny' },
      contentSecurityPolicy: {
        directives: {
          defaultSrc: ["'none'"],
          frameAncestors: ["'none'"],
          // Swagger UI (non-production only) needs its own assets and inline styles.
          ...(config.apiDocsEnabled
            ? {
                defaultSrc: ["'self'"],
                styleSrc: ["'self'", "'unsafe-inline'"],
                imgSrc: ["'self'", 'data:'],
              }
            : {}),
        },
      },
    }),
  );

  app.enableCors({
    origin: config.corsOrigins.length > 0 ? config.corsOrigins : false,
    methods: ['GET', 'POST', 'PATCH', 'PUT', 'DELETE'],
    allowedHeaders: [
      'Authorization',
      'Content-Type',
      'X-Request-Id',
      'Idempotency-Key',
      'X-Client',
    ],
    exposedHeaders: [
      'X-Request-Id',
      'Retry-After',
      'X-RateLimit-Limit',
      'X-RateLimit-Remaining',
    ],
    // Only for the allow-listed origins (the admin web app), so the browser
    // may send the HttpOnly refresh cookie to /auth routes. Off when closed.
    credentials: config.corsOrigins.length > 0,
    maxAge: 600,
  });

  app.useBodyParser('json', {
    limit: config.jsonBodyLimit,
    verify: rejectDeepJson,
  });
  app.useBodyParser('urlencoded', {
    limit: config.jsonBodyLimit,
    extended: false,
  });
  app.use(bodyParserErrorMiddleware);

  if (config.trustProxy) app.set('trust proxy', 1);
  app.enableShutdownHooks();
}
