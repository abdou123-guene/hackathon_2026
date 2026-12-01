-- À exécuter une fois dans la base Alwaysdata (phpPgAdmin ou psql)
CREATE EXTENSION IF NOT EXISTS postgis;
-- Les tables auc_simulation et communes_sicoval sont créées par scripts/import.sh (ogr2ogr).
-- Vérification après import :
-- SELECT COUNT(*), SUM(ha) FROM auc_simulation;      -- attendu : 1040 lignes, ~311.6 ha
-- SELECT COUNT(*) FROM communes_sicoval;
-- Recommandé : un utilisateur en lecture seule pour l'appli
-- GRANT SELECT ON auc_simulation, communes_sicoval TO utilisateur_lecture;
