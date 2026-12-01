import { describe, expect, it } from 'vitest';
import { messages } from './sse';

function stream(chunks: string[]): ReadableStream<Uint8Array<ArrayBuffer>> {
  const encoder = new TextEncoder();
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
      controller.close();
    },
  });
}

async function all(chunks: string[]) {
  const found = [];
  for await (const m of messages(stream(chunks))) found.push(m);
  return found;
}

describe('messages', () => {
  it('reads events split across chunks', async () => {
    expect(await all(['event: sources\nda', 'ta: []\n\nevent: delta\n', 'data: "Hi"\n', '\n'])).toEqual([
      { event: 'sources', data: '[]' },
      { event: 'delta', data: '"Hi"' },
    ]);
  });

  it('skips pings and joins data lines', async () => {
    expect(await all([': ping\n\ndata: a\r\ndata: b\r\n\r\n'])).toEqual([{ event: 'message', data: 'a\nb' }]);
  });

  it('drops an event the stream cut off', async () => {
    expect(await all(['event: delta\ndata: "Hi"\n'])).toEqual([]);
  });

  it('splits a multibyte letter only between chunks, not inside it', async () => {
    const bytes = new TextEncoder().encode('data: "Привіт"\n\n');
    const body = new ReadableStream<Uint8Array<ArrayBuffer>>({
      start(controller) {
        controller.enqueue(bytes.slice(0, 9));
        controller.enqueue(bytes.slice(9));
        controller.close();
      },
    });
    const found = [];
    for await (const m of messages(body)) found.push(m);
    expect(found).toEqual([{ event: 'message', data: '"Привіт"' }]);
  });
});
