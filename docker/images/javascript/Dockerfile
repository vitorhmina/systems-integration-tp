FROM node:22-alpine

WORKDIR /usr/src/app

RUN apk add bash openssl
RUN npm install nodemon -g

# Install packages and generate the Prisma client while building, so Docker caches them.
# The stamps record what they were built from, so run.sh only redoes them after a change.
COPY package.json package-lock.json ./
COPY prisma ./prisma
RUN npm install --no-audit --no-fund && cp package-lock.json node_modules/.installed-lock.json \
    && npx prisma generate && cp prisma/schema.prisma node_modules/.generated-schema.prisma

CMD (sed -i 's/\r$//' ./run.sh) ; (chmod +x ./run.sh) ; ./run.sh
