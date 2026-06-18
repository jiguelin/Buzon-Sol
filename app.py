import streamlit as st

import catalog_data as cd

st.set_page_config(page_title="Buzón SOL · Orientación rápida", page_icon="🗂️", layout="wide")

CSS = """
<style>
  .stApp { background-color: #F3F6EF; }
  .block-container { padding-top: 2rem; max-width: 1000px; }
  h1, h2, h3 { font-family: Georgia, 'Iowan Old Style', serif; }
  .stTabs [data-baseweb="tab"] { font-size: 0.95rem; }
  div[data-testid="stExpander"] { border: 1px solid #D3DECB; border-radius: 8px; }
  .guia-bloque { background:#FCFDFA; border-left:3px solid #A8392E; border-radius:0 6px 6px 0;
                 padding:10px 14px; margin:6px 0 2px; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

st.markdown(
    """
    <div style="display:flex;align-items:flex-start;gap:18px;margin-bottom:4px;">
      <div style="flex-shrink:0;width:54px;height:54px;border:2px solid #1C2B22;border-radius:50%;
                  display:flex;align-items:center;justify-content:center;font-family:Georgia,serif;
                  font-weight:700;font-size:0.85rem;transform:rotate(-4deg);color:#1C2B22;">SOL</div>
      <div>
        <h1 style="font-size:1.55rem;margin:4px 0 4px;color:#1C2B22;">Buzón SOL · Orientación rápida</h1>
        <p style="color:#52624D;margin:0;max-width:600px;">Pega el texto o sube el PDF de una
        notificación. Te decimos qué significa, si hay que avisar al cliente, crear una tarea, o
        informarte a ti — con el texto ya redactado para copiar.</p>
        <p style="color:#52624D;font-size:0.78rem;margin:8px 0 0;">No guarda nada entre sesiones:
        cada análisis vive solo en esta pantalla.</p>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------- estado ----------
if "empresa_version" not in st.session_state:
    st.session_state.empresa_version = 0
if "item_version" not in st.session_state:
    st.session_state.item_version = 0
if "ultimo_resultado" not in st.session_state:
    st.session_state.ultimo_resultado = None

tab1, tab2 = st.tabs(["📋 Nueva revisión", f"📚 Catálogo de referencia ({len(cd.DEFAULT_CATALOG)})"])

# =====================================================================
# TAB 1 — Nueva revisión
# =====================================================================
with tab1:
    col_r1, col_r2 = st.columns([1, 1])
    with col_r1:
        if st.button("🔄 Otra notificación (misma empresa)"):
            st.session_state.item_version += 1
            st.session_state.ultimo_resultado = None
    with col_r2:
        if st.button("🏢 Cambiar de empresa"):
            st.session_state.empresa_version += 1
            st.session_state.item_version += 1
            st.session_state.ultimo_resultado = None

    empresa_key = f"empresa_{st.session_state.empresa_version}"
    texto_key = f"texto_{st.session_state.item_version}"
    pdf_key = f"pdf_{st.session_state.item_version}"

    empresa = st.text_input(
        "Empresa / cliente (opcional, para personalizar los textos)",
        placeholder="Ej. Comercial Andina SAC", key=empresa_key,
    )
    texto = st.text_area(
        "Título o texto de la notificación", height=130, key=texto_key,
        placeholder="Pega aquí lo que aparece en el buzón SOL: título, asunto o el cuerpo del mensaje",
    )
    pdf_file = st.file_uploader("PDF adjunto (opcional)", type=["pdf"], key=pdf_key)

    if st.button("Analizar notificación", type="primary"):
        texto_pdf = ""
        if pdf_file is not None:
            try:
                texto_pdf = cd.extract_pdf_text(pdf_file)
            except Exception:
                st.warning("No se pudo leer el PDF automáticamente. Si tienes el texto, pégalo arriba.")
        texto_completo = (texto.strip() + " " + texto_pdf).strip()
        if not texto_completo:
            st.error("Pega un texto o sube un PDF para analizar.")
        else:
            resultados = cd.match_categoria(texto_completo)
            st.session_state.ultimo_resultado = {"empresa": empresa.strip(), "resultados": resultados}

    if st.session_state.ultimo_resultado:
        r = st.session_state.ultimo_resultado
        resultados = r["resultados"]
        empresa_actual = r["empresa"]
        st.markdown("---")

        if not resultados:
            st.markdown(
                cd.render_stamp_header(
                    "No encontramos una coincidencia clara",
                    "Revisa el documento manualmente en SUNAT Operaciones en Línea. Si es un tipo "
                    "de notificación nuevo y frecuente, vale la pena agregarlo al catálogo.",
                    "desconocido",
                ),
                unsafe_allow_html=True,
            )
        else:
            top_score = resultados[0][1]
            principales = [e for e, s in resultados if s == top_score]
            otras = [e for e, s in resultados if s < top_score]

            for entry in principales:
                st.markdown(
                    cd.render_stamp_header(entry["categoria"], entry["significado"], entry["urgencia"], entry.get("notaplazo", "")),
                    unsafe_allow_html=True,
                )

                # --- avisar al cliente ---
                ac = entry["avisar_cliente"]
                st.markdown(f"**📨 ¿Avisar al cliente?** &nbsp; {cd.pill_html(ac['aplica'])}", unsafe_allow_html=True)
                if ac.get("texto"):
                    st.code(cd.aplicar_cliente(ac["texto"], empresa_actual), language=None)

                # --- crear tarea ---
                ct = entry["crear_tarea"]
                st.markdown(f"**🗂️ ¿Crear una tarea?** &nbsp; {cd.pill_html(ct['aplica'])}", unsafe_allow_html=True)
                if ct.get("texto"):
                    st.code(cd.aplicar_cliente(ct["texto"], empresa_actual), language=None)

                # --- informar al jefe ---
                ej = entry["escalar_jefe"]
                st.markdown(
                    f"**📞 ¿Informarte a ti?** &nbsp; {cd.pill_html(ej['aplica'])} &nbsp; "
                    f"<span style='font-size:0.85rem;color:#52624D;'>{ej.get('motivo','')}</span>",
                    unsafe_allow_html=True,
                )
                st.markdown("&nbsp;", unsafe_allow_html=True)

            if otras:
                st.caption("También coincide parcialmente con: " + ", ".join(e["categoria"] for e in otras[:3]))

# =====================================================================
# TAB 2 — Catálogo de referencia
# =====================================================================
with tab2:
    st.caption(
        "Catálogo base de tipos de notificación del buzón SOL. Si encuentras un tipo que no está "
        "aquí, pídele a quien mantiene esta herramienta que lo agregue."
    )
    badge = {"alta": "🔴 Alta", "media": "🟠 Media", "ninguna": "🟢 Ninguna"}
    for e in cd.DEFAULT_CATALOG:
        with st.expander(f"{e['categoria']} — {badge.get(e['urgencia'], e['urgencia'])}"):
            st.write(e["significado"])
            if e.get("notaplazo"):
                st.caption(f"⏱ {e['notaplazo']}")
            st.markdown(
                f"Avisar cliente: {cd.pill_html(e['avisar_cliente']['aplica'])} &nbsp;&nbsp; "
                f"Crear tarea: {cd.pill_html(e['crear_tarea']['aplica'])} &nbsp;&nbsp; "
                f"Informar a ti: {cd.pill_html(e['escalar_jefe']['aplica'])}",
                unsafe_allow_html=True,
            )

st.markdown("---")
st.caption(
    "Esta herramienta es una guía de primera orientación, no un reemplazo de la asesoría de un "
    "contador tributarista o abogado para casos de fiscalización, cobranza coactiva o embargo. "
    "El plazo exacto siempre está en el propio documento: verifícalo antes de actuar. Los textos "
    "sugeridos son un punto de partida — revísalos y completa los datos entre corchetes antes de enviarlos."
)
