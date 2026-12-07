FROM node:22-alpine
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build
CMD ["sh", "-c", "echo frontend dist is in /src/dist"]
