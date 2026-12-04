FROM node:26.13.1-bookworm-slim AS base

ENV NEXT_TELEMETRY_DISABLED=1

WORKDIR /app


# Stage 1: Install dependencies
FROM base AS dependencies

COPY package.json package-lock.json ./

RUN npm ci --include=dev


# Stage 2: Build the application
FROM base AS builder

COPY --from=dependencies /app/node_modules ./node_modules
COPY . .

ENV NODE_ENV=production

RUN mkdir -p public \
    && npm run build


# Stage 3: Production runtime
FROM base AS runner

ENV NODE_ENV=production \
    HOSTNAME=0.0.0.0 \
    PORT=3000

RUN mkdir -p .next \
    && chown node:node .next

COPY --from=builder --chown=node:node \
    /app/public ./public

COPY --from=builder --chown=node:node \
    /app/.next/standalone ./

COPY --from=builder --chown=node:node \
    /app/.next/static ./.next/static

USER node

EXPOSE 3000

CMD ["node", "server.js"]
