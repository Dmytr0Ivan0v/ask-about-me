// Who the assistant speaks for, where the rest of the work is and how to reach me; a null contact is not shown.
// Email, LinkedIn and Telegram are base64 of the reversed string: address scrapers read both this repository
// and the built HTML, so the browser decodes them only when the visitor clicks.
export const PROFILE = {
  name: { en: 'Dmytro Ivanov', uk: 'Дмитро Іванов' },
  handle: 'dmytro_ivanov',
  repo: 'ask-about-me',
  portfolio: 'https://devspace.pp.ua',
  source: 'https://github.com/Dmytr0Ivan0v/ask-about-me',
  github: 'https://github.com/Dmytr0Ivan0v',
  email: 'bW9jLmxpYW1nQDY4OTEwdm9uYXZpb3J0eW1k' as string | null,
  linkedin: 'ODIyYjdiNjQwLXZvbmF2aS1vcnR5bWQvbmkvbW9jLm5pZGVrbmlsLnd3dy8vOnNwdHRo' as string | null,
  telegram: 'djBuYXZpb3J0eW1kL2VtLnQvLzpzcHR0aA==' as string | null,
};

// the portfolio in the same language
export function portfolioUrl(lang: string): string {
  return lang === 'en' ? `${PROFILE.portfolio}/` : `${PROFILE.portfolio}/${lang}/`;
}
