# The page of the demo: a Next.js app that shows the river of a place and asks
# the API of demo/api.py for everything it shows.
#
#   docker build -t glofas-ewds-web:local demo/web
FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:24-alpine
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    HOSTNAME=0.0.0.0 \
    PORT=3008 \
    GLOFAS_EWDS_API=http://api:8008
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY --from=build /app/public ./public
USER node
EXPOSE 3008
CMD ["node", "server.js"]
