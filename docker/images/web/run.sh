#!/bin/bash

# The image already has the packages. Reinstall only if package-lock.json changed since it was built
# (the stamp is a copy of the lock file the packages were installed from).
if ! cmp -s package-lock.json node_modules/.installed-lock.json; then
  npm install --no-audit --no-fund && cp package-lock.json node_modules/.installed-lock.json
fi

export REACT_APP_API_ENTITIES_URL=$API_ENTITIES_URL
export REACT_APP_API_GIS_URL=$API_GIS_URL
export REACT_APP_API_GRAPHQL_URL=$API_GRAPHQL_URL
export REACT_APP_API_PROC_URL=$API_PROC_URL

if [ $USE_DEV_MODE = "true" ];
  then
    npm run start;
  else
    npm run build;
    node server $WEB_PORT;
fi