# TECH RADAR web image: build the SPA, serve it with nginx and proxy /api.
FROM node:22-bookworm-slim AS build
WORKDIR /web
# The canonical/og:url base must be known at build time: prerendering has no
# browser origin to read, and `http://web` inside the container would otherwise
# end up in every <link rel=canonical>.
ARG VITE_PUBLIC_BASE_URL
ENV VITE_PUBLIC_BASE_URL=$VITE_PUBLIC_BASE_URL
# The unfinished testing channel is hidden unless a build asks for it; nginx
# build args cannot be changed at runtime, so this is baked into the bundle.
ARG VITE_FEATURE_TESTING=true
ENV VITE_FEATURE_TESTING=$VITE_FEATURE_TESTING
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
