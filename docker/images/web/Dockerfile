FROM node:22-alpine

WORKDIR /usr/src/app

RUN apk add bash

# run.sh comes from docker/images/web (the "image" build context)
COPY --from=image run.sh ../run.sh
RUN sed -i 's/\r$//' ../run.sh && chmod +x ../run.sh

# Install the app's packages while building, so Docker caches them and a start doesn't have to
COPY package.json package-lock.json ./
RUN npm install --no-audit --no-fund && cp package-lock.json node_modules/.installed-lock.json

CMD ../run.sh
