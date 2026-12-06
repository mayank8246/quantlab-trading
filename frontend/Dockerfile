FROM node:24-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
ARG BACKEND_URL=http://api:8001
ENV BACKEND_URL=$BACKEND_URL
RUN npm run build

FROM node:24-alpine
WORKDIR /app
ENV NODE_ENV=production BACKEND_URL=http://api:8001
COPY --from=build /app ./
USER node
EXPOSE 3000
CMD ["npm", "run", "start", "--", "--port", "3000"]
