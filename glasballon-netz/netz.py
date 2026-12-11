#!/usr/bin/env python3
"""
Tragekorb "Blume des Lebens" fuer den 5-L-Glasballon (D 180,7 mm).
Erzeugt ein druckfertiges STL fuer TPU (flexibel).

Varianten:
  python3 netz.py               -> Netz (durchbrochen), glasballon_netz.stl
  python3 netz.py geschlossen   -> geschlossener Korb mit je einer Blume des
                                   Lebens (D 80 mm) vorne und hinten,
                                   glasballon_geschlossen.stl

Aufbau:
  * Boden: klassische Blume des Lebens (19 Kreise); Fuss schmiegt sich innen
    an die Bodenrundung der Flasche, aussen 45 Grad (stuetzfrei druckbar)
  * Mantel: Blume-des-Lebens-Netz, nahtlos um den Zylinder gewickelt
  * Tragestege: senkrechte Stege vom Boden bis zum Rand (Lastpfad fuer 7 kg)
  * Rand: verstaerkter Ring auf Schulterhoehe mit Oesen fuer die Kordel

Alle Masse in mm. Parameter unten anpassen, dann:  python3 netz.py
"""
import math, sys
import numpy as np
import manifold3d as m3
from shapely.geometry import Point, box, Polygon, MultiPolygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

# ---------------- Parameter ----------------
# Flasche: Vetri Speciali "Dama Olio Pesante New 500" (5 L), Datenblatt:
#   Durchmesser 180,7 mm, Hoehe 340,5 mm, Glas 1750 g -> gefuellt ca. 6,8 kg
FLASCHE_D   = 180.7   # Aussendurchmesser Glasballon (zyl. Teil)
SPIEL       = -2.0    # Innen-D = FLASCHE_D + SPIEL (negativ = stramm; TPU 75A dehnt leicht)
# Bodenkontur der Flasche: (Hoehe ueber Standflaeche, Radius) in mm.
# Aus dem Produktfoto des Datenblatts abgenommen -> bei Bedarf nachmessen!
PROFIL = [(0.0, 58.0), (1.0, 62.5), (2.5, 65.0), (5.0, 67.2), (8.0, 68.8),
          (12.0, 70.0), (15.0, 72.2), (21.0, 76.2), (27.0, 80.1), (33.0, 82.5),
          (39.0, 84.9), (45.0, 86.4), (51.0, 88.0), (57.0, 89.6), (66.0, 90.35)]
HOEHE       = 240.0   # Gesamthoehe (Unterkante Boden -> Oberkante Rand)
WAND        = 3.0     # Wanddicke Netz
LINIE       = 3.4     # Linienbreite der Kreisboegen
N_PERIODEN  = 10      # Musterperioden rundherum (10 -> Kreisradius ~32 mm)
STEGE       = 4       # senkrechte Tragestege (= Anzahl Oesenpaare)
STEG_BREITE = 14.0
BODEN_DICKE = 3.5
BODEN_LINIE = 3.4
FUSS_HOEHE  = 8.0     # massiver Fuss: innen Flaschenkontur, aussen 45 Grad (stuetzfrei)
BAND_UNTEN  = 5.0     # massives Band ueber dem Fuss
RAND_HOEHE  = 26.0    # massiver Rand oben
RAND_DICKE  = 6.0     # Randdicke radial (verstaerkt)
OESE_D      = 7.0     # Oesen fuer Kordel (4-5 mm Kordel)
OESE_LAGE   = 12.0    # Oesenmitte unter Oberkante
OESEN_PRO_STEG = 2    # 2 Oesen je Steg -> Kordel laeuft durch beide, Last verteilt
OESE_ABSTAND = 16.0   # Abstand der Oesen eines Paares (Mitte-Mitte)
KREIS_SEG   = 96
REFINE      = 1.5
OUT         = "glasballon_netz.stl"
# --- geschlossene Variante ---
GESCHLOSSEN = len(sys.argv) > 1 and sys.argv[1].startswith("geschl")
BLUME_D     = 80.0    # Durchmesser der Blumen vorne/hinten
BLUME_LINIE = 2.6
BLUME_HOEHE = None    # Mittelpunkt ueber Unterkante; None = Mitte des geraden Teils
LUEFTUNG_D  = 12.0    # Loch mitte Boden: Luft entweicht beim Einsetzen, Wasser laeuft ab
if GESCHLOSSEN:
    SPIEL = -1.0      # geschlossene Huelle: etwas weniger stramm (Reibung)
    STEGE = 0
    OUT = "glasballon_geschlossen.stl"
OESEN_WINKEL = [0.0, 180.0] if GESCHLOSSEN else None   # Oesenpaare links/rechts
# -------------------------------------------

# ---- Profil (Innenflaeche des Netzes) als glatte Kurve ----
def _profil():
    hp, rp = np.array(PROFIL).T
    h = np.arange(0.0, HOEHE + 5, 0.05)
    rr = np.interp(h, hp, rp)
    k = np.exp(-0.5 * (np.arange(-60, 61) * 0.05 / 1.0) ** 2); k /= k.sum()   # glaetten
    rr = np.convolve(np.pad(rr, 60, mode="edge"), k, "valid")
    rr = rr * (FLASCHE_D / 2) / rp[-1] + SPIEL / 2      # auf Datenblatt-D skalieren
    ds = np.hypot(np.diff(rr), np.diff(h)); s = np.concatenate([[0], np.cumsum(ds)])
    dr = np.gradient(rr, s); dh = np.gradient(h, s)
    nn = np.hypot(dr, dh)
    return h, rr, s, dh / nn, -dr / nn        # Normale aussen (Nr, Nh)
PH, PR, PS, PNR, PNH = _profil()
R  = PR[-1]                          # Innenradius zylindrischer Teil
C  = 2 * math.pi * R
a  = C / (2 * N_PERIODEN)
r  = a * 2 / math.sqrt(3)
H_IN = HOEHE - BODEN_DICKE           # Hoehe der Flasche im Netz (ab Standflaeche)
s_at = lambda hh: float(np.interp(hh, PH, PS))
Y0 = s_at(2.0)                       # Mantel beginnt im Fuss
Y1 = s_at(H_IN)

def ring(cx, cy, rad, w, seg=KREIS_SEG):
    return Point(cx, cy).buffer(rad + w/2, seg//4).difference(
           Point(cx, cy).buffer(rad - w/2, seg//4))

def polys(g):
    if g.is_empty: return []
    return list(g.geoms) if hasattr(g, "geoms") else [g]

def blume_loecher(cx, cy, R_bl, w):
    """Klassische Blume des Lebens (19 Kreise) als Loecher; R_bl = Aussenradius."""
    rb = (R_bl - w/2) / 3.0
    centers = [(0, 0)]
    for k in range(6):
        t = math.radians(60*k + 30)
        centers += [(rb*math.cos(t), rb*math.sin(t)), (2*rb*math.cos(t), 2*rb*math.sin(t))]
        t2 = math.radians(60*k)
        centers.append((math.sqrt(3)*rb*math.cos(t2), math.sqrt(3)*rb*math.sin(t2)))
    lines = unary_union([ring(cx + x, cy + y, rb, w) for x, y in centers])
    inner = Point(cx, cy).buffer(3*rb - w/2, 64)
    return [h for h in polys(inner.difference(lines)) if h.area > 2], rb

def geschlossen_cs():
    y_lo, y_hi = Y0, Y1
    h_c = BLUME_HOEHE - BODEN_DICKE if BLUME_HOEHE else (PROFIL[-1][0] + H_IN - RAND_HOEHE) / 2
    holes = []
    for u in (C/4, 3*C/4):                       # vorne / hinten (90 / 270 Grad)
        hl, rb = blume_loecher(u, s_at(h_c), BLUME_D/2, BLUME_LINIE)
        holes += hl
    contours = [np.array(orient(box(0, y_lo, C, y_hi), 1).exterior.coords[:-1])]
    for h in holes:
        contours.append(np.array(orient(h, 1).exterior.coords[:-1])[::-1])
    print("Blumen: Mitte %.0f mm ueber Boden, Kreisradius %.1f" % (h_c + BODEN_DICKE, rb))
    return m3.CrossSection(contours), len(holes)

# ---------- Mantel (Abwicklung u in [0,C], y in [Y0,HOEHE]) ----------
def mantel_cs():
    y_lo, y_hi = Y0, Y1
    lines = []
    ncols = 2 * N_PERIODEN
    jmin = int((y_lo - 2*r) / r) - 1
    jmax = int((y_hi + 2*r) / r) + 1
    for i in range(-3, ncols + 3):
        for j in range(jmin, jmax):
            cx = i * a
            cy = j * r + (r/2 if i % 2 else 0)
            lines.append(ring(cx, cy, r, LINIE))
    lines = unary_union(lines)
    ribs = []
    for k in range(STEGE):
        u = k * C / STEGE
        for s in (-C, 0, C):
            ribs.append(box(u + s - STEG_BREITE/2, y_lo - 1, u + s + STEG_BREITE/2, y_hi + 1))
    ribs = unary_union(ribs) if ribs else Polygon()
    dom = box(-3*r, y_lo, C + 3*r, y_hi)
    holes_all = polys(dom.difference(lines).difference(ribs))
    band_lo = s_at(FUSS_HOEHE) + BAND_UNTEN
    band_hi = s_at(H_IN - RAND_HOEHE)
    holes = []
    for h in holes_all:
        if h.area < 4: continue
        minx, miny, maxx, maxy = h.bounds
        if miny < band_lo or maxy > band_hi: continue   # angeschnittene Zellen fuellen
        cx = h.representative_point().x
        cxw = cx % C
        h = h if abs(cxw - cx) < 1e-9 else \
            Polygon([(x + (cxw - cx), y) for x, y in h.exterior.coords])
        # periodisch in [0,C] zerlegen
        L = box(-1e4, -1e4, 0, 1e4); Rb = box(0, -1e4, C, 1e4); Hb = box(C, -1e4, 2e4, 1e4)
        minx, _, maxx, _ = h.bounds
        if minx < 0:
            holes += polys(h.intersection(Rb))
            holes += [Polygon([(x + C, y) for x, y in p.exterior.coords]) for p in polys(h.intersection(L))]
        elif maxx > C:
            holes += polys(h.intersection(Rb))
            holes += [Polygon([(x - C, y) for x, y in p.exterior.coords]) for p in polys(h.intersection(Hb))]
        else:
            holes.append(h)
    solid = box(0, y_lo, C, y_hi)
    contours = [np.array(orient(solid, 1).exterior.coords[:-1])]
    for h in holes:
        if h.area < 1: continue
        contours.append(np.array(orient(h, 1).exterior.coords[:-1])[::-1])  # CW = Loch
    return m3.CrossSection(contours), len(holes)

def wickeln(man):
    """Abwicklung (u,y,z) -> Zylinder, Naht verschweissen."""
    mesh = man.to_mesh()
    V = np.array(mesh.vert_properties)[:, :3].astype(np.float64)
    F = np.array(mesh.tri_verts).astype(np.int64)
    eps = 1e-3   # Mesh-Koordinaten sind float32
    on0 = np.abs(V[:, 0]) < eps
    onC = np.abs(V[:, 0] - C) < eps
    # Kappenflaechen an u=0 und u=C entfernen
    cap = (on0[F].all(1)) | (onC[F].all(1))
    F = F[~cap]
    # Vertices u=C auf u=0 abbilden
    key0 = {(round(V[i,1], 3), round(V[i,2], 3)): i for i in np.where(on0)[0]}
    remap = np.arange(len(V))
    miss = 0
    usedC = set(np.unique(F[onC[F]]).tolist())
    for i in np.where(onC)[0]:
        if i not in usedC: continue
        k = (round(V[i,1], 3), round(V[i,2], 3))
        if k in key0: remap[i] = key0[k]
        else: miss += 1
    if miss: print("WARNUNG: %d Nahtpunkte ohne Partner" % miss)
    F = remap[F]
    used = np.unique(F); newidx = -np.ones(len(V), np.int64); newidx[used] = np.arange(len(used))
    V = V[used]; F = newidx[F]
    th = V[:, 0] / R
    sv, zv = V[:, 1], V[:, 2]
    rho = np.interp(sv, PS, PR) + zv * np.interp(sv, PS, PNR)
    hz  = np.interp(sv, PS, PH) + zv * np.interp(sv, PS, PNH) + BODEN_DICKE
    W = np.column_stack([rho*np.cos(th), rho*np.sin(th), hz])
    out = m3.Manifold(m3.Mesh(vert_properties=W.astype(np.float32), tri_verts=F.astype(np.uint32)))
    print("Mantel status:", out.status())
    return out

def fuss():
    """Rotationskoerper: innen Flaschenkontur, aussen max. 45 Grad Ueberhang."""
    hh = np.linspace(0, FUSS_HOEHE, 161)
    # Aussenkontur der Netzwand als Funktion der Hoehe
    out_r = PR + WAND * PNR; out_h = PH + WAND * PNH
    g = np.interp(hh, out_h, out_r) - 0.3
    env = np.array([max(g[i:] - (hh[i:] - hh[i])) for i in range(len(hh))])
    r_in = np.interp(hh, PH, PR) + 0.3
    r0 = PR[0]
    pts = [(r0 - 4, -BODEN_DICKE), (env[0] - BODEN_DICKE, -BODEN_DICKE)]
    pts += [(env[i], hh[i]) for i in range(len(hh))]
    pts += [(r_in[i], hh[i]) for i in range(len(hh) - 1, -1, -1)]
    pts += [(r0 - 4, 0.0)]
    poly = orient(Polygon(pts), 1)
    cs = m3.CrossSection([np.array(poly.exterior.coords[:-1])])
    return m3.Manifold.revolve(cs, 720).translate((0, 0, BODEN_DICKE))

def boden():
    r0 = PR[0]
    if GESCHLOSSEN:
        c = m3.CrossSection([np.array(orient(Point(0,0).buffer(r0 - 3.0, 128), 1).exterior.coords[:-1]),
                             np.array(orient(Point(0,0).buffer(LUEFTUNG_D/2, 48), 1).exterior.coords[:-1])[::-1]])
        return m3.Manifold.extrude(c, BODEN_DICKE), 0.0
    rb = (r0 - 2.0) / 3.0
    R_out = r0 - 3.0
    centers = [(0, 0)]
    for k in range(6):
        t = math.radians(60*k + 30)
        centers.append((rb*math.cos(t), rb*math.sin(t)))
        centers.append((2*rb*math.cos(t), 2*rb*math.sin(t)))
        t2 = math.radians(60*k)
        centers.append((math.sqrt(3)*rb*math.cos(t2), math.sqrt(3)*rb*math.sin(t2)))
    lines = unary_union([ring(x, y, rb, BODEN_LINIE) for x, y in centers])
    inner = Point(0, 0).buffer(3*rb - BODEN_LINIE/2, 64)
    holes = [h for h in polys(inner.difference(lines)) if h.area > 3]
    contours = [np.array(orient(Point(0,0).buffer(R_out, 128), 1).exterior.coords[:-1])]
    for h in holes:
        contours.append(np.array(orient(h, 1).exterior.coords[:-1])[::-1])
    return m3.Manifold.extrude(m3.CrossSection(contours), BODEN_DICKE), rb

def main():
    cs, nh = geschlossen_cs() if GESCHLOSSEN else mantel_cs()
    print("Umfang %.1f, Kreisradius %.1f, Loecher %d" % (C, r, nh))
    flat = m3.Manifold.extrude(cs, WAND)            # z = 0..WAND (radial)
    # extrude: Profil in xy, Hoehe z  -> (u, y, z) passt direkt
    flat = flat.refine_to_length(REFINE)
    mantel = wickeln(flat)
    bod, rb = boden()
    assert bod.volume() > 1000, "Boden leer"
    print("Boden-Kreisradius %.1f" % rb)
    # Rand: verstaerkter Ring (rotationssymmetrisch), innen 0.4 mm enger
    r_in, r_out = R - 0.4, R + RAND_DICKE - 0.4
    seg = 720
    rand = m3.Manifold.cylinder(RAND_HOEHE - 0.6, r_out, r_out, seg) - \
           m3.Manifold.cylinder(RAND_HOEHE + 2, r_in, r_in, seg).translate((0, 0, -1))
    rand = rand.translate((0, 0, HOEHE - RAND_HOEHE + 0.3))
    netz = m3.Manifold.batch_boolean([mantel, bod, fuss(), rand], m3.OpType.Add)
    # Oesen radial durch den Rand
    cuts = []
    winkel = OESEN_WINKEL or [360.0 * k / (STEGE or 4) for k in range(STEGE or 4)]
    for base in winkel:
        offs = [0.0] if OESEN_PRO_STEG == 1 else [-OESE_ABSTAND/2, OESE_ABSTAND/2]
        for o in offs:
            ang = base + math.degrees(o / R)
            cyl = m3.Manifold.cylinder(30, OESE_D/2, OESE_D/2, 48).translate((0, 0, -15))
            cyl = cyl.rotate((0, 90, 0)).translate((R + 3, 0, HOEHE - OESE_LAGE)).rotate((0, 0, ang))
            cuts.append(cyl)
    netz = netz - m3.Manifold.batch_boolean(cuts, m3.OpType.Add)
    print("Ergebnis status:", netz.status(), "Volumen %.0f cm3" % (netz.volume()/1000), "Dreiecke", netz.num_tri())
    mesh = netz.to_mesh()
    import trimesh
    tm = trimesh.Trimesh(np.array(mesh.vert_properties)[:, :3], np.array(mesh.tri_verts), process=False)
    print("wasserdicht:", tm.is_watertight, "Koerper:", len(netz.decompose()), "Genus:", netz.genus())
    tm.export(OUT)
    print("geschrieben:", OUT, "Masse TPU ~%.0f g" % (netz.volume()/1000*1.21))

if __name__ == "__main__":
    main()
