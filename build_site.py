#!/usr/bin/env python3
"""
Construit le site statique (dossier ./site) pour GitHub Pages, sans base de données.
- lit data/simulation_AUc.gpkg (Lambert-93) et le convertit en WGS84
- récupère les contours des communes du Sicoval (geo.api.gouv.fr), ou data/communes.geojson s'il existe
- copie index.html et chiffres_cles.json
Uniquement la bibliothèque standard Python (rien à installer).
"""
import json, math, os, shutil, sqlite3, struct, sys, urllib.request

GPKG = "data/simulation_AUc.gpkg"
COMMUNES_LOCAL = "data/communes.geojson"
CODE_EPCI = "243100633"  # Sicoval
SORTIE = "site"

# ---------- Lambert-93 (EPSG:2154) -> WGS84 ----------
A = 6378137.0
E = math.sqrt(0.00669438002290)
def _m(p): return math.cos(p) / math.sqrt(1 - E * E * math.sin(p) ** 2)
def _t(p):
    s = E * math.sin(p)
    return math.tan(math.pi / 4 - p / 2) / ((1 - s) / (1 + s)) ** (E / 2)
_p1, _p2, _p0 = map(math.radians, (44.0, 49.0, 46.5))
_N = (math.log(_m(_p1)) - math.log(_m(_p2))) / (math.log(_t(_p1)) - math.log(_t(_p2)))
_F = _m(_p1) / (_N * _t(_p1) ** _N)
_R0 = A * _F * _t(_p0) ** _N
_L0 = math.radians(3.0)

def l93_to_wgs84(x, y):
    dx, dy = x - 700000.0, _R0 - (y - 6600000.0)
    rho = math.copysign(math.hypot(dx, dy), _N)
    t = (rho / (A * _F)) ** (1 / _N)
    lon = math.atan2(dx, dy) / _N + _L0
    lat = math.pi / 2 - 2 * math.atan(t)
    for _ in range(10):
        s = E * math.sin(lat)
        lat = math.pi / 2 - 2 * math.atan(t * ((1 - s) / (1 + s)) ** (E / 2))
    return math.degrees(lon), math.degrees(lat)

# ---------- lecture des géométries GeoPackage (WKB) ----------
def lire_wkb(b, o=0):
    """Retourne (liste de polygones, nouvel offset). Polygone = liste d'anneaux = liste de (x, y)."""
    bo = "<" if b[o] == 1 else ">"
    t = struct.unpack_from(bo + "I", b, o + 1)[0]
    o += 5
    base = (t & 0xFFFF) % 1000
    dim = 2 + (1 if (t & 0x80000000 or (t & 0xFFFF) // 1000 in (1, 3)) else 0) \
            + (1 if (t & 0x40000000 or (t & 0xFFFF) // 1000 in (2, 3)) else 0)
    if base == 3:
        n = struct.unpack_from(bo + "I", b, o)[0]; o += 4
        anneaux = []
        for _ in range(n):
            k = struct.unpack_from(bo + "I", b, o)[0]; o += 4
            pts = []
            for _ in range(k):
                v = struct.unpack_from(bo + "d" * dim, b, o); o += 8 * dim
                pts.append((v[0], v[1]))
            anneaux.append(pts)
        return [anneaux], o
    if base == 6:
        n = struct.unpack_from(bo + "I", b, o)[0]; o += 4
        polys = []
        for _ in range(n):
            p, o = lire_wkb(b, o)
            polys += p
        return polys, o
    raise ValueError("type de géométrie non géré : %d" % t)

def geom_gpkg(blob):
    flags = blob[3]
    env = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[(flags >> 1) & 7]
    return lire_wkb(blob, 8 + env)[0]

# ---------- simplification (Douglas-Peucker) ----------
def dp(pts, tol):
    if len(pts) < 3: return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    dmax, imax = -1, 0
    for i in range(1, len(pts) - 1):
        x, y = pts[i]
        d = abs(dy * (x - x1) - dx * (y - y1)) / L if L else math.hypot(x - x1, y - y1)
        if d > dmax: dmax, imax = d, i
    if dmax <= tol: return [pts[0], pts[-1]]
    return dp(pts[:imax + 1], tol)[:-1] + dp(pts[imax:], tol)

def anneau(pts, tol, nd=5):
    fermé = pts[0] == pts[-1]
    q = dp(pts[:-1] if fermé else pts, tol)
    q = [(round(x, nd), round(y, nd)) for x, y in q]
    if len(q) < 3: return None
    return [list(p) for p in q + [q[0]]]

def polys_en_geojson(polys, tol):
    out = []
    for p in polys:
        rings = [anneau(r, tol) for r in p]
        if rings[0] is None: continue
        out.append([r for r in rings if r])
    if not out: return None
    return {"type": "MultiPolygon", "coordinates": out}

# ---------- 1. zones AUc ----------
def construire_auc():
    c = sqlite3.connect(GPKG)
    couche = c.execute("select table_name from gpkg_contents where data_type='features'").fetchone()[0]
    geom = c.execute("select column_name from gpkg_geometry_columns where table_name=?", (couche,)).fetchone()[0]
    feats = []
    for blob, insee, ha, tc, ti in c.execute(
            f'select "{geom}", INSEE_COM, ha, tC_ha, tC_imper from "{couche}"'):
        if ha is None or ha < 0.001: continue  # éclats négligeables
        polys = [[[l93_to_wgs84(x, y) for x, y in r] for r in p] for p in geom_gpkg(blob)]
        g = polys_en_geojson(polys, 0.000015)  # ~1,5 m
        if not g: continue
        perte100 = ha * max((tc or 0) - (ti or 0), 0) * 44 / 12 if tc is not None and ti is not None else 0.0
        feats.append({"type": "Feature", "geometry": g,
                      "properties": {"insee": insee, "ha": round(ha, 3), "p100": round(perte100, 2)}})
    return {"type": "FeatureCollection", "features": feats}

# ---------- 2. communes ----------
def construire_communes():
    if os.path.exists(COMMUNES_LOCAL):
        data = json.load(open(COMMUNES_LOCAL, encoding="utf-8"))
        print("Communes lues dans", COMMUNES_LOCAL)
    else:
        urls = [
            f"https://geo.api.gouv.fr/communes?codeEpci={CODE_EPCI}&fields=nom,code&format=geojson&geometry=contour",
            f"https://geo.api.gouv.fr/epcis/{CODE_EPCI}/communes?fields=nom,code&format=geojson&geometry=contour",
        ]
        data = None
        for u in urls:
            try:
                with urllib.request.urlopen(u, timeout=60) as r:
                    d = json.load(r)
                if d.get("features"):
                    data = d; print("Communes téléchargées :", u); break
            except Exception as e:
                print("Échec", u, e)
        if data is None:
            sys.exit("Impossible d'obtenir les communes. Déposer un fichier data/communes.geojson (champs code, nom).")
    feats = []
    for f in data["features"]:
        p = f["properties"]
        code = str(p.get("code") or p.get("INSEE_COM") or p.get("insee"))
        g = f["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        polys = [[[tuple(pt[:2]) for pt in r] for r in poly] for poly in polys]
        gj = polys_en_geojson(polys, 0.00003)  # ~3 m
        feats.append({"type": "Feature", "geometry": gj,
                      "properties": {"insee": code, "nom": p.get("nom") or p.get("NOM") or code}})
    return {"type": "FeatureCollection", "features": feats}

def ecrire(chemin, obj):
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    print(chemin, round(os.path.getsize(chemin) / 1024), "Ko")

if __name__ == "__main__":
    shutil.rmtree(SORTIE, ignore_errors=True)
    os.makedirs(SORTIE + "/data")
    auc = construire_auc()
    com = construire_communes()
    codes = {f["properties"]["insee"] for f in com["features"]}
    manquants = {f["properties"]["insee"] for f in auc["features"]} - codes
    if manquants: print("ATTENTION : codes INSEE AUc absents des communes :", sorted(manquants))
    ecrire(SORTIE + "/data/auc.json", auc)
    ecrire(SORTIE + "/data/communes.json", com)
    cles = "data/chiffres_cles.json" if os.path.exists("data/chiffres_cles.json") else "chiffres_cles.json"
    shutil.copy(cles, SORTIE + "/data/chiffres_cles.json")
    shutil.copy("index.html", SORTIE + "/index.html")
    open(SORTIE + "/.nojekyll", "w").close()
    print("Site prêt dans", SORTIE)
