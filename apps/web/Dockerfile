# TECH RADAR web image: build the SPA, serve it with nginx and proxy /api.
FROM node:22-bookworm-slim AS build
WORKDIR /web
COPY package.json package-lock.json* ./
# `npm ci` installs exactly the lockfile, so a server build cannot drift from
# the versions that were verified locally.
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY --from=build /web/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
