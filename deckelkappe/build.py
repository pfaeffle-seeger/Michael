"""Erzeugt STL/3MF und die technische Zeichnung (PDF/PNG) der Deckelkappe."""
import os, sys, numpy as np, manifold3d as m3d, trimesh
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle, Rectangle

OUT = os.path.dirname(os.path.abspath(__file__))
# Aufruf: python3 build.py <Deckel-D> <Zeichnungsnr> <Rev>   z.B.  python3 build.py 35 DK-002 A
D_DECKEL = float(sys.argv[1]) if len(sys.argv) > 1 else 40.0
ZNR = sys.argv[2] if len(sys.argv) > 2 else "DK-001"
REV = sys.argv[3] if len(sys.argv) > 3 else "B"
NAME = "deckelkappe_d%g" % D_DECKEL
def fz(x): return ("%.1f" % x).replace(".", ",")
SPIEL, WAND, MANTEL_H, BODEN = 0.4, 2.0, 8.0, 2.0
TASCHE_D, TASCHE_T, FA, FI = 26.0, 0.8, 0.8, 0.5
ri = (D_DECKEL + SPIEL) / 2; ra = ri + WAND; H = MANTEL_H + BODEN; rt = TASCHE_D / 2
prof = [(ri+FI,0),(ra,0),(ra,H-FA),(ra-FA,H),(rt,H),(rt,MANTEL_H),(ri,MANTEL_H),(ri,FI)]

# --- 3D ---
cs = m3d.CrossSection([[list(p) for p in prof[::-1]]])
if cs.area() <= 0: cs = m3d.CrossSection([[list(p) for p in prof]])
solid = m3d.Manifold.revolve(cs, 256)
mesh = solid.to_mesh()
tm = trimesh.Trimesh(np.array(mesh.vert_properties)[:, :3], np.array(mesh.tri_verts))
assert tm.is_watertight and tm.volume > 0
tm.export(os.path.join(OUT, NAME + ".stl")); tm.export(os.path.join(OUT, NAME + ".3mf"))
print("Volumen %.2f cm3, BBox" % (tm.volume/1000), tm.extents.round(2))

# --- Zeichnung A4 quer ---
fig = plt.figure(figsize=(11.69, 8.27)); ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 297); ax.set_ylim(0, 210); ax.set_aspect("equal"); ax.axis("off")
lw, thin = 0.9, 0.35
ax.add_patch(Rectangle((10, 10), 277, 190, fill=False, lw=lw))
S = 2.5  # Massstab 2.5:1

def dim_h(x1, x2, y, ylines, text, ax=ax):
    for x, yl in ((x1, ylines[0]), (x2, ylines[1])):
        ax.plot([x, x], [yl, y + (1.5 if y > yl else -1.5)], "k", lw=thin)
    ax.annotate("", (x1, y), (x2, y), arrowprops=dict(arrowstyle="<|-|>", lw=thin, color="k", mutation_scale=7))
    ax.text((x1+x2)/2, y+1, text, ha="center", va="bottom", fontsize=8)

def dim_v(y1, y2, x, xlines, text, side="r"):
    for y, xl in ((y1, xlines[0]), (y2, xlines[1])):
        ax.plot([xl, x + (1.5 if x > xl else -1.5)], [y, y], "k", lw=thin)
    ax.annotate("", (x, y1), (x, y2), arrowprops=dict(arrowstyle="<|-|>", lw=thin, color="k", mutation_scale=7))
    ax.text(x + (1 if side == "r" else -1), (y1+y2)/2, text, ha="left" if side == "r" else "right",
            va="center", fontsize=8, rotation=0)

# Schnitt A-A
cx, cy = 95, 95
def P(r, z): return (cx + r*S, cy + z*S)
for sgn in (1, -1):
    pts = [P(sgn*r, z) for r, z in prof if r > 0]
    # Schnittflaeche je Seite: Mantel + halber Boden bis Achse
    half = [P(sgn*r, z) for r, z in prof]
    ax.add_patch(Polygon(half, closed=True, fc="none", ec="k", lw=lw, hatch="////"))
# Konturlinie Innenraum oben und Taschenboden ueber Achse durchgezogen (sichtbare Kanten)
ax.plot([cx, cx], [cy-8, cy+H*S+8], "k-.", lw=thin)
ax.text(cx, cy+H*S+18, "Schnitt A–A  (M 2,5:1)", ha="center", fontsize=10, weight="bold")
# Masse Schnitt
dim_h(*[P(-ra,0)[0], P(ra,0)[0]], cy-14, (cy, cy), "Ø%.1f" % (2*ra))
dim_h(P(-ri,0)[0], P(ri,0)[0], cy-7, (cy+FI*S, cy+FI*S), "Ø%.1f (Deckel Ø%g + %.1f Spiel)" % (2*ri, D_DECKEL, SPIEL))
dim_h(P(-rt,H)[0], P(rt,H)[0], cy+H*S+8, (cy+H*S, cy+H*S), "Ø%.1f durchgehend" % TASCHE_D)
dim_v(cy, cy+H*S, P(ra,0)[0]+14, (P(ra,0)[0], P(ra-FA,H)[0]), "%.1f" % H)
dim_v(cy, cy+MANTEL_H*S, P(ra,0)[0]+6, (P(ra,0)[0], P(ri,MANTEL_H)[0]), "%.1f" % MANTEL_H)
dim_v(cy+MANTEL_H*S, cy+H*S, P(-ra,0)[0]-6, (P(-ri,0)[0], P(-rt,0)[0]), "%.1f" % BODEN, side="l")
ax.text(P(ra,0)[0]+2, cy+H*S+3, "Fase %.1f×45°" % FA, fontsize=7)
ax.text(P(ri,0)[0]-4, cy-21, "Einführfase innen %.1f×45°" % FI, fontsize=7, ha="center")
ax.text(P(-ra,0)[0]-4, cy-21, "Wand %.1f" % WAND, fontsize=7, ha="center")

# Draufsicht
tx, ty, s2 = 220, 120, 1.5
for r, ls in ((ra, "-"), (ra-FA, "-"), (rt, "-"), (ri, "-")):
    ax.add_patch(Circle((tx, ty), r*s2, fill=False, lw=lw if ls == "-" else thin, ls=ls))
ax.add_patch(Circle((tx, ty), 12.5*s2, fill=False, lw=thin, ls=":", ec="#b08000"))
ax.plot([tx-ra*s2-6, tx+ra*s2+6], [ty, ty], "k-.", lw=thin)
ax.plot([tx, tx], [ty-ra*s2-6, ty+ra*s2+6], "k-.", lw=thin)
for x in (tx-ra*s2-8, tx+ra*s2+8):
    ax.plot([x, x], [ty-4, ty+4], "k", lw=1.5); ax.text(x, ty+6, "A", ha="center", fontsize=10, weight="bold")
ax.text(tx, ty+ra*s2+12, "Draufsicht  (M 1,5:1)", ha="center", fontsize=10, weight="bold")
ax.text(tx, ty-9, "Durchbruch Ø26\nAufkleber Ø25", ha="center", va="center", fontsize=7, color="#b08000", bbox=dict(fc="white", ec="none", pad=1))

# Hinweise
notes = ["Hinweise für den 3D-Druck:",
 "• Rotationsteil, alle Maße in mm, Allgemeintoleranz ±0,2",
 "• Material: PETG oder PLA, Farbe schwarz (matt)",
 "• Druckausrichtung: Deckfläche nach unten aufs Druckbett",
 "  → glatte Sichtfläche, keine Stützstruktur nötig",
 "• Schichthöhe 0,12–0,2 mm, ≥ 3 Perimeter, 100 % Infill empfohlen",
 "• Passung: Innen-Ø " + fz(2*ri) + " = Schiebesitz über die Rippen des Deckels.",
 "  Bei SLA/SLS oder zu losem Sitz Innen-Ø " + fz(D_DECKEL + 0.2) + " wählen.",
 "• Durchbruch Ø26 durchgehend: Aufkleber Ø25 wird durch die Öffnung",
 "  direkt auf den Deckel geklebt (Positionierhilfe), 0,5 mm Luft rundum",
 "• Dateien: " + NAME + ".stl / .3mf, deckelkappe.scad (parametrisch)"]
for i, t in enumerate(notes):
    ax.text(160, 82 - i*4.6, t, fontsize=7.5, weight="bold" if i == 0 else "normal")

# Schriftfeld
bx, by = 160, 10
ax.add_patch(Rectangle((bx, by), 127, 18, fill=False, lw=lw))
ax.plot([bx, bx+127], [by+9, by+9], "k", lw=thin); ax.plot([bx+80, bx+80], [by, by+18], "k", lw=thin)
ax.text(bx+2, by+12, "Aufsteckkappe für Deckel Ø%g – Aufkleber Ø25" % D_DECKEL, fontsize=8.5, weight="bold")
ax.text(bx+2, by+3, "Zeichnung Nr. %s   Rev. %s" % (ZNR, REV), fontsize=8)
ax.text(bx+82, by+12, "Maßstab: siehe Ansichten", fontsize=7.5)
ax.text(bx+82, by+3, "Datum: 10.12.2026   A4", fontsize=7.5)

fig.savefig(os.path.join(OUT, NAME + "_zeichnung.pdf"))
fig.savefig(os.path.join(OUT, NAME + "_zeichnung.png"), dpi=200)

# Vorschau-Rendering
fig2 = plt.figure(figsize=(6, 5)); a3 = fig2.add_subplot(projection="3d")
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
v, f = tm.vertices, tm.faces
light = np.array([0.4, -0.5, 0.8]); light /= np.linalg.norm(light)
shade = 0.25 + 0.6*np.clip(tm.face_normals @ light, 0, 1)
pc = Poly3DCollection(v[f], facecolors=np.c_[shade, shade, shade*1.02, np.ones_like(shade)].clip(0, 1)*[0.35, 0.35, 0.38, 1])
a3.add_collection3d(pc); a3.set_xlim(-23, 23); a3.set_ylim(-23, 23); a3.set_zlim(-18, 28)
a3.view_init(35, -60); a3.axis("off")
fig2.savefig(os.path.join(OUT, NAME + "_vorschau.png"), dpi=150, bbox_inches="tight")
