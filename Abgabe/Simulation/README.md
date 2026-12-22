# Effizienz und Fairness in Warteschlangensystemen – Simulation

Simulationsmodell zur Seminararbeit „Effizienz und Fairness in Warteschlangensystemen: Eine simulationsbasierte Untersuchung verschiedener Bedienregeln unter unterschiedlichen Systembedingungen“ (Paul Sturm, Johannes Hein; Lehrstuhl für Wirtschaftsinformatik und Business Analytics, Universität Würzburg).

## Modell

- Ereignisorientierte Simulation eines **M/M/1-Modells** (eine Kasse, unbegrenzter Warteraum).
- Drei **nicht verdrängende Bedienregeln**: FCFS, SPT (kürzeste Bedienzeit zuerst) und PRIO (drei Prioritätsklassen hoch/mittel/gering, zufällig und unabhängig von der Bedienzeit vergeben).
- Die **Bedienrate µ** wird aus den gemessenen Bedienzeiten berechnet (µ ≈ 0,92 Kunden/min). Die **Ankunftsrate** ergibt sich je Szenario als λ = ρ · µ.
- **Szenarien (3 × 3 je Regel):**
  - Auslastung ρ ∈ {0,95; 0,75; 0,55}
  - Prioritätsverteilung (hoch, mittel, gering) ∈ {(1/3; 1/3; 1/3), (0,1; 0,3; 0,6), (0,6; 0,3; 0,1)}
- **Versuchsplan:** 500 Wiederholungen je Szenario und Regel, Einschwingphase 50 h, Auswertungsfenster 100 h, danach eine Auslaufphase, bis alle Kunden des Fensters bedient sind. Alle Regeln werden mit denselben Zufallszahlen simuliert (Common Random Numbers).
- **Kennzahlen:**
  - mittlere Wartezeit W_q (Effizienz)
  - Überholungsrate und Anteil überholter Kunden (Reihenfolgenfairness)
  - Slowdown je Bedienzeitquartil und S_max (proportionale Fairness)
  - Wartezeit je Prioritätsklasse und maximale Gruppendifferenz D_W (Gruppenfairness)

## Dateien

| Datei / Ordner | Inhalt |
|---|---|
| `sim_kern.py` | Parameter, Erzeugung der Kunden, Simulation der drei Regeln, Kennzahlen und Theoriewerte zur Verifikation |
| `einschwingphase.py` | Testläufe zur Bestimmung der Einschwingphase (Welch-Verfahren, MSER-5) |
| `hauptlauf.py` | Hauptlauf aller Szenarien und Prüflauf mit automatischen Vergleichen gegen die Theorie |
| `auswertung.py` | Konfidenzintervalle, Abbildungen für Kapitel 4 und LaTeX-Tabellen für den Anhang |
| `python input.xlsx` | Gemessene Bedienzeiten (Blatt `Tabelle1`, Spalte B, in Sekunden, 316 Kunden). Wird von `sim_kern.py` eingelesen, der Dateiname darf nicht geändert werden. |
| `Messung Warteschlangen-2.xlsx` | Rohdaten der Erhebung sowie Kolmogorov-Smirnov-, Chi-Quadrat- und Pollaczek-Khinchine-Rechnung (Kapitel 3.1 und 3.2) |
| `ergebnisse_v2/` | Ergebnisse der Läufe, wie sie in der Arbeit verwendet werden (siehe unten) |

## Installation

Getestet mit Python 3.11.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Die Versionen in `requirements.txt` sind fest vorgegeben, damit die Ergebnisse exakt reproduzierbar bleiben.

## Ausführung

Die Skripte werden im Ordner dieses Repositorys gestartet. Die Ergebnisse liegen bereits in `ergebnisse_v2/`. Ein erneuter Lauf ist nur zur Kontrolle nötig.

```bash
# 1. Einschwingphase bestimmen (optional, Kapitel 3.5)
python3 einschwingphase.py

# 2. Prüflauf mit Vergleich gegen die Theorie (optional, Kapitel 3.6)
python3 hauptlauf.py pruefung

# 3. Hauptlauf: 9 Szenarien × 3 Regeln × 500 Wiederholungen = 13.500 Läufe
python3 hauptlauf.py

# 4. Dieselben Prüfungen auf die Ergebnisse des Hauptlaufs (Kapitel 3.6)
python3 hauptlauf.py pruefung-hauptlauf

# 5. Auswertung: Abbildungen und Tabellen
python3 auswertung.py
```

Schritt 1 legt die Einschwingphase nicht automatisch fest. Der gewählte Wert von 50 h steht als Konstante `EINSCHWING_GEWAEHLT_H` in `einschwingphase.py` und wird von `hauptlauf.py` übernommen. Die Läufe werden auf alle Prozessorkerne verteilt, die Laufzeit hängt vom Rechner ab.

## Startwerte

| Lauf | Startwert |
|---|---|
| Hauptlauf | `SEED = 2026` |
| Testläufe zur Einschwingphase | `SEED_TESTLAUF = 4711` |
| Prüflauf (`hauptlauf.py pruefung`) | `SEED_TESTLAUF + 1 = 4712` |

Jede Wiederholung erhält eigene Zufallszahlenströme für Ankünfte, Bedienzeiten und Prioritäten. Sie werden aus Startwert, Nummer der Wiederholung und Nummer des Stroms abgeleitet. Mit denselben Startwerten und Paketversionen entstehen dieselben Ergebnisse.

## Ergebnisse (`ergebnisse_v2/`)

CSV-Dateien verwenden `;` als Trennzeichen und `,` als Dezimalzeichen.

| Datei | Inhalt | Kapitel |
|---|---|---|
| `einschwingphase/einschwingphase.csv`, `welch_rho_*.png` | Ergebnisse von Welch-Verfahren und MSER-5 je Auslastung | 3.5 |
| `pruefungen.csv` | Prüflauf (100 Wiederholungen, Startwert 4712): Logikprüfungen und Vergleich mit den M/M/1-Theoriewerten | 3.6 |
| `pruefungen_hauptlauf.csv` | dieselben Prüfungen auf die 500 Wiederholungen des Hauptlaufs | 3.6 |
| `einzelergebnisse.csv` | Alle Kennzahlen aller 13.500 Läufe | 4 |
| `auswertung/zusammenfassung.csv` | Mittelwert und Halbbreite des 95-%-Konfidenzintervalls je Kennzahl, Regel und Szenario | 4 |
| `auswertung/abb_wq.pdf`, `abb_slowdown.pdf`, `abb_prio_klassen.pdf` | Abbildungen | 4 |
| `auswertung/tab_A1_…` bis `tab_A5_…tex` | Ergebnistabellen | Anhang |

### Aufbau der Prüfdateien

Jede Zeile ist eine Prüfung für genau eine Regel und ein Szenario. Die Spalte *Fragestellung* formuliert in einem Satz, was die Prüfung klärt.

- **Art = Logik:** Eigenschaften, die in jedem Lauf exakt gelten müssen: Unter FCFS wird niemand überholt, unter allen Regeln warten dieselben Kunden, und PRIO mit nur einer Klasse liefert denselben Bedienbeginn wie FCFS. Sollwert ist jeweils 0, die Spalte *Simulation* enthält die größte gefundene Abweichung.
- **Art = Theorie:** Mittelwert über die Wiederholungen mit 95-%-Konfidenzintervall (*KI unten*, *KI oben*) gegen den exakten M/M/1-Wert (*Sollwert*). *Bestanden* heißt: Der Sollwert liegt im Konfidenzintervall. *Abweichung in %* zeigt die Größe der Abweichung unabhängig davon.

FCFS und SPT hängen nicht von der Prioritätsverteilung ab und werden daher einmal je Auslastung geprüft. PRIO wird je Prioritätsverteilung und je Klasse geprüft.
