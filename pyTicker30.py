import yfinance as yf
from datetime import datetime, timedelta
import json
from pathlib import Path
import pandas as pd
import requests
import sys

# Fuerza UTF-8 para que los acentos se escriban bien al redirigir salida a archivo.
sys.stdout.reconfigure(encoding='utf-8')  # type: ignore[attr-defined]

# Guarda la salida de cada ejecución en un archivo con marca de tiempo.
output_path = Path(__file__).with_name(f"Output_{datetime.now():%Y%m%d_%H%M%S}.txt")
sys.stdout = output_path.open('w', encoding='utf-8')

# Tickers a analizar, definidos en el archivo de configuración.
config_path = Path(__file__).with_name('tickers.json')
with config_path.open(encoding='utf-8') as config_file:
    tickers = json.load(config_file)['tickers']

# Calcular fechas
fecha_fin = datetime.now()
fecha_inicio = fecha_fin - timedelta(days=40)  # Descargamos 40 días para asegurar 30 días hábiles
# Fechas para YTD
fecha_inicio_ytd = datetime(fecha_fin.year, 1, 1)

# Obtener el valor actual del dólar en CLP
try:
    valor_dolar_clp = requests.get("https://mindicador.cl/api/dolar").json()['serie'][0]['valor']
except Exception:
    valor_dolar_clp = None

# Diccionario para almacenar resultados
resultados = {}

print("Calculando rentabilidades de los últimos 30 días...")
print("-" * 80)

# Descargar datos históricos para todos los tickers en paralelo
historical_data = {ticker: yf.Ticker(ticker).history(start=fecha_inicio, end=fecha_fin) for ticker in tickers}

for ticker, hist in historical_data.items():
    try:
        if len(hist) < 2:
            print(f"{ticker}: No hay datos suficientes")
            continue

        # Obtener los últimos 30 días de datos disponibles
        hist_30d = hist.tail(30)

        # Calcular rentabilidad acumulada 30 días
        precio_inicial = hist_30d['Close'].iloc[0]
        precio_final = hist_30d['Close'].iloc[-1]
        rentabilidad = ((precio_final - precio_inicial) / precio_inicial) * 100

        # Calcular rentabilidad YTD
        # Descargar datos YTD
        hist_ytd = yf.Ticker(ticker).history(start=fecha_inicio_ytd, end=fecha_fin)
        if len(hist_ytd) < 2:
            rentabilidad_ytd = None
            precio_inicial_ytd = None
            precio_final_ytd = None
        else:
            precio_inicial_ytd = hist_ytd['Close'].iloc[0]
            precio_final_ytd = hist_ytd['Close'].iloc[-1]
            rentabilidad_ytd = ((precio_final_ytd - precio_inicial_ytd) / precio_inicial_ytd) * 100

        # Obtener capitalización de mercado y moneda
        info = yf.Ticker(ticker).info
        capitalizacion = info.get('marketCap', 'N/A')
        moneda = info.get('currency', 'N/A')

        # Convertir capitalización de CLP a USD si aplica
        if moneda == 'CLP' and isinstance(capitalizacion, (int, float)) and valor_dolar_clp:
            capitalizacion_formateada = f"{capitalizacion / valor_dolar_clp:,.2f} USD"
        elif isinstance(capitalizacion, (int, float)):
            capitalizacion_formateada = f"{capitalizacion:,.2f} {moneda}"
        else:
            capitalizacion_formateada = "N/A"

        # Guardar resultados
        resultados[ticker] = {
            'Precio Inicial': round(precio_inicial, 2),
            'Precio Final': round(precio_final, 2),
            'Rentabilidad': round(rentabilidad, 2),
            'Días analizados': len(hist_30d),
            'Moneda': moneda,
            'Precio Inicial YTD': round(precio_inicial_ytd, 2) if precio_inicial_ytd is not None else 'N/A',
            'Precio Final YTD': round(precio_final_ytd, 2) if precio_final_ytd is not None else 'N/A',
            'Rentabilidad YTD': round(rentabilidad_ytd, 2) if rentabilidad_ytd is not None else 'N/A',
        }

        # ...existing code...

    except Exception as e:
        print(f"{ticker}: Error - {str(e)}")

print("-" * 80)

# Crear DataFrame con resultados
df_resultados = pd.DataFrame(resultados).T
df_resultados = df_resultados.sort_values('Rentabilidad', ascending=False)

# Build formatted cell strings first so widths match exactly
tickers_list = list(df_resultados.index)
precio_inicial_cells = [f"$ {v:,.2f}" for v in df_resultados['Precio Inicial']]
precio_final_cells = [f"$ {v:,.2f}" for v in df_resultados['Precio Final']]
rent_cells = [f"{v:+.2f}%" for v in df_resultados['Rentabilidad']]
mon_cells = [str(v) for v in df_resultados['Moneda']]
precio_inicial_ytd_cells = [f"$ {v:,.2f}" if v != 'N/A' else 'N/A' for v in df_resultados['Precio Inicial YTD']]
precio_final_ytd_cells = [f"$ {v:,.2f}" if v != 'N/A' else 'N/A' for v in df_resultados['Precio Final YTD']]
rent_ytd_cells = [f"{v:+.2f}%" if v != 'N/A' else 'N/A' for v in df_resultados['Rentabilidad YTD']]

# Determine widths (minimums to keep it tidy)
w_ticker = max(8, max(len(t) for t in tickers_list))
w_pini = max(len("Precio Inicial"), max(len(s) for s in precio_inicial_cells))
w_pfin = max(len("Precio Final"), max(len(s) for s in precio_final_cells))
w_rent = max(len("Rentabilidad"), max(len(s) for s in rent_cells))
w_mon = max(len("Moneda"), max(len(s) for s in mon_cells))
w_pini_ytd = max(len("Precio Inicial YTD"), max(len(s) for s in precio_inicial_ytd_cells))
w_pfin_ytd = max(len("Precio Final YTD"), max(len(s) for s in precio_final_ytd_cells))
w_rent_ytd = max(len("Rentabilidad YTD"), max(len(s) for s in rent_ytd_cells))

# Build header using same widths
header_parts = [
    'TICKER'.ljust(w_ticker),
    'PRECIO INI'.rjust(w_pini),
    'PRECIO FIN'.rjust(w_pfin),
    'RENTAB.'.rjust(w_rent),
    'INI YTD'.rjust(w_pini_ytd),
    'FIN YTD'.rjust(w_pfin_ytd),
    'YTD'.rjust(w_rent_ytd),
    'MONEDA'.rjust(w_mon),
]
header = "+" + "+".join(["-" * (w_ticker + 2), "-" * (w_pini + 2), "-" * (w_pfin + 2), "-" * (w_rent + 2), "-" * (w_pini_ytd + 2), "-" * (w_pfin_ytd + 2), "-" * (w_rent_ytd + 2), "-" * (w_mon + 2)]) + "+"
header_titles = "| " + " | ".join(header_parts) + " |"

print("\n")
print("-" * len(header))
print(header)
print("-" * len(header))

# Print rows using the preformatted cell strings and exact widths
print("\n" + header)
print(header_titles)
print(header)
for t, p_ini, p_fin, r, p_ini_ytd, p_fin_ytd, r_ytd, m in zip(
        tickers_list, precio_inicial_cells, precio_final_cells, rent_cells,
        precio_inicial_ytd_cells, precio_final_ytd_cells, rent_ytd_cells, mon_cells):
    line = (
        f"| {t:<{w_ticker}} "
        f"| {p_ini:>{w_pini}} "
        f"| {p_fin:>{w_pfin}} "
        f"| {r:>{w_rent}} "
        f"| {p_ini_ytd:>{w_pini_ytd}} "
        f"| {p_fin_ytd:>{w_pfin_ytd}} "
        f"| {r_ytd:>{w_rent_ytd}} "
        f"| {m:>{w_mon}} |"
    )
    print(line)
print(header)

# Estadísticas

print("\n" + "+" + "=" * (len(header) - 2) + "+")
print("|" + " " * (len(header) - 2) + "|")
print("|" + " ESTADISTICAS ".ljust(len(header) - 2) + "|")
print("|" + " " * (len(header) - 2) + "|")
print("+" + "=" * (len(header) - 2) + "+")
print(f"| Rentab. promedio 30d: {df_resultados['Rentabilidad'].mean():.2f}%".ljust(len(header) - 1) + "|")
print(f"| Mejor 30d: {df_resultados['Rentabilidad'].idxmax()} ({df_resultados['Rentabilidad'].max():.2f}%)".ljust(len(header) - 1) + "|")
print(f"| Peor 30d: {df_resultados['Rentabilidad'].idxmin()} ({df_resultados['Rentabilidad'].min():.2f}%)".ljust(len(header) - 1) + "|")
rent_ytd_valid = df_resultados[df_resultados['Rentabilidad YTD'] != 'N/A']['Rentabilidad YTD']
if not rent_ytd_valid.empty:
    print(f"| Rentab. promedio YTD: {rent_ytd_valid.mean():.2f}%".ljust(len(header) - 1) + "|")
    print(f"| Mejor YTD: {rent_ytd_valid.idxmax()} ({rent_ytd_valid.max():.2f}%)".ljust(len(header) - 1) + "|")
    print(f"| Peor YTD: {rent_ytd_valid.idxmin()} ({rent_ytd_valid.min():.2f}%)".ljust(len(header) - 1) + "|")
else:
    print("| No hay datos suficientes para YTD.".ljust(len(header) - 1) + "|")
print("+" + "=" * (len(header) - 2) + "+")

sys.stdout.close()

