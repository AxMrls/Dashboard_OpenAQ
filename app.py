import hashlib

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

SENSORS = {"PM2.5": 39537, "PM10": 36147}
START = "2026-10-01T00:00:00-06:00"
END = "2026-11-10T23:59:59-06:00"
ZONE = "America/Mexico_City"
DAYS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
COLORS = {"PM2.5": "#0072B2", "PM10": "#E69F00"}


def paired_data(results):
    series = {}
    for name, items in results.items():
        records = []
        for item in items:
            parameter = item.get("parameter") or {}
            if parameter.get("units") not in {"µg/m³", "μg/m³", "ug/m3", "µg/m3"}:
                continue
            period = item.get("period") or {}
            timestamp = period.get("datetimeFrom") or item.get("datetimeFrom") or {}
            records.append((timestamp.get("utc") or timestamp.get("local"), item.get("value")))
        frame = pd.DataFrame(records, columns=["Fecha", name])
        frame["Fecha"] = pd.to_datetime(frame["Fecha"], utc=True, errors="coerce", format="mixed").dt.tz_convert(ZONE)
        frame[name] = pd.to_numeric(frame[name], errors="coerce")
        frame = frame.dropna()
        frame = frame[frame[name].ge(0) & frame[name].lt(float("inf"))]
        series[name] = frame.groupby("Fecha")[name].mean()
    return pd.concat(series, axis=1, join="inner").sort_index().reset_index()


@st.cache_data(ttl=3600, show_spinner="Consultando OpenAQ…")
def fetch_data(token_digest, _token):
    results = {}
    with requests.Session() as session:
        for name, sensor in SENSORS.items():
            items = []
            for page in range(1, 21):
                response = session.get(
                    f"https://api.openaq.org/v3/sensors/{sensor}/measurements",
                    headers={"X-API-Key": _token},
                    params={"datetime_from": START, "datetime_to": END, "limit": 1000, "page": page},
                    timeout=(8, 30),
                    allow_redirects=False,
                )
                if response.status_code != 200:
                    raise ValueError(f"OpenAQ respondió con HTTP {response.status_code}.")
                batch = response.json()["results"]
                items.extend(batch)
                if len(batch) < 1000:
                    break
            else:
                raise ValueError("La consulta excedió el límite de páginas.")
            results[name] = items
    return paired_data(results)


def dashboard():
    st.set_page_config(page_title="AirQuality Dashboard", page_icon="🌐", layout="wide")
    st.title("AirQuality Dashboard")
    st.caption("OpenAQ · PM2.5 y PM10 · 1 oct–10 nov de 2026 · Hora de Ciudad de México")
    try:
        token = st.secrets["mi_token"].strip()
    except (FileNotFoundError, KeyError, AttributeError):
        st.error("Configura mi_token en los secretos de Streamlit.")
        return
    if not token:
        st.error("Configura mi_token en los secretos de Streamlit.")
        return
    try:
        data = fetch_data(hashlib.sha256(token.encode()).hexdigest(), token)
    except requests.RequestException:
        st.error("No fue posible completar la conexión con OpenAQ. Vuelve a cargar el tablero.")
        return
    except (ValueError, KeyError, TypeError):
        st.error("OpenAQ devolvió un error o datos con un formato inesperado.")
        return
    if data.empty:
        st.warning("No hay mediciones válidas con fecha y hora coincidentes.")
        return

    dates = data["Fecha"].dt.date
    start, end = dates.min(), dates.max()
    selected = st.sidebar.date_input("Rango de fechas", (start, end), min_value=start, max_value=end)
    days = st.sidebar.multiselect("Días de la semana", DAYS, default=DAYS)
    st.sidebar.caption("Las gráficas y las métricas se actualizan con ambos filtros.")
    if len(selected) != 2:
        st.info("Selecciona la fecha final del rango.")
        return
    day_numbers = [DAYS.index(day) for day in days]
    filtered = data.loc[dates.between(*selected) & data["Fecha"].dt.day_of_week.isin(day_numbers)].copy()
    if filtered.empty:
        st.info("No hay mediciones para los filtros seleccionados.")
        return

    names = list(SENSORS)
    mean = filtered[names].mean()
    median = filtered[names].median()
    correlation = filtered[names[0]].corr(filtered[names[1]]) if len(filtered) > 1 else float("nan")
    metrics = st.columns(3)
    metrics[0].metric("Horas emparejadas", f"{len(filtered):,}")
    for column, name in zip(metrics[1:], names):
        column.metric(f"{name} promedio", f"{mean[name]:.1f} µg/m³")

    filtered["Día"] = filtered["Fecha"].dt.day_of_week.map(dict(enumerate(DAYS)))
    weekday = filtered.groupby("Día")[names].mean().reindex(DAYS).dropna(how="all")
    daily = filtered.set_index("Fecha")[names].resample("D").mean()
    long = filtered.melt(id_vars="Fecha", value_vars=names, var_name="Partícula", value_name="µg/m³")
    chart_colors = dict(color_discrete_sequence=list(COLORS.values()))
    figures = [
        px.box(long, x="Partícula", y="µg/m³", color="Partícula", color_discrete_map=COLORS,
               title=f"Medianas • PM2.5 {median.iloc[0]:.1f} y PM10 {median.iloc[1]:.1f} µg/m³"),
        px.bar(weekday, barmode="group", labels={"value": "µg/m³", "variable": "Partícula"},
               title=f"{weekday['PM10'].idxmax()} registra el mayor promedio de PM10", **chart_colors),
        px.scatter(filtered, x="PM2.5", y="PM10", hover_data=["Fecha"],
                   labels={"PM2.5": "PM2.5 (µg/m³)", "PM10": "PM10 (µg/m³)"},
                   title=f"Relación entre partículas • r = {correlation:.2f}" if pd.notna(correlation)
                   else "Relación entre partículas • correlación no disponible", **chart_colors),
        px.line(daily, markers=True, labels={"value": "µg/m³", "variable": "Partícula"},
                title=f"Mayor promedio diario de PM10 • {daily['PM10'].max():.1f} µg/m³",
                **chart_colors),
    ]
    for index, figure in enumerate(figures):
        if index % 2 == 0:
            columns = st.columns(2)
        figure.update_layout(height=340, margin=dict(l=18, r=18, t=54, b=24),
                             title_font_size=15, legend=dict(orientation="h", y=1.02))
        if index == 0:
            figure.update_layout(showlegend=False)
        columns[index % 2].plotly_chart(figure, width="stretch", key=f"chart-{index}")
    st.caption("Fuente: OpenAQ API v3 · Sensores 39537 y 36147 · Caché de una hora")


if __name__ == "__main__":
    dashboard()
