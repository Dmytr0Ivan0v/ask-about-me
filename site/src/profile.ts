// Who the assistant speaks for, and where the rest of the work is.
export const PROFILE = {
  name: { en: 'Dmytro Ivanov', uk: 'Дмитро Іванов' },
  handle: 'dmytro_ivanov',
  repo: 'ask-about-me',
  portfolio: 'https://devspace.pp.ua',
  source: 'https://github.com/Dmytr0Ivan0v/ask-about-me',
};

// the portfolio in the same language; its #contact section holds the email and messengers
export function portfolioUrl(lang: string): string {
  return lang === 'en' ? `${PROFILE.portfolio}/` : `${PROFILE.portfolio}/${lang}/`;
}
