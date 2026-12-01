require('dotenv').config();
const express = require('express');
const path = require('path');
const { Pool } = require('pg');

const pool = new Pool({
  host: process.env.PGHOST,
  port: Number(process.env.PGPORT || 5432),
  database: process.env.PGDATABASE,
  user: process.env.PGUSER,
  password: process.env.PGPASSWORD,
  ssl: process.env.PGSSL === 'true' ? { rejectUnauthorized: false } : false,
  max: 5
});

const app = express();
app.use(express.static(path.join(__dirname, 'public')));

// Perte (tCO2e) par commune pour un taux donné (même formule que app.R) :
// surface AUc x taux x max(stock actuel - stock imperméabilisé, 0) x 44/12
const SQL_PERTE = `
  SELECT c.insee_com, c.nom,
         COALESCE(SUM(a.ha), 0) AS ha_auc,
         COALESCE(SUM(a.ha * $1::float / 100
                      * GREATEST(a.tc_ha - a.tc_imper, 0) * 44 / 12), 0) AS perte
  FROM communes_sicoval c
  LEFT JOIN auc_simulation a ON a.insee_com = c.insee_com
  GROUP BY c.insee_com, c.nom`;

const wrap = fn => (req, res) =>
  fn(req, res).catch(e => { console.error(e); res.status(500).json({ erreur: e.message }); });

// Communes (géométrie WGS84 + stocks), chargées une seule fois par le navigateur
app.get('/api/communes', wrap(async (_req, res) => {
  const { rows } = await pool.query(`
    SELECT json_build_object('type','FeatureCollection','features', COALESCE(json_agg(
      json_build_object('type','Feature',
        'geometry', ST_AsGeoJSON(ST_SimplifyPreserveTopology(geom, 0.0001))::json,
        'properties', json_build_object('insee', insee_com, 'nom', nom))), '[]'::json)) AS fc
    FROM communes_sicoval`);
  res.set('Cache-Control', 'public, max-age=3600').json(rows[0].fc);
}));

// Zones AUc (fixes)
app.get('/api/auc', wrap(async (_req, res) => {
  const { rows } = await pool.query(`
    SELECT json_build_object('type','FeatureCollection','features', COALESCE(json_agg(
      json_build_object('type','Feature',
        'geometry', ST_AsGeoJSON(ST_SimplifyPreserveTopology(geom, 0.00002))::json,
        'properties', json_build_object('ha', ha))), '[]'::json)) AS fc
    FROM auc_simulation WHERE ha > 0.001`);
  res.set('Cache-Control', 'public, max-age=3600').json(rows[0].fc);
}));

// Simulation pour un taux (0-100)
app.get('/api/simulation', wrap(async (req, res) => {
  const taux = Number(req.query.taux);
  if (!Number.isFinite(taux) || taux < 0 || taux > 100) {
    return res.status(400).json({ erreur: 'taux invalide (0 à 100)' });
  }
  const [cur, max, cles] = await Promise.all([
    pool.query(SQL_PERTE, [taux]),
    pool.query(`SELECT COALESCE(MAX(perte),1) AS m FROM (${SQL_PERTE}) t`, [100]),
    pool.query(`SELECT SUM(stock_tc_2022) AS stock, SUM(delta_tc) AS delta_tc,
                       SUM(delta_tco2e) AS delta_tco2e FROM communes_sicoval`)
  ]);
  const communes = cur.rows.map(r => ({
    insee: r.insee_com, nom: r.nom, ha_auc: Number(r.ha_auc), perte: Number(r.perte)
  }));
  res.json({
    taux,
    perte_max: Number(max.rows[0].m),
    stock_2022: Number(cles.rows[0].stock),
    delta_tc: Number(cles.rows[0].delta_tc),
    delta_tco2e: Number(cles.rows[0].delta_tco2e),
    perte_totale: communes.reduce((s, c) => s + c.perte, 0),
    communes
  });
}));

const PORT = process.env.PORT || 3000;
app.listen(PORT, process.env.IP || '0.0.0.0', () => console.log('http://localhost:' + PORT));
