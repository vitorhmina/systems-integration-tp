FROM golang:1.21.5-alpine3.19 AS base

WORKDIR /usr/src/app

# bash for run.sh, nodemon to restart on changes in dev mode
RUN apk add bash nodejs npm
RUN npm install nodemon -g

ENTRYPOINT (sed -i 's/\r$//' ./run.sh) ; (chmod +x ./run.sh) ; ./run.sh

# A service with a go.mod: download its modules and compile it once while building, so the
# module and build caches are in the image and `go run` starts quickly
FROM base AS service

COPY go.mod go.sum ./
RUN go mod download
COPY *.go ./
RUN go build -o /dev/null .
