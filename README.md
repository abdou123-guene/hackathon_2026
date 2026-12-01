# Hackathon 2026 : Sicoval, carbone des sols et zones AUc (version web)

Équivalent web de l'application Shiny `app.R` : Node/Express + PostGIS (Alwaysdata) + Leaflet.

## 1. Préparer les données
1. Dans RStudio, à la fin de `analyse_carbone_sicoval.R`, coller `scripts/export_communes_depuis_R.R` et l'exécuter
   → crée `resultats/communes_sicoval.gpkg`.
2. Copier `simulation_AUc.gpkg` et `communes_sicoval.gpkg` dans le dossier `data/`.

## 2. Base Alwaysdata
1. Créer une base PostgreSQL dans l'admin Alwaysdata, puis exécuter `sql/schema.sql` (extension PostGIS).
2. `cp .env.example .env` et remplir les identifiants (hôte `postgresql-COMPTE.alwaysdata.net`, etc.).
3. `bash scripts/import.sh` (nécessite `ogr2ogr`, fourni avec QGIS/GDAL).

## 3. Lancer en local
```
npm install
npm start      # http://localhost:3000
```

## 4. Déployer
- Sur Alwaysdata : Web > Sites > type "Node.js", commande `node server.js`, dossier = ce dépôt (clone via SSH/git),
  variables d'environnement = contenu du `.env`.
- Le fichier `.env` est ignoré par git : ne jamais le pousser.
