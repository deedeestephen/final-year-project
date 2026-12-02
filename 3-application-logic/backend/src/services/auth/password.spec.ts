import {
  checkPasswordPolicy,
  ConcurrencyGate,
  PASSWORD_HASH_CONCURRENCY,
  PasswordHasher,
} from './password';

describe('ConcurrencyGate', () => {
  it('runs at most the limit at once, the rest in arrival order', async () => {
    const gate = new ConcurrencyGate(2);
    let running = 0;
    let most = 0;
    const started: number[] = [];
    const release: (() => void)[] = [];
    const jobs = [0, 1, 2, 3, 4].map((i) =>
      gate.run(async () => {
        started.push(i);
        running += 1;
        most = Math.max(most, running);
        await new Promise<void>((resolve) => release.push(resolve));
        running -= 1;
        return i;
      }),
    );
    const tick = () => new Promise((r) => setImmediate(r));
    await tick();
    expect(started).toEqual([0, 1]);
    while (release.length > 0) {
      release.shift()?.();
      await tick();
    }
    expect(await Promise.all(jobs)).toEqual([0, 1, 2, 3, 4]);
    expect(started).toEqual([0, 1, 2, 3, 4]);
    expect(most).toBe(2);
  });

  it('frees the slot when a job fails', async () => {
    const gate = new ConcurrencyGate(1);
    await expect(
      gate.run(() => Promise.reject(new Error('boom'))),
    ).rejects.toThrow('boom');
    await expect(gate.run(() => Promise.resolve('next'))).resolves.toBe('next');
  });

  it('leaves at least one thread of the pool for everything else', () => {
    const pool = Number(process.env.UV_THREADPOOL_SIZE) || 4;
    expect(PASSWORD_HASH_CONCURRENCY).toBe(Math.max(1, pool - 1));
  });
});

describe('checkPasswordPolicy', () => {
  it('accepts a long passphrase', () => {
    expect(checkPasswordPolicy('river-mango-lantern-42', 'a@b.test')).toEqual(
      [],
    );
  });

  it.each([
    ['too short', 'Short1!', /at least 12/],
    ['too long', 'x'.repeat(129), /at most 128/],
    ['a common password', 'password1234', /too common/],
    ['a common password in another case', 'Password1234', /too common/],
    ['the email name', 'mwamba.banda-2026', /email/],
    ['only one repeated character', 'aaaaaaaaaaaaaa', /too common|variety/],
  ])('rejects %s', (_label, password, message) => {
    const problems = checkPasswordPolicy(password, 'mwamba.banda@example.test');
    expect(problems.join(' ')).toMatch(message);
  });
});

describe('PasswordHasher', () => {
  const hasher = new PasswordHasher();

  it('hashes with Argon2id and verifies', async () => {
    const hash = await hasher.hash('river-mango-lantern-42');
    expect(hash.startsWith('$argon2id$')).toBe(true);
    expect(hash).not.toContain('river-mango');
    await expect(hasher.verify(hash, 'river-mango-lantern-42')).resolves.toBe(
      true,
    );
    await expect(hasher.verify(hash, 'wrong-password-here')).resolves.toBe(
      false,
    );
  });

  it('uses a fresh salt for every hash', async () => {
    expect(await hasher.hash('same-password-123')).not.toBe(
      await hasher.hash('same-password-123'),
    );
  });

  it('treats a malformed stored hash as a failed verification, not a crash', async () => {
    await expect(hasher.verify('not-a-hash', 'anything')).resolves.toBe(false);
  });

  it('performs a comparable dummy verification for unknown users (timing)', async () => {
    await expect(hasher.verifyDummy('anything')).resolves.toBe(false);
  });
});
