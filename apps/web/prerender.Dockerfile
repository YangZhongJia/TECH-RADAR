# Prerender image: build the SPA, then render the public routes with a real
# browser so crawlers see HTML rather than the empty shell.
FROM node:22-bookworm-slim AS build
WORKDIR /web
ARG VITE_PUBLIC_BASE_URL
ENV VITE_PUBLIC_BASE_URL=$VITE_PUBLIC_BASE_URL
COPY package.json package-lock.json* ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM mcr.microsoft.com/playwright:v1.55.0-jammy
WORKDIR /app
COPY --from=build /web/dist ./dist
COPY --from=build /web/node_modules/playwright-core ./node_modules/playwright-core
COPY --from=build /web/scripts/prerender.mjs ./prerender.mjs
ENV PRERENDER_BASE_URL=http://web
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
# Refresh the shared volume with the new assets first, render, then write the
# rendered HTML over them.
CMD ["sh", "-c", "cp -a /app/dist/. /html/ && node /app/prerender.mjs && cp -a /app/dist/. /html/"]
