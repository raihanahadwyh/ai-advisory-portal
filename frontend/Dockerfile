FROM node:22-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts
COPY . .
RUN npm run build

FROM node:22-slim
WORKDIR /app
COPY --from=build /app/.output .output
USER node
ENV HOST=0.0.0.0 PORT=3000
CMD ["node", ".output/server/index.mjs"]
