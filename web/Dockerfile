FROM node:20-alpine

WORKDIR /app

RUN corepack enable && corepack prepare pnpm@9 --activate

COPY package.json ./
RUN pnpm install

COPY app ./app
COPY components ./components
COPY lib ./lib
COPY middleware.ts ./
COPY next-env.d.ts ./
COPY next.config.mjs ./
COPY postcss.config.mjs ./
COPY tailwind.config.ts ./
COPY tsconfig.json ./

EXPOSE 3000

CMD ["pnpm", "dev"]
