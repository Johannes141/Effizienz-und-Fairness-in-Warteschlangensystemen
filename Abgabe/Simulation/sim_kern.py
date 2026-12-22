"""
Simulationskern: M/M/1 mit FCFS, SPT und PRIO (nicht verdrängend)
=================================================================
Seminararbeit "Effizienz und Fairness in Warteschlangensystemen"
(Paul Sturm, Johannes Hein)

Umsetzung des Versuchsplans aus Kapitel 3.4 und der Kennzahlen aus Kapitel 3.3.

* Zeiteinheit: Minuten.
* Bedienrate µ aus den Messdaten (python input.xlsx, Tabelle1, Spalte B),
  Ankunftsrate λ = ρ · µ.
* Common Random Numbers: Je Wiederholung r gibt es drei getrennte
  Zufallszahlenströme (Ankünfte, Bedienzeiten, Prioritäten). Aus den
  gleichverteilten Zufallszahlen werden die Kunden per Inversionsmethode
  erzeugt:
      Zwischenankunftszeit = −ln(1 − u) / λ
      Bedienzeit          = −ln(1 − v) / µ
      Priorität           = erste Klasse k mit w < p_1 + … + p_k
  Kunde i erhält damit unter allen Regeln und in allen Szenarien dieselben
  Zufallszahlen (u_i, v_i, w_i).
* Ablauf eines Laufs: Start im leeren System, Einschwingphase, danach
  Auswertungsfenster. Ausgewertet werden die Kunden, die im Fenster eintreffen.
  Die Simulation läuft (mit weiteren Ankünften!) weiter, bis alle diese Kunden
  bedient werden (Auslaufphase).
"""

from __future__ import annotations

import heapq
import math
from pathlib import Path

import numpy as np

# ---------------------------------------------------------------------------
# Parameter des Versuchsplans (Kapitel 3.4)
# ---------------------------------------------------------------------------
ORDNER = Path(__file__).resolve().parent
EINGABE_DATEI = ORDNER / "python input.xlsx"

REGELN = ("FCFS", "SPT", "PRIO")
KLASSEN = ("hoch", "mittel", "gering")          # Rang 0 wird zuerst bedient
AUSLASTUNGEN = (0.95, 0.75, 0.55)
PRIO_VERTEILUNGEN = {
    "gleich":     (1 / 3, 1 / 3, 1 / 3),
    "wenig_hoch": (0.1, 0.3, 0.6),
    "viel_hoch":  (0.6, 0.3, 0.1),
}
FENSTER_H = 100.0            # Auswertungsfenster in Stunden
SEED = 2026                  # Hauptlauf
SEED_TESTLAUF = 4711         # Testläufe (Einschwingphase), getrennt vom Hauptlauf

BLOCK = 8192                 # Zufallszahlen werden blockweise erzeugt


def lade_bedienrate(pfad: Path = EINGABE_DATEI) -> tuple[float, np.ndarray]:
    """µ in Kunden/min = 60 / mittlere gemessene Bedienzeit in Sekunden."""
    import openpyxl
    ws = openpyxl.load_workbook(pfad, read_only=True, data_only=True)["Tabelle1"]
    sek = np.array([r[1] for r in ws.iter_rows(min_row=2, values_only=True)
                    if isinstance(r[1], (int, float))], dtype=float)
    return 60.0 / sek.mean(), sek


MU, MESSWERTE_SEK = lade_bedienrate()

# Bedienzeitklassen für den Slowdown: Quartile der Exponentialverteilung
# x_p = −ln(1 − p) / µ  (Kapitel 3.3)
QUARTILSGRENZEN = np.array([-math.log(1 - p) / MU for p in (0.25, 0.5, 0.75)])


# ---------------------------------------------------------------------------
# Kundenstrom mit Common Random Numbers
# ---------------------------------------------------------------------------
class Zufallsstrom:
    """Liefert gleichverteilte Zufallszahlen eines Stroms in fester Reihenfolge.
    Gleicher Seed und gleiche Stromnummer ergeben immer dieselbe Folge."""

    def __init__(self, seed: int, wiederholung: int, strom: int):
        ss = np.random.SeedSequence(seed, spawn_key=(wiederholung, strom))
        self._rng = np.random.Generator(np.random.PCG64(ss))
        self.werte = np.empty(0)

    def mindestens(self, n: int) -> np.ndarray:
        while len(self.werte) < n:
            self.werte = np.concatenate([self.werte, self._rng.random(BLOCK)])
        return self.werte[:n]


class Kunden:
    """Kunden einer Wiederholung für ein Szenario (λ, Prioritätsverteilung)."""

    def __init__(self, seed: int, wiederholung: int, lam: float, prio_p, mu: float = MU):
        self.lam, self.mu = lam, mu
        self.grenzen_prio = np.cumsum(prio_p)[:-1]
        self.u = Zufallsstrom(seed, wiederholung, 0)   # Ankünfte
        self.v = Zufallsstrom(seed, wiederholung, 1)   # Bedienzeiten
        self.w = Zufallsstrom(seed, wiederholung, 2)   # Prioritäten
        self.n = 0
        self.erweitere_bis(1.0)

    def erweitere_bis(self, t_min: float):
        """Erzeugt so viele Kunden, dass die letzte Ankunft nach t_min liegt."""
        n = max(self.n, BLOCK)
        while True:
            u = self.u.mindestens(n)
            a = np.cumsum(-np.log1p(-u) / self.lam)
            if a[-1] > t_min:
                break
            n += BLOCK
        self.n = n
        self.ankunft = a
        self.bedienzeit = -np.log1p(-self.v.mindestens(n)) / self.mu
        self.prio = np.searchsorted(self.grenzen_prio, self.w.mindestens(n), side="right")


# ---------------------------------------------------------------------------
# Ereignisorientierte Simulation einer Kasse (nicht verdrängend)
# ---------------------------------------------------------------------------
def _bedienbeginn(a: np.ndarray, x: np.ndarray, prio: np.ndarray, regel: str,
                  i_von: int, i_bis: int) -> np.ndarray | None:
    """Bedienbeginn b_i aller Kunden, bis die Kunden i_von..i_bis-1 bedient werden.

    Nicht begonnene Kunden erhalten b = inf. Gibt None zurück, wenn die erzeugten
    Ankünfte nicht ausreichen (dann wird der Kundenstrom verlängert)."""
    n = len(a)
    b = np.full(n, np.inf)
    if regel == "FCFS":
        schluessel = None
    elif regel == "SPT":
        schluessel = x.tolist()                    # kürzeste Bedienzeit zuerst
    elif regel == "PRIO":
        schluessel = prio.tolist()                 # hoch (0) vor mittel vor gering
    else:
        raise ValueError(regel)

    al, xl = a.tolist(), x.tolist()
    schlange: list = []
    i = 0
    frei = 0.0                                     # Zeitpunkt, ab dem die Kasse frei ist
    offen = i_bis - i_von                          # noch nicht bediente Fensterkunden
    push, pop = heapq.heappush, heapq.heappop
    while offen > 0:
        if not schlange:
            if i >= n:
                return None
            if al[i] > frei:
                frei = al[i]
        while i < n and al[i] <= frei:
            # Gleichstand innerhalb einer Regel: FCFS über die Kundennummer
            push(schlange, (i,) if schluessel is None else (schluessel[i], i))
            i += 1
        if i >= n:                                 # es könnten Ankünfte fehlen
            return None
        k = pop(schlange)[-1]
        b[k] = frei
        frei += xl[k]
        if i_von <= k < i_bis:
            offen -= 1
    return b


def simuliere(kunden: Kunden, regel: str, einschwing_min: float, fenster_min: float):
    """Ein Simulationslauf. Gibt (Fenster-Indizes, Bedienbeginn b) zurück."""
    t_ende = einschwing_min + fenster_min
    kunden.erweitere_bis(t_ende + 60.0)
    while True:
        a = kunden.ankunft
        i_von = int(np.searchsorted(a, einschwing_min, side="left"))
        i_bis = int(np.searchsorted(a, t_ende, side="left"))
        b = _bedienbeginn(a, kunden.bedienzeit, kunden.prio, regel, i_von, i_bis)
        if b is not None:
            return i_von, i_bis, b
        kunden.erweitere_bis(a[-1] + 600.0)       # Auslaufphase braucht mehr Ankünfte


# ---------------------------------------------------------------------------
# Kennzahlen (Kapitel 3.3)
# ---------------------------------------------------------------------------
def ueberholungen(a: np.ndarray, b: np.ndarray, i_von: int, i_bis: int) -> np.ndarray:
    """n_i = Anzahl der Kunden j mit a_j > a_i und b_j < b_i (Sandmann 2006, Def. 1)
    für die Fensterkunden i. Kandidaten j sind nur Kunden, die zwischen a_i und b_i
    eintreffen."""
    idx = np.arange(i_von, i_bis)
    k = np.searchsorted(a, b[idx], side="left")    # j < k  <=>  a_j < b_i
    laenge = np.maximum(k - idx - 1, 0)
    gesamt = int(laenge.sum())
    n_i = np.zeros(len(idx), dtype=np.int64)
    if gesamt == 0:
        return n_i
    wer = np.repeat(np.arange(len(idx)), laenge)
    start = np.repeat(idx + 1 - np.concatenate([[0], np.cumsum(laenge)[:-1]]), laenge)
    j = start + np.arange(gesamt)
    np.add.at(n_i, wer, b[j] < b[idx][wer])
    return n_i


def kennzahlen(kunden: Kunden, i_von: int, i_bis: int, b: np.ndarray, rho: float) -> dict:
    a = kunden.ankunft[:len(b)]
    sl = slice(i_von, i_bis)
    wq = b[sl] - a[sl]
    x = kunden.bedienzeit[sl]
    pr = kunden.prio[sl]
    n = len(wq)

    erg = {"N": n, "Wq": wq.mean(), "P_Warten": float(np.mean(wq > 0))}

    # Reihenfolgenfairness: Überholungsrate
    n_i = ueberholungen(a, b, i_von, i_bis)
    erg["Ueberholungsrate"] = n_i.mean()
    erg["Anteil_ueberholt"] = float(np.mean(n_i > 0))

    # Proportionale Fairness: Slowdown je Bedienzeitklasse, Verhältnis der Summen
    klasse = np.searchsorted(QUARTILSGRENZEN, x, side="right")
    s = []
    for k in range(4):
        m = klasse == k
        s_k = (wq[m] + x[m]).sum() / x[m].sum() if m.any() else np.nan
        erg[f"S_Q{k + 1}"] = s_k
        s.append(s_k)
    erg["S_max"] = np.nanmax(s)
    erg["S_max_ueber_Kriterium"] = bool(erg["S_max"] > 1 / (1 - rho))

    # Gruppenfairness: Wq je Prioritätsklasse und maximale Gruppendifferenz
    wq_k = []
    for k, name in enumerate(KLASSEN):
        m = pr == k
        w = wq[m].mean() if m.any() else np.nan
        erg[f"Wq_{name}"] = w
        erg[f"N_{name}"] = int(m.sum())
        wq_k.append(w)
    erg["D_W"] = np.nanmax(wq_k) - np.nanmin(wq_k)
    return erg


# ---------------------------------------------------------------------------
# Theoriewerte für die Verifikation (Kapitel 3.6)
# ---------------------------------------------------------------------------
def theorie(rho: float, prio_p, mu: float = MU) -> dict:
    """Stationäre Wartezeiten im M/M/1-Modell.
    FCFS: Wq = ρ/(µ − λ).  PRIO (nicht verdrängend, Zukerman 2025, S. 252 f.):
    Wq(j) = E[R] / ((1 − σ_{j−1})(1 − σ_j)) mit E[R] = ρ/µ.
    SPT (nicht verdrängend, stetige Bedienzeiten): Wq(x) = E[R] / (1 − ρ(x))²,
    ρ(x) = λ ∫_0^x t f(t) dt, numerisch über die Bedienzeitverteilung gemittelt."""
    lam = rho * mu
    er = rho / mu
    t = {"FCFS_Wq": rho / (mu - lam), "P_Warten": rho}
    sigma = np.concatenate([[0.0], np.cumsum(np.array(prio_p) * rho)])
    for j, name in enumerate(KLASSEN):
        t[f"PRIO_Wq_{name}"] = er / ((1 - sigma[j]) * (1 - sigma[j + 1]))
    t["PRIO_Wq"] = sum(p * t[f"PRIO_Wq_{n}"] for p, n in zip(prio_p, KLASSEN))
    xs = np.linspace(0, 40 / mu, 400_001)
    f = mu * np.exp(-mu * xs)
    rho_x = rho * (1 - np.exp(-mu * xs) * (1 + mu * xs))
    t["SPT_Wq"] = float(np.trapz(er / (1 - rho_x) ** 2 * f, xs))
    return t
