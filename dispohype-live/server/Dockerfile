# Build from the dispohype-live/ folder:  docker build -f server/Dockerfile .
FROM node:22-alpine
WORKDIR /app
COPY server/package.json server/package-lock.json ./server/
RUN cd server && npm ci --omit=dev
COPY server ./server
COPY public ./public
RUN cd server && node scripts/vendor.js
USER node
ENV NODE_ENV=production HOST=127.0.0.1 PORT=8787 TRUST_PROXY=1
CMD ["node", "server/server.js"]
