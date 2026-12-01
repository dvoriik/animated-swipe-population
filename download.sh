#!/usr/bin/env bash
# Stáhne vstupní data z ČSÚ (Registr sčítacích obvodů a budov – RSO).
set -euo pipefail
mkdir -p data/raw
BASE="https://geodata.csu.gov.cz/server/rest/services/Hosted/Open_data_RSO/FeatureServer"

# Budovy s číslem domovním (~2,8 mil. bodů, atribut budobyev = počet obyvatel v budově), ~220 MB
curl -L --fail -o data/raw/rso_budovy.zip \
  "https://geodata.csu.gov.cz/as/data/distribuce/Hosted/Open_data_RSO/FeatureServer/2/gpkg.zip"
unzip -o -q data/raw/rso_budovy.zip -d data/raw

# Hranice státu (vrstva 10) a krajů (vrstva 13) ve WGS84, mírně generalizované
curl -L --fail -o data/stat.geojson \
  "$BASE/10/query?where=1%3D1&outFields=*&outSR=4326&maxAllowableOffset=0.0005&f=geojson"
curl -L --fail -o data/kraje.geojson \
  "$BASE/13/query?where=1%3D1&outFields=*&outSR=4326&maxAllowableOffset=0.0005&f=geojson"
