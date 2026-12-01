import { describe, expect, it } from 'vitest';
import { parts } from './text';

describe('parts', () => {
  it('turns links into parts of their own', () => {
    expect(parts('Write to me: https://devspace.pp.ua/#contact.')).toEqual([
      { text: 'Write to me: ' },
      { text: 'https://devspace.pp.ua/#contact', href: 'https://devspace.pp.ua/#contact' },
      { text: '.' },
    ]);
  });

  it('leaves text without links whole', () => {
    expect(parts('I work at BeFund.')).toEqual([{ text: 'I work at BeFund.' }]);
  });

  it('links only http and https', () => {
    expect(parts('javascript:alert(1)')).toEqual([{ text: 'javascript:alert(1)' }]);
  });
});
