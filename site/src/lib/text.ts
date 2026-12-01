// An answer as text with its links: answers are shown as text, never as HTML.
export interface Part {
  text: string;
  href?: string;
}

const URL_RE = /https?:\/\/[^\s<>"'()]+/g;

export function parts(text: string): Part[] {
  const found: Part[] = [];
  let last = 0;
  for (const match of text.matchAll(URL_RE)) {
    // a sentence may end right after the link
    const href = match[0].replace(/[.,;:!?]+$/, '');
    const start = match.index;
    if (start > last) found.push({ text: text.slice(last, start) });
    found.push({ text: href, href });
    last = start + href.length;
  }
  if (last < text.length) found.push({ text: text.slice(last) });
  return found;
}
