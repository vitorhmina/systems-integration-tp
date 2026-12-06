FROM node:22-alpine

WORKDIR /usr/src/app

RUN apk add bash openssl
RUN npm install nodemon -g
RUN npm install knex -g

CMD (sed -i 's/\r$//' ./run.sh) ; (chmod +x ./run.sh) ; ./run.sh