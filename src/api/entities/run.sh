#!/bin/bash

# The image already has the packages. Reinstall only if package-lock.json changed since it was built
# (the stamp is a copy of the lock file the packages were installed from).
if ! cmp -s package-lock.json node_modules/.installed-lock.json; then
  npm install --no-audit --no-fund && cp package-lock.json node_modules/.installed-lock.json
fi

# Same for the Prisma client and the schema it was generated from
if ! cmp -s prisma/schema.prisma node_modules/.generated-schema.prisma; then
  npx prisma generate && cp prisma/schema.prisma node_modules/.generated-schema.prisma
fi

if [ "$USE_DEV_MODE" = "true" ];
  then npm run start:dev;
  else npm run start;
fi