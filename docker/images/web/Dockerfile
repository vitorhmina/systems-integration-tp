FROM node:22-alpine

WORKDIR /usr/src/app

RUN apk add bash

COPY run.sh ..

RUN (sed -i 's/\r$//' ../run.sh) && \
    (chmod +x ../run.sh)

# run the script
CMD ../run.sh
