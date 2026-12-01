FROM node:24.22-alpine AS build
WORKDIR /ask/site
COPY site/package.json site/package-lock.json site/.npmrc ./
RUN npm ci
COPY site/ ./
# public by design: the widget key ends up in every page
ARG TURNSTILE_SITE_KEY
RUN npm run build
# .gz next to each text file for gzip_static; fonts are compressed already
RUN find dist -type f -size +1k \( -name '*.html' -o -name '*.js' -o -name '*.css' -o -name '*.svg' \) -exec gzip -9 -k {} +

FROM nginx:1.30-alpine
COPY deploy/nginx/site.conf /etc/nginx/conf.d/default.conf
COPY deploy/nginx/security-headers.conf deploy/nginx/api-proxy.conf /etc/nginx/snippets/
COPY --from=build /ask/site/dist /usr/share/nginx/html
