// Cloudflare Turnstile token for a new session. The script loads on the first question, not with the page,
// and the widget shows itself only if Cloudflare wants the visitor to click.
const SCRIPT = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';

interface Options {
  sitekey: string;
  language: string;
  theme: 'light' | 'dark';
  appearance: 'interaction-only';
  callback: (token: string) => void;
  'error-callback': (code: string) => void;
  'timeout-callback': () => void;
}

declare global {
  interface Window {
    turnstile?: {
      render: (container: HTMLElement, options: Options) => string;
      remove: (widget: string) => void;
    };
  }
}

let loading: Promise<void> | undefined;

function load(): Promise<void> {
  loading ??= new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = SCRIPT;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => {
      loading = undefined;
      script.remove();
      reject(new Error('turnstile script'));
    };
    document.head.append(script);
  });
  return loading;
}

export async function solve(container: HTMLElement, sitekey: string, language: string): Promise<string> {
  await load();
  const turnstile = window.turnstile!;
  const theme = document.documentElement.dataset['theme'] === 'light' ? 'light' : 'dark';
  let widget = '';
  try {
    return await new Promise<string>((resolve, reject) => {
      widget = turnstile.render(container, {
        sitekey,
        language,
        theme,
        appearance: 'interaction-only',
        callback: resolve,
        'error-callback': (code) => reject(new Error(`turnstile ${code}`)),
        'timeout-callback': () => reject(new Error('turnstile timeout')),
      });
    });
  } finally {
    // a token is good for one session; the next one renders a fresh widget
    if (widget) turnstile.remove(widget);
  }
}
