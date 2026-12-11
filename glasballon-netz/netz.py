#!/usr/bin/env python3
"""
Tragenetz "Blume des Lebens" fuer eine 2-L-Ballonflasche (D 170 mm).
Erzeugt ein druckfertiges STL fuer TPU (flexibel).

Aufbau:
  * Boden: klassische Blume des Lebens (19 Kreise) in einem Ring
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
FLASCHE_D   = 170.0   # Aussendurchmesser Glasballon
SPIEL       = -1.0    # Innen-D = FLASCHE_D + SPIEL (negativ = stramm, TPU dehnt)
HOEHE       = 240.0   # Gesamthoehe bis zur Schulter (Unterkante Boden -> Oberkante Rand)
WAND        = 2.6     # Wanddicke Netz (radial)
LINIE       = 3.0     # Linienbreite der Kreisboegen
N_PERIODEN  = 10      # Musterperioden rundherum (10 -> Kreisradius ~30 mm)
STEGE       = 4       # senkrechte Tragestege (0 = aus); = Anzahl Oesen
STEG_BREITE = 8.0
BODEN_DICKE = 3.0
BODEN_LINIE = 3.5
BODEN_RING  = 7.0     # massiver Aussenring am Boden
BODEN_UEBERSTAND = 1.0  # Boden steht aussen etwas ueber (Standfuss)
BAND_UNTEN  = 6.0     # massives Band ueber dem Boden
RAND_HOEHE  = 22.0    # massiver Rand oben
RAND_DICKE  = 4.5     # Randdicke radial (verstaerkt)
OESE_D      = 7.0     # Oesen fuer Kordel (4-5 mm Kordel)
OESE_LAGE   = 11.0    # Oesenmitte unter Oberkante
OESEN_PRO_STEG = 1    # Oesen je Steg (1 oder 2 nebeneinander)
KREIS_SEG   = 96      # Aufloesung der Kreise
REFINE      = 1.5     # max. Kantenlaenge vor dem Wickeln
OUT         = "glasballon_netz.stl"
# -------------------------------------------

R  = (FLASCHE_D + SPIEL) / 2.0      # Innenradius
C  = 2 * math.pi * R                # Umfang (Abwicklung)
a  = C / (2 * N_PERIODEN)           # Spaltenabstand
r  = a * 2 / math.sqrt(3)           # Kreisradius (Gitter senkrecht ausgerichtet)
Y0 = BODEN_DICKE - 0.4              # Mantel beginnt im Boden (Ueberlappung)

def ring(cx, cy, rad, w, seg=KREIS_SEG):
    return Point(cx, cy).buffer(rad + w/2, seg//4).difference(
           Point(cx, cy).buffer(rad - w/2, seg//4))

def polys(g):
    if g.is_empty: return []
    return list(g.geoms) if hasattr(g, "geoms") else [g]

# ---------- Mantel (Abwicklung u in [0,C], y in [Y0,HOEHE]) ----------
def mantel_cs():
    y_lo, y_hi = Y0, HOEHE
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
    band_lo = Y0 + BAND_UNTEN
    band_hi = HOEHE - RAND_HOEHE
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
    rho = R + V[:, 2]
    W = np.column_stack([rho*np.cos(th), rho*np.sin(th), V[:, 1]])
    out = m3.Manifold(m3.Mesh(vert_properties=W.astype(np.float32), tri_verts=F.astype(np.uint32)))
    print("Mantel status:", out.status())
    return out

def boden():
    rb = (R - BODEN_RING + LINIE/2) / 3.0
    R_out = R + WAND + BODEN_UEBERSTAND
    centers = [(0, 0)]
    for k in range(6):
        t = math.radians(60*k + 30)
        centers.append((rb*math.cos(t), rb*math.sin(t)))
        centers.append((2*rb*math.cos(t), 2*rb*math.sin(t)))
        t2 = math.radians(60*k)
        centers.append((math.sqrt(3)*rb*math.cos(t2), math.sqrt(3)*rb*math.sin(t2)))
    lines = unary_union([ring(x, y, rb, BODEN_LINIE) for x, y in centers])
    inner = Point(0, 0).buffer(3*rb, 64)
    holes = [h for h in polys(inner.difference(lines)) if h.area > 3]
    contours = [np.array(orient(Point(0,0).buffer(R_out, 128), 1).exterior.coords[:-1])]
    for h in holes:
        contours.append(np.array(orient(h, 1).exterior.coords[:-1])[::-1])
    return m3.Manifold.extrude(m3.CrossSection(contours), BODEN_DICKE), rb

def main():
    cs, nh = mantel_cs()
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
    netz = m3.Manifold.batch_boolean([mantel, bod, rand], m3.OpType.Add)
    # Oesen radial durch den Rand
    cuts = []
    for k in range(max(STEGE, 1) if STEGE else 4):
        base = 360.0 * k / (STEGE or 4)
        offs = [0.0] if OESEN_PRO_STEG == 1 else [-7.0, 7.0]
        for o in offs:
            ang = base + math.degrees(o / R)
            cyl = m3.Manifold.cylinder(30, OESE_D/2, OESE_D/2, 48).translate((0, 0, -15))
            cyl = cyl.rotate((0, 90, 0)).translate((R + 2, 0, HOEHE - OESE_LAGE)).rotate((0, 0, ang))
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
