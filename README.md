# Buzón SOL · Orientación rápida (Streamlit)

App de orientación: identifica qué significa cada notificación del buzón SOL y si hay que
avisar al cliente, crear una tarea, o informar al jefe — con el texto ya redactado para
copiar. No guarda nada entre sesiones ni necesita base de datos.

## Desplegar (mismo flujo de siempre, sin pasos extra de Google)

1. Sube `app.py`, `catalog_data.py` y `requirements.txt` a un repositorio de GitHub.
2. Entra a [share.streamlit.io](https://share.streamlit.io), inicia sesión con tu cuenta de
   GitHub, clic en "New app", elige el repositorio y `app.py` como archivo principal.
3. Clic en "Deploy". En unos minutos tienes tu URL pública (ej.
   `https://tu-app.streamlit.app`), sin login para quien la use.

No hay secrets que configurar esta vez: no hay Google Sheets ni ninguna cuenta de servicio de
por medio.

## Cómo usarla con varias empresas en la misma sesión

- **"Otra notificación (misma empresa)"**: limpia el texto y el PDF, mantiene el nombre de la
  empresa — útil cuando una misma empresa tiene varias notificaciones esa semana.
- **"Cambiar de empresa"**: limpia todo, incluyendo el nombre de la empresa.
- Refrescar el navegador también limpia todo (no hay nada que perder, ya que no se guarda
  nada), pero los botones son más rápidos porque no recargan la página completa.

## Cuando encuentren mejoras o un tipo de notificación nuevo

Pide los cambios en una conversación con Claude (idealmente subiendo este mismo código a un
Proyecto de Claude para no tener que volver a pegarlo cada vez). Con el archivo actualizado,
solo reemplaza `catalog_data.py` o `app.py` en tu repositorio de GitHub — Streamlit Cloud
vuelve a desplegar automáticamente en cuanto detecta el cambio.
