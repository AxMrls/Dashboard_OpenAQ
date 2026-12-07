# Dashboard OpenAQ

Tablero de Streamlit para explorar mediciones de PM2.5 y PM10 de OpenAQ entre el 1 de octubre y el 10 de noviembre de 2026, en hora de Ciudad de México. Puedes filtrar por fechas y días de la semana. Todas las métricas y gráficas usan la misma selección.

## Ejecutar localmente

1. Con Python 3.13, instala las dependencias mediante `python -m pip install -r requirements.txt`.
2. Usa `secrets.toml.ejemplo` como plantilla de `.streamlit/secrets.toml` y configura `mi_token` con tu clave de OpenAQ.
3. Arranca la aplicación con `python -m streamlit run app.py`.

## Datos y cálculo

El tablero consulta la API v3 de OpenAQ para los sensores 39537 (PM2.5) y 36147 (PM10). Descarta valores negativos, no finitos, sin fecha válida o con unidades distintas de µg/m³. Promedia los registros duplicados por sensor y hora de inicio y conserva las horas que aparecen en ambas series. La API se consulta con un caché de una hora.

Los gráficos muestran la distribución de las concentraciones, los promedios por día de la semana, la correlación de Pearson y los promedios diarios. Las concentraciones están en µg/m³.

## Streamlit Community Cloud

Selecciona la rama `main` y el archivo `app.py`. Configura `mi_token` en los secretos privados de la aplicación. El archivo de secretos local está excluido de Git.
