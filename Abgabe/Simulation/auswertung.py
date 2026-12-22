"""
Auswertung des Hauptlaufs (Kapitel 4 und Anhang)
================================================
Liest ergebnisse_v2/einzelergebnisse.csv und erzeugt in ergebnisse_v2/auswertung/:
  abb_wq.pdf            Abb. Kapitel 4.1: mittlere Wartezeit je Regel und Auslastung
  abb_slowdown.pdf      Abb. Kapitel 4.2: Slowdown je Bedienzeitklasse
  abb_prio_klassen.pdf  Abb. Kapitel 4.2/4.3: Wartezeit je Prioritätsklasse unter PRIO
  tab_A*.tex            vollständige Tabellen für den Anhang (booktabs)
  zusammenfassung.csv   Mittelwert und Halbbreite aller Kennzahlen

Konfidenzintervalle: Mittelwert ± t(n−1; 0,975) · s/√n über die Wiederholungen
(Law, 2015, S. 523 ff.). Paarvergleiche über die Differenzen je Wiederholung
(Common Random Numbers, Law, 2015, S. 560 f.).

Aufruf:  python3 auswertung.py
"""

from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import sim_kern as s

EIN = s.ORDNER / "ergebnisse_v2" / "einzelergebnisse.csv"
AUS = s.ORDNER / "ergebnisse_v2" / "auswertung"
T_975 = 1.9647          # t-Quantil für 499 Freiheitsgrade (n = 500)

VERT = ["gleich", "wenig_hoch", "viel_hoch"]          # Reihenfolge wie in Kapitel 3.4
VERT_TEXT = {"gleich": "gleich verteilt", "viel_hoch": "viele hohe", "wenig_hoch": "wenige hohe"}
VERT_KURZ = {"gleich": "(1/3; 1/3; 1/3)", "viel_hoch": "(0,6; 0,3; 0,1)",
             "wenig_hoch": "(0,1; 0,3; 0,6)"}
RHOS = sorted(s.AUSLASTUNGEN, reverse=True)          # 0,95 · 0,75 · 0,55
FARBE = {"FCFS": "#257de0", "SPT": "#f47230", "PRIO": "#00b894"}
KLASSE_FARBE = {"hoch": "#0f4a96", "mittel": "#257de0", "gering": "#84b9f3"}
INK, INK2, GRID, ACHSE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------
def ki(x) -> tuple[float, float]:
    x = np.asarray(x, float)
    return x.mean(), T_975 * x.std(ddof=1) / np.sqrt(len(x))


def z(v: float, nk: int = 2) -> str:
    """Zahl mit Dezimalkomma für LaTeX."""
    t = f"{v:.{nk}f}".replace(".", "{,}")
    return "$-$" + t[1:] if t.startswith("-") else t


def zpm(m: float, h: float, nk: int = 2) -> str:
    return f"{z(m, nk)} $\\pm$ {z(h, nk)}"


def rho_t(r: float) -> str:
    return z(r)


def stil():
    plt.rcParams.update({
        "font.family": "sans-serif", "font.size": 9, "axes.edgecolor": ACHSE,
        "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
        "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
        "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.6,
        "axes.axisbelow": True, "legend.frameon": False, "axes.titlesize": 9,
        "axes.titlecolor": INK, "axes.formatter.use_locale": False,
    })


def komma_achse(ax):
    from matplotlib.ticker import FuncFormatter
    ax.yaxis.set_major_formatter(FuncFormatter(
        lambda v, _: (f"{v:g}").replace(".", ",")))


def balken(ax, x, h, breite, farbe, fehler=None, label=None):
    ax.bar(x, h, breite, color=farbe, edgecolor="white", linewidth=1, label=label,
           yerr=fehler, error_kw=dict(ecolor=INK, elinewidth=0.8, capsize=2))


# ---------------------------------------------------------------------------
# Daten
# ---------------------------------------------------------------------------
def laden() -> pd.DataFrame:
    df = pd.read_csv(EIN, sep=";", decimal=",", encoding="utf-8-sig")
    df["rho"] = df["rho"].round(2)
    return df


def teil(df, rho, regel, vert="gleich"):
    return df[(df.rho == rho) & (df.regel == regel) & (df.prio_verteilung == vert)] \
        .sort_values("wiederholung")


def zusammenfassung(df) -> pd.DataFrame:
    kenn = ["Wq", "P_Warten", "Ueberholungsrate", "Anteil_ueberholt", "S_Q1", "S_Q2",
            "S_Q3", "S_Q4", "S_max", "S_max_ueber_Kriterium", "Wq_hoch", "Wq_mittel",
            "Wq_gering", "D_W"]
    zeilen = []
    for (rho, vert, regel), g in df.groupby(["rho", "prio_verteilung", "regel"]):
        z_ = {"rho": rho, "prio_verteilung": vert, "regel": regel}
        for k in kenn:
            m, h = ki(g[k].astype(float))
            z_[k], z_[k + "_hw"] = m, h
        zeilen.append(z_)
    return pd.DataFrame(zeilen)


# ---------------------------------------------------------------------------
# Abbildungen
# ---------------------------------------------------------------------------
def abb_wq(df):
    fig, ax = plt.subplots(figsize=(6.0, 3.0))
    b = 0.26
    for j, regel in enumerate(["FCFS", "SPT", "PRIO"]):
        mh = [ki(teil(df, r, regel).Wq) for r in RHOS]
        x = np.arange(len(RHOS)) + (j - 1) * b
        balken(ax, x, [m for m, _ in mh], b * 0.92, FARBE[regel], [h for _, h in mh], regel)
        for xi, (m, h) in zip(x, mh):
            ax.text(xi, m + h + 0.35, f"{m:.2f}".replace(".", ","), ha="center",
                    va="bottom", fontsize=7, color=INK)
    ax.set_xticks(range(len(RHOS)), [f"ρ = {r:.2f}".replace(".", ",") for r in RHOS])
    ax.set_ylabel("mittlere Wartezeit $W_q$ [min]")
    ax.set_ylim(0, 23.5)
    komma_achse(ax)
    ax.legend(ncol=3, loc="upper right", fontsize=8)
    fig.tight_layout()
    fig.savefig(AUS / "abb_wq.pdf")
    plt.close(fig)


def abb_slowdown(df):
    fig, axes = plt.subplots(1, 3, figsize=(6.3, 2.8), sharey=True)
    b = 0.27
    for ax, r in zip(axes, RHOS):
        for j, regel in enumerate(["FCFS", "SPT", "PRIO"]):
            g = teil(df, r, regel)
            mh = [ki(g[f"S_Q{q}"]) for q in range(1, 5)]
            x = np.arange(4) + (j - 1) * b
            # Intervalle sehr schmal (≤ 4,3 %), auf log. Skala nicht lesbar: siehe Tabelle A3
            balken(ax, x, [m for m, _ in mh], b * 0.92, FARBE[regel], None,
                   regel if r == RHOS[0] else None)
        krit = 1 / (1 - r)
        ax.axhline(krit, color=INK, lw=1, ls="--")
        ax.text(3.55, krit * 1.08, f"1/(1−ρ) = {krit:.2f}".replace(".", ","),
                ha="right", va="bottom", fontsize=7, color=INK)
        ax.set_yscale("log")
        ax.set_xticks(range(4), ["Q1", "Q2", "Q3", "Q4"])
        ax.set_title(f"ρ = {r:.2f}".replace(".", ","))
        ax.grid(axis="y", which="both", color=GRID, lw=0.5)
    axes[0].set_ylabel("Slowdown $S_k$ (log. Skala)")
    from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator
    axes[0].yaxis.set_major_locator(FixedLocator([1, 2, 5, 10, 20, 50, 100, 200]))
    axes[0].yaxis.set_minor_locator(NullLocator())
    axes[0].yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    axes[0].set_ylim(0.9, 250)
    fig.legend(ncol=3, loc="upper center", fontsize=8, bbox_to_anchor=(0.5, 1.0))
    fig.supxlabel("Bedienzeitklasse (Quartil, Q1 = kürzeste Bedienzeiten)", fontsize=8,
                  color=INK2)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(AUS / "abb_slowdown.pdf")
    plt.close(fig)


def abb_prio_klassen(df):
    fig, axes = plt.subplots(1, 3, figsize=(6.3, 2.9))
    b = 0.27
    for ax, r in zip(axes, RHOS):
        for j, kl in enumerate(s.KLASSEN):
            mh = [ki(teil(df, r, "PRIO", v)[f"Wq_{kl}"]) for v in VERT]
            x = np.arange(3) + (j - 1) * b
            balken(ax, x, [m for m, _ in mh], b * 0.92, KLASSE_FARBE[kl],
                   [h for _, h in mh], f"Priorität {kl}" if r == RHOS[0] else None)
        fcfs = ki(teil(df, r, "FCFS").Wq)[0]
        ax.axhline(fcfs, color=INK, lw=1, ls="--",
                   label="FCFS (alle Kunden)" if r == RHOS[0] else None)
        ax.set_xticks(range(3), ["gleich", "wenige\nhohe", "viele\nhohe"], fontsize=7.5)
        ax.set_title(f"ρ = {r:.2f}".replace(".", ","))
        komma_achse(ax)
    axes[0].set_ylabel("mittlere Wartezeit [min]")
    fig.legend(ncol=4, loc="upper center", fontsize=7.5, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(AUS / "abb_prio_klassen.pdf")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Tabellen (Anhang)
# ---------------------------------------------------------------------------
SPALTEN = [("FCFS", "gleich"), ("SPT", "gleich"), ("PRIO", "gleich"),
           ("PRIO", "wenig_hoch"), ("PRIO", "viel_hoch")]
KOPF_5 = (r" & FCFS & SPT & \multicolumn{3}{c}{PRIO} \\" "\n"
          r"\cmidrule(lr){4-6}" "\n"
          r"$\rho$ & & & gleich & wenige hohe & viele hohe \\")


def tabelle(name, titel, label, spalten, kopf, zeilen, fuss=None, klein=r"\small"):
    t = [r"\begin{table}[H]", r"\centering", r"\caption{" + titel + "}",
         r"\label{" + label + "}"]
    if klein:
        t.append(klein)
    t.append(r"\setlength{\tabcolsep}{4pt}")
    t += [r"\begin{tabular}{" + spalten + "}", r"\toprule", kopf, r"\midrule"]
    t += zeilen
    t += [r"\bottomrule", r"\end{tabular}"]
    if fuss:
        t += [r"\par\smallskip", r"\parbox{\linewidth}{\footnotesize " + fuss + "}"]
    t.append(r"\end{table}")
    (AUS / f"{name}.tex").write_text("\n".join(t) + "\n", encoding="utf-8")


FUSS_KI = ("Mittelwert über 500 Wiederholungen $\\pm$ Halbbreite des "
           "95-\\%-Konfidenzintervalls. FCFS und SPT hängen nicht von der "
           "Prioritätsverteilung ab und sind für die gleiche Verteilung angegeben.")


def tab_kennzahl_5(df, name, titel, label, spalte, nk=2, fuss=FUSS_KI):
    zeilen = []
    for r in RHOS:
        werte = [zpm(*ki(teil(df, r, regel, v)[spalte]), nk) for regel, v in SPALTEN]
        zeilen.append(f"{rho_t(r)} & " + " & ".join(werte) + r" \\")
    tabelle(name, titel, label, "lccccc", KOPF_5, zeilen, fuss)


def tab_ueberholung(df):
    """Überholungsrate Ü und Anteil der Kunden mit mindestens einer Überholung (n_i > 0)."""
    zeilen = [r"\multicolumn{6}{l}{\textit{Überholungsrate Ü (mittlere Zahl der Überholungen je Kunde)}} \\"]
    for r in RHOS:
        werte = [zpm(*ki(teil(df, r, regel, v).Ueberholungsrate)) for regel, v in SPALTEN]
        zeilen.append(f"{rho_t(r)} & " + " & ".join(werte) + r" \\")
    zeilen += [r"\midrule",
               r"\multicolumn{6}{l}{\textit{Anteil der Kunden, die mindestens einmal überholt werden, in \%}} \\"]
    for r in RHOS:
        werte = [zpm(*ki(100 * teil(df, r, regel, v).Anteil_ueberholt), 1) for regel, v in SPALTEN]
        zeilen.append(f"{rho_t(r)} & " + " & ".join(werte) + r" \\")
    fuss = (FUSS_KI + " Der Anteil wird je Wiederholung als Zahl der Kunden mit $n_i > 0$ "
            "geteilt durch die Zahl aller Kunden im Auswertungsfenster bestimmt.")
    tabelle("tab_A2_ueberholung", "Überholungsrate und Anteil überholter Kunden",
            "tab:anh_ueberholung", "lccccc", KOPF_5, zeilen, fuss)


def tab_slowdown(df):
    zeilen = []
    for r in RHOS:
        krit = 1 / (1 - r)
        for i, (regel, v) in enumerate(SPALTEN):
            g = teil(df, r, regel, v)
            name = regel if regel != "PRIO" else f"PRIO ({VERT_TEXT[v]})"
            s_ = [z(ki(g[f"S_Q{q}"])[0]) for q in range(1, 5)]
            smax = ki(g.S_max)[0]
            anteil = 100 * g.S_max_ueber_Kriterium.astype(float).mean()
            erste = rho_t(r) if i == 0 else ""
            zeilen.append(f"{erste} & {name} & " + " & ".join(s_) +
                          f" & {z(smax)} & {z(krit)} & {z(anteil, 1)} \\\\")
        if r != RHOS[-1]:
            zeilen.append(r"\midrule")
    hw_rel = max(ki(teil(df, r, regel, v)[f"S_Q{q}"])[1] / ki(teil(df, r, regel, v)[f"S_Q{q}"])[0]
                 for r in RHOS for regel, v in SPALTEN for q in range(1, 5))
    kopf = (r"$\rho$ & Regel & $S_{Q1}$ & $S_{Q2}$ & $S_{Q3}$ & $S_{Q4}$ & $S_{\max}$ & "
            r"$\frac{1}{1-\rho}$ & \% über \\")
    fuss = ("Mittelwerte über 500 Wiederholungen. Die Halbbreite des 95-\\%-Konfidenzintervalls "
            f"beträgt höchstens {z(100 * hw_rel, 1)}~\\% des Mittelwerts. "
            "Q1 bis Q4: Quartile der Bedienzeit (Kapitel 3.3). "
            "\\% über: Anteil der Wiederholungen mit $S_{\\max} > 1/(1-\\rho)$.")
    tabelle("tab_A3_slowdown", "Slowdown je Bedienzeitklasse", "tab:anh_slowdown",
            "llrrrrrrr", kopf, zeilen, fuss)


def tab_prio_klassen(df):
    zeilen = []
    for r in RHOS:
        for i, v in enumerate(VERT):
            g = teil(df, r, "PRIO", v)
            w = [zpm(*ki(g[f"Wq_{kl}"])) for kl in s.KLASSEN]
            dw = [z(ki(teil(df, r, regel, v).D_W)[0]) for regel in ["PRIO", "FCFS", "SPT"]]
            erste = rho_t(r) if i == 0 else ""
            zeilen.append(f"{erste} & {VERT_KURZ[v]} & " + " & ".join(w + dw) + r" \\")
        if r != RHOS[-1]:
            zeilen.append(r"\midrule")
    kopf = (r" & Verteilung & \multicolumn{3}{c}{$W_q$ je Klasse unter PRIO} & "
            r"\multicolumn{3}{c}{$D_W$} \\" "\n"
            r"\cmidrule(lr){3-5}\cmidrule(lr){6-8}" "\n"
            r"$\rho$ & (hoch, mittel, gering) & hoch & mittel & gering & PRIO & FCFS & SPT \\")
    fuss = ("Wartezeiten in Minuten, Mittelwert $\\pm$ Halbbreite des 95-\\%-Konfidenzintervalls. "
            "$D_W$: Mittelwert der Differenz zwischen größter und kleinster Klassenwartezeit "
            "je Wiederholung.")
    tabelle("tab_A4_gruppen", "Wartezeit je Prioritätsklasse und Gruppendifferenz",
            "tab:anh_gruppen", "llcccrrr", kopf, zeilen, fuss)


def tab_differenzen(df):
    """Gepaarte Differenzen gegenüber FCFS je Wiederholung."""
    zeilen = []
    vergleiche = [("SPT", "Wq"), ("PRIO", "Wq"), ("SPT", "S_max"), ("PRIO", "D_W")]
    for r in RHOS:
        for i, v in enumerate(VERT):
            f = teil(df, r, "FCFS", v)
            werte = []
            for regel, k in vergleiche:
                d = teil(df, r, regel, v)[k].to_numpy() - f[k].to_numpy()
                m, h = ki(d)
                if k == "D_W":          # FCFS-Wert nahe null: keine Prozentangabe
                    werte.append(zpm(m, h))
                else:
                    werte.append(f"{zpm(m, h)} ({z(100 * m / f[k].mean(), 1)}~\\%)")
            erste = rho_t(r) if i == 0 else ""
            zeilen.append(f"{erste} & {VERT_KURZ[v]} & " + " & ".join(werte) + r" \\")
        if r != RHOS[-1]:
            zeilen.append(r"\midrule")
    kopf = (r"$\rho$ & Verteilung & $W_q$: SPT$-$FCFS & $W_q$: PRIO$-$FCFS & "
            r"$S_{\max}$: SPT$-$FCFS & $D_W$: PRIO$-$FCFS \\")
    fuss = ("Gepaarte Differenzen je Wiederholung (Common Random Numbers), Mittelwert $\\pm$ "
            "Halbbreite des 95-\\%-Konfidenzintervalls, in Klammern relativ zum FCFS-Wert (nicht bei $D_W$, das unter FCFS nahe null liegt). "
            "Schließt das Intervall die Null nicht ein, unterscheiden sich die Regeln.")
    t_name = "tab_A5_differenzen"
    tabelle(t_name, "Gepaarte Differenzen gegenüber FCFS", "tab:anh_differenzen",
            "llcccc", kopf, zeilen, fuss, klein=r"\scriptsize")


def main():
    AUS.mkdir(parents=True, exist_ok=True)
    stil()
    df = laden()
    # FCFS und SPT dürfen nicht von der Prioritätsverteilung abhängen (gleiche Kunden)
    for regel in ["FCFS", "SPT"]:
        for r in RHOS:
            a = teil(df, r, regel, "gleich").Wq.to_numpy()
            for v in VERT[1:]:
                assert np.allclose(a, teil(df, r, regel, v).Wq.to_numpy()), (regel, r, v)

    zusammenfassung(df).to_csv(AUS / "zusammenfassung.csv", sep=";", decimal=",",
                               index=False, encoding="utf-8-sig")
    abb_wq(df)
    abb_slowdown(df)
    abb_prio_klassen(df)

    tab_kennzahl_5(df, "tab_A1_wartezeit", "Mittlere Wartezeit $W_q$ in Minuten",
                   "tab:anh_wq", "Wq")
    tab_ueberholung(df)
    tab_slowdown(df)
    tab_prio_klassen(df)
    tab_differenzen(df)
    print("Fertig:", *sorted(p.name for p in AUS.iterdir()), sep="\n  ")


if __name__ == "__main__":
    main()
