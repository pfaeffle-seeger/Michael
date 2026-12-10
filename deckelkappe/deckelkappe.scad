// Aufsteckkappe fuer Deckel D40 mit Aussparung fuer Aufkleber D25
// Alle Masse in mm. Parameter bei Bedarf anpassen.
deckel_d      = 40.0;   // Aussendurchmesser Deckel
spiel         = 0.4;    // Durchmesserspiel (0.2 = strammer, 0.6 = lockerer)
wand          = 2.0;    // Wandstaerke Mantel
mantel_h      = 8.0;    // Innenhoehe (wie weit die Kappe uebergreift)
boden         = 2.0;    // Dicke der Deckflaeche
tasche_d      = 26.0;   // Aussparung fuer Aufkleber D25
tasche_t      = 0.8;    // Tiefe der Aussparung
fase_aussen   = 0.8;    // Fase Aussenkante oben
fase_innen    = 0.5;    // Einfuehrfase innen unten

ri = (deckel_d + spiel) / 2;
ra = ri + wand;
h  = mantel_h + boden;
rt = tasche_d / 2;

$fn = 180;
rotate_extrude()
  polygon([
    [ri + fase_innen, 0], [ra, 0], [ra, h - fase_aussen], [ra - fase_aussen, h],
    [rt, h], [rt, h - tasche_t], [0, h - tasche_t], [0, mantel_h],
    [ri, mantel_h], [ri, fase_innen]
  ]);
