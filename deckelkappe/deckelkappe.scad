// Aufsteckkappe fuer Deckel D40 mit durchgehender Oeffnung D26 fuer Aufkleber D25
// Alle Masse in mm. Parameter bei Bedarf anpassen.
deckel_d      = 40.0;   // Aussendurchmesser Deckel (40 oder 35)
spiel         = 0.4;    // Durchmesserspiel (0.2 = strammer, 0.6 = lockerer)
wand          = 2.0;    // Wandstaerke Mantel
mantel_h      = 8.0;    // Innenhoehe (wie weit die Kappe uebergreift)
boden         = 2.0;    // Dicke der Deckflaeche (Ring)
loch_d        = 26.0;   // durchgehende Oeffnung fuer Aufkleber D25
fase_aussen   = 0.8;    // Fase Aussenkante oben
fase_innen    = 0.5;    // Einfuehrfase innen unten

ri = (deckel_d + spiel) / 2;
ra = ri + wand;
h  = mantel_h + boden;
rl = loch_d / 2;

$fn = 180;
rotate_extrude()
  polygon([
    [ri + fase_innen, 0], [ra, 0], [ra, h - fase_aussen], [ra - fase_aussen, h],
    [rl, h], [rl, mantel_h], [ri, mantel_h], [ri, fase_innen]
  ]);
