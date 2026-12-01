import { describe, expect, it } from 'vitest';
import { en } from './en';
import { uk } from './uk';

function keys(value: unknown, prefix = ''): string[] {
  if (typeof value !== 'object' || value === null) return [prefix];
  return Object.entries(value).flatMap(([k, v]) => keys(v, prefix ? `${prefix}.${k}` : k));
}

describe('dictionaries', () => {
  it('have the same keys', () => {
    expect(keys(uk)).toEqual(keys(en));
  });

  it('have no empty strings', () => {
    for (const dict of [en, uk]) {
      for (const key of keys(dict)) {
        const value = key.split('.').reduce<unknown>((o, k) => (o as Record<string, unknown>)[k], dict);
        expect(value, key).not.toBe('');
      }
    }
  });
});
