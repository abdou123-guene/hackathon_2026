#!/usr/bin/env bash
# Charge les 2 gpkg dans PostGIS (Alwaysdata). Nécessite GDAL (ogr2ogr) : installé avec QGIS / OSGeo4W.
# Placer simulation_AUc.gpkg et communes_sicoval.gpkg dans ./data puis : bash scripts/import.sh
set -euo pipefail
set -a; source .env; set +a
CONN="PG:host=$PGHOST port=$PGPORT dbname=$PGDATABASE user=$PGUSER password=$PGPASSWORD"
OPTS="-t_srs EPSG:4326 -nlt PROMOTE_TO_MULTI -lco GEOMETRY_NAME=geom -lco FID=id -overwrite"

ogr2ogr -f PostgreSQL "$CONN" data/simulation_AUc.gpkg simulation_AUc -nln auc_simulation $OPTS
ogr2ogr -f PostgreSQL "$CONN" data/communes_sicoval.gpkg communes_sicoval -nln communes_sicoval $OPTS
echo "Import terminé."
