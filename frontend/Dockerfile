FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-alpine
WORKDIR /app
COPY --from=build /app/dist/frontend ./dist/frontend
COPY --from=build /app/package*.json ./
ENV PORT=4000
CMD ["node", "dist/frontend/server/server.mjs"]