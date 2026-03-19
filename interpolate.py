import os
import glob
import pandas as pd
import numpy as np
from scipy.signal import savgol_filter
from scipy.interpolate import PchipInterpolator  # <-- HIER GEÄNDERT

# 1. Alle .ods Dateien im aktuellen Ordner suchen
dateien = glob.glob('*.ods')
# Ignoriere die Zieldatei, falls das Skript mehrmals ausgeführt wird
dateien = [d for d in dateien if 'Zusammenfassung' not in d]

if not dateien:
    print("Fehler: Keine .ods Dateien im Ordner gefunden.")
    exit()

print(f"{len(dateien)} Dateien gefunden. Starte Verarbeitung...")

rohdaten_liste = []
globale_spannungen = []

# 2. Alle Dateien einlesen und saubere Rohdaten extrahieren
for datei in dateien:
    # Extrahiert den Farbnamen aus dem Dateinamen (z.B. "Rot" aus "Rot_Diagramm.ods")
    farbe = os.path.basename(datei).split('_')[0]
    
    try:
        df = pd.read_excel(datei, engine='odf')
    except Exception as e:
        print(f"Konnte {datei} nicht lesen: {e}")
        continue
        
    # Spaltennamen bereinigen (wie zuvor)
    df = df.rename(columns={'Spannung U_A / V': 'Voltage', 'Stromstärke I_A / A': 'Current'})
    df = pd.to_numeric(df['Voltage'], errors='coerce').to_frame().join(
        pd.to_numeric(df['Current'], errors='coerce')
    ).dropna()
    
    if df.empty:
        print(f"Warnung: Keine gültigen numerischen Daten in {datei} gefunden.")
        continue
        
    # Mittelwert bei gleichen Spannungswerten bilden
    df_agg = df.groupby('Voltage', as_index=False).mean().sort_values('Voltage')
    
    rohdaten_liste.append({'farbe': farbe, 'daten': df_agg})
    globale_spannungen.extend(df_agg['Voltage'].tolist())

if not rohdaten_liste:
    print("Keine verwertbaren Daten zum Interpolieren übrig.")
    exit()

# 3. Gemeinsame Spannungsachse generieren
min_v = min(globale_spannungen)
max_v = max(globale_spannungen)
# 500 Punkte für alle vom absoluten Minimum zum absoluten Maximum
x_new = np.linspace(min_v, max_v, 500)

# DataFrame für den finalen Export vorbereiten
ergebnis_df = pd.DataFrame({'Spannung_U_V': np.round(x_new, 3)})

# 4. Filterung und Interpolation für jede Farbe
for eintrag in rohdaten_liste:
    farbe = eintrag['farbe']
    df_agg = eintrag['daten']
    
    x = df_agg['Voltage'].values
    y = df_agg['Current'].values
    
    # Savitzky-Golay Glättung
    # Savitzky-Golay Glättung (bleibt gleich, Fenstergröße 11 ist optimal!)
    window_length = min(11, len(x) // 2 * 2 + 1)
    if window_length < 3: 
        window_length = 3
    y_smooth = savgol_filter(y, window_length=window_length, polyorder=3)
        
        # --- AB HIER NEU ---
        # Lokale, überschwingungsfreie Interpolation
    pchip = PchipInterpolator(x, y_smooth)
    y_new = pchip(x_new)
        # -------------------
    
    # STRUKTURELLER SCHUTZ: 
    # Wenn die gemeinsame X-Achse den gemessenen Bereich DIESER Farbe verlässt,
    # setzen wir den Wert auf NaN (Not a Number), um fiktive Extrapolation zu verhindern.
    y_new = np.where((x_new < x.min()) | (x_new > x.max()), np.nan, y_new)
    
    p_new = x_new * y_new
    
    # Dem Ergebnis-DataFrame hinzufügen und auf 3 Stellen runden
    ergebnis_df[f'Strom_{farbe}_A'] = np.round(y_new, 3)
    ergebnis_df[f'Leistung_{farbe}_W'] = np.round(p_new, 3)

# 5. Speichern als neue .ods Datei
ausgabe_datei = 'Zusammenfassung_Interpoliert.ods'
try:
    ergebnis_df.to_excel(ausgabe_datei, index=False, engine='odf')
    print(f"\nErfolg! Alle Daten wurden zusammengeführt und in '{ausgabe_datei}' gespeichert.")
except Exception as e:
    print(f"\nFehler beim Speichern der Datei: {e}")
