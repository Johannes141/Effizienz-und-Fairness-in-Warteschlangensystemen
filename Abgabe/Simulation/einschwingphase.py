"""
Bestimmung der Einschwingphase (Kapitel 3.4)
============================================
Testläufe nach dem Verfahren von Welch (Law, 2015, S. 514 f.), überprüft mit
MSER-5 (White, 1997; Law, 2015, S. 520 f.).

Vorgehen
--------
1. n Testläufe je Konfiguration, jeweils m Stunden ab leerem System, mit eigenen
   Startwerten (SEED_TESTLAUF), getrennt vom Hauptlauf.
2. Gemittelter Prozess Ȳ_i = mittlere Wartezeit aller Kunden, die in Stunde i
   eintreffen, über alle n Läufe (gewichtet nach der Zahl der Kunden).
3. Gleitender Durchschnitt Ȳ_i(w) nach Law (2015, S. 514).
4. Konvergenzhilfe: erste Stunde l, ab der Ȳ_i(w) dauerhaft mindestens
   (1 − TOLERANZ) des stationären Theoriewerts erreicht. Die Wartezeit steigt
   ab dem leeren System an, verzerrt wird also nach unten.
5. MSER-5 auf den gemittelten Prozess (Batches von 5 Stunden).

Aufruf:  python3 einschwingphase.py
"""

from __future__ import annotations

import multiprocessing as mp
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import sim_kern as s

N_TESTLAEUFE = 500
LAUFLAENGE_H = 500
FENSTER_W = (5, 10, 20)          # Fenster des gleitenden Durchschnitts in Stunden
W_HAUPT = 20
TOLERANZ = 0.05                   # höchstens 5 % unter dem stationären Wert
EINSCHWING_GEWAEHLT_H = 50        # Festlegung für alle Szenarien
AUSGABE = s.ORDNER / "ergebnisse_v2" / "einschwingphase"

# Konfigurationen: (Name, Regel, Prioritätsverteilung, Kennzahl)
# FCFS und SPT hängen nicht von der Prioritätsverteilung ab.
KONFIG = [("FCFS", "FCFS", "gleich", "Wq"),
          ("SPT", "SPT", "gleich", "Wq")]
for v in s.PRIO_VERTEILUNGEN:
    KONFIG.append((f"PRIO {v}", "PRIO", v, "Wq"))
    KONFIG.append((f"PRIO {v} Klasse gering", "PRIO", v, "Wq_gering"))


def ein_testlauf(args):
    """Ein Testlauf für alle Konfigurationen bei Auslastung rho."""
    j, rho = args
    m = LAUFLAENGE_H
    erg = {}
    cache = {}
    for name, regel, vert, kennzahl in KONFIG:
        key = (regel, vert)
        if key not in cache:
            k = s.Kunden(s.SEED_TESTLAUF, j, rho * s.MU, s.PRIO_VERTEILUNGEN[vert])
            i0, i1, b = s.simuliere(k, regel, 0.0, m * 60.0)
            a = k.ankunft[i0:i1]
            cache[key] = (a, b[i0:i1] - a, k.prio[i0:i1])
        a, wq, pr = cache[key]
        maske = np.ones(len(a), bool) if kennzahl == "Wq" else (pr == 2)
        stunde = (a[maske] // 60).astype(int)
        summe = np.bincount(stunde, weights=wq[maske], minlength=m)[:m]
        anzahl = np.bincount(stunde, minlength=m)[:m]
        erg[name] = (summe, anzahl)
    return erg


def gleitender_durchschnitt(y: np.ndarray, w: int) -> np.ndarray:
    """Ȳ_i(w) nach Law (2015, S. 514), i = 1, …, m − w."""
    m = len(y)
    out = np.empty(m - w)
    for i in range(1, m - w + 1):
        if i <= w:
            out[i - 1] = y[: 2 * i - 1].mean()
        else:
            out[i - 1] = y[i - 1 - w: i + w].mean()
    return out


def welch_l(yw: np.ndarray, ref: float, tol: float) -> int:
    """Erste Stunde l, ab der der gleitende Durchschnitt dauerhaft mindestens
    (1 − tol) · ref beträgt."""
    darunter = yw < (1 - tol) * ref
    if not darunter.any():
        return 0
    return int(np.nonzero(darunter)[0].max() + 1)


def mser5(y: np.ndarray) -> tuple[int, np.ndarray]:
    """MSER-5 (Law, 2015, S. 520 f.): Batches von 5 Beobachtungen, l* minimiert
    MSER(m, l) = Σ (Z_i − Z̄(m, l))² / (m − l)², gesucht über die erste Hälfte."""
    z = y[: len(y) // 5 * 5].reshape(-1, 5).mean(axis=1)
    m = len(z)
    werte = np.array([((z[l:] - z[l:].mean()) ** 2).sum() / (m - l) ** 2 for l in range(m - 1)])
    l_stern = int(np.argmin(werte))
    return l_stern, werte


def main():
    AUSGABE.mkdir(parents=True, exist_ok=True)
    zeilen = []
    with mp.Pool() as pool:
        for rho in s.AUSLASTUNGEN:
            laeufe = pool.map(ein_testlauf, [(j, rho) for j in range(N_TESTLAEUFE)], chunksize=10)
            fig, axes = plt.subplots(2, 4, figsize=(18, 8), sharex=True)
            for ax, (name, regel, vert, kennzahl) in zip(axes.flat, KONFIG):
                # gemittelter Prozess: Wartezeit je Kunde, der in Stunde i eintrifft,
                # über alle Läufe gewichtet nach der Zahl der Kunden
                summe = np.sum([l[name][0] for l in laeufe], axis=0)
                anzahl = np.sum([l[name][1] for l in laeufe], axis=0)
                ybar = summe / anzahl
                th = s.theorie(rho, s.PRIO_VERTEILUNGEN[vert])
                ref = {"FCFS": th["FCFS_Wq"], "SPT": th["SPT_Wq"], "PRIO": th["PRIO_Wq"]}[regel]
                if kennzahl == "Wq_gering":
                    ref = th["PRIO_Wq_gering"]
                for w in FENSTER_W:
                    yw = gleitender_durchschnitt(ybar, w)
                    l_w = welch_l(yw, ref, TOLERANZ)
                    niveau = ybar[len(ybar) // 2:].mean()
                    l5, _ = mser5(ybar)
                    zeilen.append({
                        "rho": rho, "Konfiguration": name, "Fenster_w_h": w,
                        "Welch_l_h": l_w, "Niveau_zweite_Haelfte": niveau,
                        "Theorie_stationaer": ref,
                        "MSER5_l_h": 5 * l5,
                        "MSER5_gueltig": l5 <= (len(ybar) // 5) // 2,
                        "Ybar_Stunde_1": ybar[0],
                    })
                    if w == W_HAUPT:
                        x = np.arange(1, len(yw) + 1)
                        ax.plot(np.arange(1, len(ybar) + 1), ybar, color="#c9d6e8", lw=0.6,
                                label="Ȳ_i (gemittelt)")
                        ax.plot(x, yw, color="#1f5fa8", lw=1.4, label=f"Ȳ_i(w={w})")
                        ax.axhline(ref, color="#d9531e", ls="--", lw=1, label="Theorie stationär")
                        ax.axvline(l_w, color="#2a9d55", lw=1, label=f"Welch l = {l_w} h")
                        ax.axvline(5 * l5, color="#8b5cf6", lw=1, ls=":",
                                   label=f"MSER-5 l = {5 * l5} h")
                        ax.axvline(EINSCHWING_GEWAEHLT_H, color="#333", lw=1.2, ls="-.",
                                   label=f"gewählt: {EINSCHWING_GEWAEHLT_H} h")
                        ax.set_title(name, fontsize=10)
                        ax.set_xlim(0, 200)
                        ax.grid(color="#eee")
                        ax.legend(fontsize=7, frameon=False)
            for ax in axes[-1]:
                ax.set_xlabel("Stunde i")
            for ax in axes[:, 0]:
                ax.set_ylabel("mittlere Wartezeit [min]")
            fig.suptitle(f"Welch-Verfahren, ρ = {rho:.2f}: {N_TESTLAEUFE} Testläufe à "
                         f"{LAUFLAENGE_H} h, Fenster w = {W_HAUPT} h (Ausschnitt 0–200 h)")
            fig.tight_layout()
            fig.savefig(AUSGABE / f"welch_rho_{rho:.2f}.png", dpi=160)
            plt.close(fig)
            print(f"ρ = {rho:.2f} fertig")

    df = pd.DataFrame(zeilen)
    df.to_csv(AUSGABE / "einschwingphase.csv", sep=";", decimal=",", index=False,
              encoding="utf-8-sig")
    pd.set_option("display.width", 160)
    print(df[df["Fenster_w_h"] == W_HAUPT].round(2).to_string(index=False))
    haupt = df[df["Fenster_w_h"] == W_HAUPT]
    print(f"\nWelch (w = {W_HAUPT} h), Maximum je Auslastung:")
    print(haupt.groupby("rho")["Welch_l_h"].max())
    print("\nMSER-5, Maximum der gültigen Werte je Auslastung:")
    print(haupt[haupt["MSER5_gueltig"]].groupby("rho")["MSER5_l_h"].max())
    print(f"\nGewählte Einschwingphase für alle Szenarien: {EINSCHWING_GEWAEHLT_H} h")


if __name__ == "__main__":
    main()
