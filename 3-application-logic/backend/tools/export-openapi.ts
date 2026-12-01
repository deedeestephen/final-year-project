/**
 * Writes the OpenAPI 3.0 document to 2-api-gateway/openapi/openapi.json, and
 * the same API as a plain-text list for Insomnia or Postman to
 * 2-api-gateway/api-endpoints.txt.
 *   npm run openapi:export         write both files
 *   npm run openapi:check          fail if a committed file is out of date
 * No database connection is made: clients connect lazily and are never used.
 */
import { generateKeyPairSync, randomBytes } from 'node:crypto';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { Module } from '@nestjs/common';
import { DiscoveryModule, NestFactory } from '@nestjs/core';
import type { NestExpressApplication } from '@nestjs/platform-express';
import { AppModule } from '../src/app.module';
import { loadConfig } from '../src/config/app-config';
import { collectRoutes } from '../src/gateway/access/access-matrix';
import { toApiList, type ApiDocument } from '../src/gateway/api-list';
import { configureApp } from '../src/gateway/configure-app';
import { buildOpenApiDocument } from '../src/gateway/openapi';
import { repoRoot } from '../src/config/repo-root';

// The API contract lives with the API gateway layer.
const GATEWAY = path.join(repoRoot(), '2-api-gateway');
const TARGET = path.join(GATEWAY, 'openapi', 'openapi.json');
const LIST = path.join(GATEWAY, 'api-endpoints.txt');

/** The app plus route discovery, to read each route's access rule. */
@Module({ imports: [AppModule, DiscoveryModule] })
class ExportModule {}

async function main(): Promise<void> {
  // Placeholder connection strings: only needed to satisfy config validation.
  process.env.NODE_ENV = 'test';
  process.env.DATABASE_URL ??=
    'postgresql://openapi:openapi@127.0.0.1:1/openapi';
  process.env.MONGO_URL ??= 'mongodb://openapi:openapi@127.0.0.1:1/openapi';
  if (!process.env.JWT_PRIVATE_KEY_BASE64) {
    const keys = generateKeyPairSync('ed25519', {
      privateKeyEncoding: { type: 'pkcs8', format: 'pem' },
      publicKeyEncoding: { type: 'spki', format: 'pem' },
    });
    process.env.JWT_PRIVATE_KEY_BASE64 = Buffer.from(keys.privateKey).toString(
      'base64',
    );
    process.env.JWT_PUBLIC_KEY_BASE64 = Buffer.from(keys.publicKey).toString(
      'base64',
    );
  }
  process.env.FIELD_ENCRYPTION_KEY_BASE64 ??=
    randomBytes(32).toString('base64');
  process.env.FIELD_HMAC_KEY_BASE64 ??= randomBytes(32).toString('base64');

  const app = await NestFactory.create<NestExpressApplication>(ExportModule, {
    logger: false,
    bodyParser: false,
  });
  configureApp(app, loadConfig(process.env));
  await app.init();
  const doc = buildOpenApiDocument(app);
  const json = `${JSON.stringify(doc, null, 2)}\n`;
  const list = toApiList(doc as unknown as ApiDocument, collectRoutes(app));
  await app.close();

  const outputs: [file: string, text: string][] = [
    [TARGET, json],
    [LIST, list],
  ];
  if (process.argv.includes('--check')) {
    for (const [file, text] of outputs) {
      const name = path.relative(repoRoot(), file).replace(/\\/g, '/');
      const current = existsSync(file)
        ? readFileSync(file, 'utf8').replace(/\r\n/g, '\n')
        : '';
      if (current !== text) {
        console.error(`${name} is out of date. Run: npm run openapi:export`);
        process.exitCode = 1;
      } else {
        console.log(`${name} is up to date.`);
      }
    }
    return;
  }
  for (const [file, text] of outputs) {
    writeFileSync(file, text);
    console.log(`Wrote ${file}`);
  }
}

void main().catch((err: unknown) => {
  console.error(err);
  process.exitCode = 1;
});
