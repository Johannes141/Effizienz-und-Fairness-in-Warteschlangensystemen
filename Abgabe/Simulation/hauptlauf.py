"""
Hauptlauf und Verifikation (Kapitel 3.4 bis 3.6)
================================================
9 Szenarien (3 Auslastungen × 3 Prioritätsverteilungen) × 3 Regeln × N Wiederholungen.
Je Wiederholung r und Szenario werden dieselben Kunden mit allen drei Regeln
simuliert (Common Random Numbers, vgl. sim_kern.py).

Aufruf:
    python3 hauptlauf.py                      Hauptlauf (500 Wiederholungen, SEED)
    python3 hauptlauf.py pruefung             kurzer Prüflauf (100 Wiederholungen, eigener
                                              Seed) mit automatischen Prüfungen
                                              -> ergebnisse_v2/pruefungen.csv
    python3 hauptlauf.py pruefung-hauptlauf   dieselben Prüfungen auf die Ergebnisse des
                                              Hauptlaufs -> ergebnisse_v2/pruefungen_hauptlauf.csv
"""

from __future__ import annotations

import multiprocessing as mp
import sys

import numpy as np
import pandas as pd

import sim_kern as s
from einschwingphase import EINSCHWING_GEWAEHLT_H

N_WIEDERHOLUNGEN = 500
AUSGABE = s.ORDNER / "ergebnisse_v2"


def eine_wiederholung(args):
    seed, r, rho, vert = args
    zeilen = []
    for regel in s.REGELN:
        k = s.Kunden(seed, r, rho * s.MU, s.PRIO_VERTEILUNGEN[vert])
        i0, i1, b = s.simuliere(k, regel, EINSCHWING_GEWAEHLT_H * 60.0, s.FENSTER_H * 60.0)
        zeilen.append({"rho": rho, "prio_verteilung": vert, "wiederholung": r,
                       "regel": regel, **s.kennzahlen(k, i0, i1, b, rho)})
    return zeilen


def simuliere_alle(seed: int, n: int) -> pd.DataFrame:
    auftraege = [(seed, r, rho, vert) for rho in s.AUSLASTUNGEN
                 for vert in s.PRIO_VERTEILUNGEN for r in range(n)]
    with mp.Pool() as pool:
        teile = pool.map(eine_wiederholung, auftraege, chunksize=20)
    return pd.DataFrame([z for t in teile for z in t])


# ---------------------------------------------------------------------------
# Prüfungen zur Verifikation (Kapitel 3.6)
# ---------------------------------------------------------------------------
VERT_REIHENFOLGE = ["gleich", "wenig_hoch", "viel_hoch"]          # wie Kapitel 3.4
VERT_TEXT = {"gleich": "(1/3; 1/3; 1/3)", "wenig_hoch": "(0,1; 0,3; 0,6)",
             "viel_hoch": "(0,6; 0,3; 0,1)"}
N_GLEICHHEIT = 20          # Wiederholungen für die Prüfung „PRIO mit nur einer Klasse = FCFS“


def t_975(n: int) -> float:
    """0,975-Quantil der t-Verteilung mit n − 1 Freiheitsgraden (Cornish-Fisher-Näherung,
    Fehler < 0,0001 ab 30 Freiheitsgraden)."""
    z, v = 1.959964, n - 1
    return z + (z ** 3 + z) / (4 * v) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * v ** 2)


def prio_eine_klasse_gleich_fcfs(seed: int, rho: float) -> float:
    """Größte Abweichung im Bedienbeginn zwischen FCFS und PRIO, wenn alle Kunden
    derselben Prioritätsklasse angehören. Muss exakt 0 sein."""
    groesste = 0.0
    for r in range(N_GLEICHHEIT):
        b = {}
        for regel in ("FCFS", "PRIO"):
            k = s.Kunden(seed, r, rho * s.MU, (1.0, 0.0, 0.0))
            i0, i1, b[regel] = s.simuliere(k, regel, EINSCHWING_GEWAEHLT_H * 60.0, s.FENSTER_H * 60.0)
        groesste = max(groesste, float(np.max(np.abs(b["FCFS"][i0:i1] - b["PRIO"][i0:i1]))))
    return groesste


def pruefungen(df: pd.DataFrame, seed: int) -> pd.DataFrame:
    """Automatische Prüfungen, eine Zeile je Prüfung und Szenario.

    Logik: Eigenschaften, die in jedem Lauf exakt gelten müssen (Sollwert 0).
    Theorie: Mittelwert über die Wiederholungen gegen den exakten M/M/1-Wert; bestanden,
    wenn der Theoriewert im 95-%-Konfidenzintervall liegt."""
    zeilen = []

    def logik(pruefung, frage, regel, rho, einheit, wert, bemerkung):
        zeilen.append({"Art": "Logik", "Prüfung": pruefung, "Fragestellung": frage,
                       "Regel": regel, "ρ": rho,
                       "Prioritätsverteilung": "alle", "Klasse": "–", "Einheit": einheit,
                       "Simulation": wert, "Sollwert": 0.0, "Abweichung": wert,
                       "Ergebnis": "bestanden" if wert < 1e-12 else "nicht bestanden",
                       "Bemerkung": bemerkung})

    def theorie(pruefung, frage, regel, rho, vert, klasse, einheit, x, soll, bemerkung=""):
        n, m = len(x), float(x.mean())
        hw = t_975(n) * float(x.std(ddof=1)) / np.sqrt(n)
        zeilen.append({"Art": "Theorie", "Prüfung": pruefung, "Fragestellung": frage,
                       "Regel": regel, "ρ": rho,
                       "Prioritätsverteilung": vert, "Klasse": klasse, "Einheit": einheit,
                       "Wiederholungen": n, "Simulation": m, "Halbbreite 95-%-KI": hw,
                       "KI unten": m - hw, "KI oben": m + hw, "Sollwert": soll,
                       "Abweichung": m - soll, "Abweichung in %": 100 * (m - soll) / soll,
                       "Ergebnis": "bestanden" if abs(m - soll) <= hw else "nicht bestanden",
                       "Bemerkung": bemerkung})

    rhos = sorted(df.rho.unique(), reverse=True)

    # --- Logikprüfungen je Auslastung --------------------------------------------
    for rho in rhos:
        g = df[df.rho == rho]
        logik("Kein Kunde wird unter FCFS überholt",
              "Hält FCFS die Ankunftsreihenfolge in jedem Lauf exakt ein?", "FCFS", rho, "Überholungen je Kunde",
              float(g[g.regel == "FCFS"].Ueberholungsrate.max()),
              f"größter Wert über {int((g.regel == 'FCFS').sum())} Läufe")
        breit = g.pivot_table(index=["prio_verteilung", "wiederholung"], columns="regel",
                              values="P_Warten")
        logik("Alle Regeln: dieselben Kunden müssen warten",
              "Warten unter allen drei Regeln in jeder Wiederholung genau dieselben Kunden?",
              "alle", rho, "Anteil",
              float((breit.max(axis=1) - breit.min(axis=1)).max()),
              "größte Differenz der Wartewahrscheinlichkeit zwischen den Regeln je Wiederholung")
        logik("PRIO mit nur einer Klasse entspricht FCFS",
              "Bedient PRIO exakt wie FCFS, wenn alle Kunden dieselbe Priorität haben?",
              "PRIO", rho, "min",
              prio_eine_klasse_gleich_fcfs(seed, rho),
              f"größte Differenz im Bedienbeginn, {N_GLEICHHEIT} eigene Testläufe")

    # --- Vergleich mit der Theorie je Auslastung -----------------------------------
    for rho in rhos:
        th = s.theorie(rho, s.PRIO_VERTEILUNGEN["gleich"])
        g = df[(df.rho == rho) & (df.prio_verteilung == "gleich")]
        hinweis = "unabhängig von der Prioritätsverteilung, geprüft mit (1/3; 1/3; 1/3)"
        theorie("Mittlere Wartezeit W_q",
                "Stimmt die mittlere Wartezeit unter FCFS mit der exakten M/M/1-Formel überein?",
                "FCFS", rho, "alle", "–", "min",
                g[g.regel == "FCFS"].Wq, th["FCFS_Wq"], hinweis)
        theorie("Mittlere Wartezeit W_q",
                "Stimmt die mittlere Wartezeit unter SPT mit dem berechneten Theoriewert überein?",
                "SPT", rho, "alle", "–", "min",
                g[g.regel == "SPT"].Wq, th["SPT_Wq"],
                hinweis + "; Theoriewert numerisch berechnet")
        theorie("Wartewahrscheinlichkeit = ρ",
                "Wartet im Mittel genau der Anteil ρ der Kunden, wie es die Theorie verlangt?",
                "FCFS", rho, "alle", "–", "Anteil",
                g[g.regel == "FCFS"].P_Warten, rho, hinweis)
        for vert in VERT_REIHENFOLGE:
            th = s.theorie(rho, s.PRIO_VERTEILUNGEN[vert])
            p = df[(df.rho == rho) & (df.prio_verteilung == vert) & (df.regel == "PRIO")]
            theorie("Mittlere Wartezeit W_q",
                    "Stimmt die mittlere Wartezeit aller Kunden unter PRIO mit dem Theoriewert überein?",
                    "PRIO", rho, VERT_TEXT[vert], "alle", "min",
                    p.Wq, th["PRIO_Wq"])
            for kl in s.KLASSEN:
                theorie("Mittlere Wartezeit je Klasse W_q,k",
                        f"Stimmt die Wartezeit der Klasse „{kl}“ mit der Formel für nicht "
                        "verdrängende Prioritäten überein?",
                        "PRIO", rho, VERT_TEXT[vert], kl,
                        "min", p[f"Wq_{kl}"], th[f"PRIO_Wq_{kl}"])

    spalten = ["Art", "Prüfung", "Fragestellung", "Regel", "ρ", "Prioritätsverteilung", "Klasse", "Einheit",
               "Wiederholungen", "Simulation", "Halbbreite 95-%-KI", "KI unten", "KI oben",
               "Sollwert", "Abweichung", "Abweichung in %", "Ergebnis", "Bemerkung"]
    p = pd.DataFrame(zeilen).reindex(columns=spalten)
    p.insert(0, "Nr", range(1, len(p) + 1))
    for c in ["Simulation", "Halbbreite 95-%-KI", "KI unten", "KI oben", "Sollwert", "Abweichung"]:
        p[c] = p[c].astype(float).round(4)
    p["Abweichung in %"] = p["Abweichung in %"].astype(float).round(2)
    p["Wiederholungen"] = p["Wiederholungen"].astype("Int64")
    return p


def speichere_pruefungen(p: pd.DataFrame, datei: str, opts: dict):
    p.to_csv(AUSGABE / datei, **opts)
    ok = (p.Ergebnis == "bestanden").sum()
    print(f"{datei}: {ok} von {len(p)} Prüfungen bestanden")
    fehl = p[p.Ergebnis != "bestanden"]
    if len(fehl):
        pd.set_option("display.width", 200)
        print(fehl[["Nr", "Prüfung", "Regel", "ρ", "Prioritätsverteilung", "Klasse", "Simulation",
                    "Halbbreite 95-%-KI", "Sollwert", "Abweichung in %"]].to_string(index=False))


def main():
    AUSGABE.mkdir(parents=True, exist_ok=True)
    opts = dict(sep=";", decimal=",", index=False, encoding="utf-8-sig")
    modus = sys.argv[1] if len(sys.argv) > 1 else ""
    if modus == "pruefung":
        # eigener, kurzer Prüflauf mit eigenem Startwert
        seed = s.SEED_TESTLAUF + 1
        speichere_pruefungen(pruefungen(simuliere_alle(seed, 100), seed), "pruefungen.csv", opts)
        return
    if modus == "pruefung-hauptlauf":
        # dieselben Prüfungen auf die gespeicherten Ergebnisse des Hauptlaufs
        df = pd.read_csv(AUSGABE / "einzelergebnisse.csv", sep=";", decimal=",",
                         encoding="utf-8-sig")
        df["rho"] = df["rho"].round(2)
        speichere_pruefungen(pruefungen(df, s.SEED), "pruefungen_hauptlauf.csv", opts)
        return
    df = simuliere_alle(s.SEED, N_WIEDERHOLUNGEN)
    df.to_csv(AUSGABE / "einzelergebnisse.csv", **opts)
    print(f"{len(df)} Simulationsläufe gespeichert.")


if __name__ == "__main__":
    main()
