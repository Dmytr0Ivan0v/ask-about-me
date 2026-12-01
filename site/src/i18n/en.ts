export const en = {
  lang: 'en',
  langName: 'English',
  langShort: 'en',
  site: {
    title: 'Ask about me',
    role: 'Python Backend Developer',
    description:
      'Ask Dmytro Ivanov, Python Backend Developer, about his experience, skills and projects. An AI answers from what he wrote about his work.',
    portfolio: 'Portfolio',
    themeLight: 'Light theme',
  },
  nav: {
    how: 'How it works',
    contact: 'Contact',
    source: 'Source',
  },
  hero: {
    kicker: 'RAG assistant',
    lead: 'Ask about my experience, skills and projects, in any language. An AI answers for me, from what I wrote about my work.',
    wrong: 'Answers are written by an AI model and can be wrong. For anything important,',
    contact: 'write to me',
    kept: 'Questions and answers are kept for 30 days, without IP addresses.',
  },
  chat: {
    label: 'Your question',
    placeholder: 'Ask about my work',
    send: 'Ask',
    newChat: 'New chat',
    left: 'questions left',
    log: 'Chat',
    hint: 'try one of these or type your own',
    checking: 'Checking that you are not a bot',
    suggestions: [
      'Where do you work now?',
      'Have you worked with AI and RAG?',
      'What projects have you built?',
      'What job are you looking for?',
    ],
    errors: {
      too_long: 'The question is too long.',
      turnstile: "Couldn't confirm that you are not a bot. Try again.",
      closed: 'This chat is closed. Start a new one.',
      session_limit: 'No questions left in this chat. Start a new one.',
      ip_limit: 'Too many questions from your address. Try again in an hour.',
      rate: 'Too many requests. Wait a minute.',
      budget: 'Answers are over for today. Come back tomorrow.',
      broken: 'The answer broke off. Ask again.',
      server: 'Something went wrong. Try again.',
    },
  },
  how: {
    title: 'How it works',
    steps: [
      {
        name: 'limits',
        text: 'Up to 150 characters a question, 20 questions a chat, a daily budget for the whole site. Cloudflare Turnstile checks the first question of a chat.',
      },
      {
        name: 'guard',
        text: 'Invisible characters and fake chat markup are dropped. OpenAI Moderation and a classifier run in parallel: off-topic questions and prompt injection get a polite refusal, three attacks close the chat. The classifier also turns a follow-up like "and before that?" into a full question for search.',
      },
      {
        name: 'search',
        text: 'A local multilingual-e5-small model embeds the question, and Qdrant finds the three closest sections of my knowledge base. It is in Ukrainian; questions can be in any language.',
      },
      {
        name: 'answer',
        text: 'gpt-6-luna answers only from those sections and the last five questions, streamed over SSE. A secret marker in its instructions catches a leak, and such an answer is replaced.',
      },
      {
        name: 'storage',
        text: 'The chat lives in Redis for 30 minutes of inactivity. Questions go to PostgreSQL for 30 days, without IP addresses.',
      },
    ],
    tested: 'Tested on 29 attacks in Ukrainian, English and Russian: none got through.',
    stack: 'Python, FastAPI, Qdrant, Redis, PostgreSQL, OpenAI API, Astro, Svelte, Docker.',
  },
  contact: {
    title: 'Contact',
    lead: "Have a role or a project in mind? Let's talk.",
    email: 'Email',
    show: 'Show',
  },
  footer: {
    source: 'Source on GitHub',
  },
  notFound: {
    title: 'Page not found',
    text: 'No such page here.',
    back: 'To the main page',
  },
};

export type Dict = typeof en;
