"""
Catálogo oficial de tipos de notificación del buzón SOL de SUNAT, con la guía de
"avisar al cliente / crear tarea / informar al jefe", más las funciones de
normalización, coincidencia y lectura de PDF.
"""
import html
import unicodedata

import pdfplumber

DEFAULT_CATALOG = [
    {
        "id": "op",
        "categoria": "Orden de Pago (OP)",
        "keywords": ["orden de pago", "tributos declarados y no pagados", "deuda autoliquidada"],
        "significado": "Es un cobro por un tributo que la propia empresa declaró pero no pagó, o pagó parcialmente. SUNAT no está sancionando: está cobrando una deuda que ya fue autodeterminada.",
        "urgencia": "alta",
        "notaplazo": "El documento indica el plazo para pagar o reclamar. Si vence sin acción, puede iniciarse cobranza coactiva.",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT nos notificó una Orden de Pago por el tributo/período indicado en el documento, por un monto que ya se había declarado pero no se pagó (o se pagó parcialmente). Te recomendamos coordinar el pago o evaluar un fraccionamiento antes de la fecha límite, para evitar que pase a cobranza coactiva. Quedamos atentos a tu respuesta."},
        "crear_tarea": {"aplica": "si", "texto": "Revisar Orden de Pago de [Cliente]: confirmar si la deuda es correcta contra los registros contables. Coordinar pago o fraccionamiento antes del vencimiento indicado en el documento."},
        "escalar_jefe": {"aplica": "depende", "motivo": "Escala si el monto es alto, si el cliente no responde, o si hay duda sobre si la deuda es correcta."},
    },
    {
        "id": "multa",
        "categoria": "Resolución de Multa",
        "keywords": ["resolucion de multa", "sancion", "infraccion tributaria", "multa por"],
        "significado": "SUNAT está sancionando una infracción detectada, por ejemplo declarar fuera de plazo o llevar libros de forma incorrecta.",
        "urgencia": "alta",
        "notaplazo": "Los descuentos por gradualidad suelen reducirse o perderse con el tiempo: cuanto antes se revise, mejor.",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT notificó una Resolución de Multa por una infracción tributaria. Vamos a revisar si aplica algún descuento por gradualidad o pago voluntario, y te contamos los pasos a seguir antes del plazo indicado en el documento."},
        "crear_tarea": {"aplica": "si", "texto": "Identificar el código de infracción de la multa de [Cliente]. Evaluar gradualidad/descuento. Preparar reclamo si corresponde, antes del plazo del documento."},
        "escalar_jefe": {"aplica": "depende", "motivo": "Escala siempre que se vaya a presentar un reclamo formal o el monto sea significativo."},
    },
    {
        "id": "devolucion",
        "categoria": "Resolución de Devolución",
        "keywords": ["resolucion de devolucion", "devolucion de impuestos", "saldo a favor aprobado"],
        "significado": "Notificación favorable: SUNAT aprueba la devolución de un monto a favor de la empresa.",
        "urgencia": "ninguna",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], buena noticia: SUNAT aprobó la devolución a tu favor. Te avisamos en cuanto se refleje el depósito en tu cuenta."},
        "crear_tarea": {"aplica": "si", "texto": "Confirmar que el depósito de la devolución de [Cliente] se refleje en su cuenta y registrarlo contablemente."},
        "escalar_jefe": {"aplica": "no", "motivo": "No requiere escalar: es una resolución favorable."},
    },
    {
        "id": "fraccionamiento",
        "categoria": "Resolución de Fraccionamiento",
        "keywords": ["fraccionamiento", "convenio de fraccionamiento", "aplazamiento"],
        "significado": "Responde a una solicitud de fraccionamiento de deuda: puede aprobarla con un cronograma de cuotas, o desestimarla.",
        "urgencia": "media",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT respondió tu solicitud de fraccionamiento. Te compartimos el resultado y, si fue aprobado, el cronograma de cuotas a cumplir; si fue desestimado, evaluamos juntos los siguientes pasos."},
        "crear_tarea": {"aplica": "si", "texto": "Si fue aprobado: registrar el cronograma de cuotas de [Cliente] y programar recordatorios de pago. Si fue desestimado: evaluar una nueva solicitud o el pago directo."},
        "escalar_jefe": {"aplica": "depende", "motivo": "Escala si la solicitud fue desestimada y hay que decidir la alternativa."},
    },
    {
        "id": "coactiva",
        "categoria": "Ejecución / Cobranza Coactiva",
        "keywords": ["ejecucion coactiva", "cobranza coactiva", "ejecutor coactivo", "resolucion coactiva"],
        "significado": "SUNAT está iniciando o avanzando un procedimiento de cobro forzoso de una deuda no pagada. Es uno de los actos más serios del buzón.",
        "urgencia": "alta",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], es importante que sepas que SUNAT inició un procedimiento de cobranza coactiva por una deuda pendiente. Necesitamos coordinar contigo de inmediato para evaluar el pago o las alternativas, antes de que se tomen medidas adicionales."},
        "crear_tarea": {"aplica": "si", "texto": "Caso urgente — cobranza coactiva de [Cliente]: revisar la deuda, contactar al cliente hoy mismo, coordinar con el área legal/tributaria antes de responder al ejecutor coactivo."},
        "escalar_jefe": {"aplica": "si", "motivo": "Escala siempre y de inmediato: este tipo de caso requiere decisión y posible respaldo legal."},
    },
    {
        "id": "embargo",
        "categoria": "Medida de Embargo",
        "keywords": ["embargo", "trabar embargo", "medida de embargo", "retencion bancaria"],
        "significado": "SUNAT ordenó trabar una medida de embargo, por ejemplo retención de cuentas bancarias, para cobrar una deuda.",
        "urgencia": "alta",
        "notaplazo": "Esta notificación surte efecto desde su recepción, no al día hábil siguiente.",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], te contactamos con urgencia: SUNAT trabó una medida de embargo. Necesitamos coordinar de inmediato contigo para evaluar la situación y los siguientes pasos."},
        "crear_tarea": {"aplica": "si", "texto": "Caso urgente — embargo de [Cliente]: verificar qué cuenta o bien está afectado y el monto. Coordinar con el área financiera y un asesor legal hoy mismo."},
        "escalar_jefe": {"aplica": "si", "motivo": "Escala siempre y de inmediato, sin excepción."},
    },
    {
        "id": "levanta-embargo",
        "categoria": "Levantamiento de Embargo",
        "keywords": ["levantamiento de embargo", "levanta la medida de embargo", "deja sin efecto el embargo"],
        "significado": "Notificación favorable: se libera una medida de embargo que afectaba una cuenta o bien de la empresa.",
        "urgencia": "ninguna",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], buena noticia: SUNAT levantó la medida de embargo. Te confirmamos en cuanto el banco refleje el cambio."},
        "crear_tarea": {"aplica": "si", "texto": "Confirmar con el banco o entidad correspondiente que la medida de embargo de [Cliente] ya fue liberada."},
        "escalar_jefe": {"aplica": "no", "motivo": "No requiere escalar: es una resolución favorable."},
    },
    {
        "id": "detracciones",
        "categoria": "Liberación de Fondos de Detracciones",
        "keywords": ["liberacion de fondos", "detracciones", "spot", "fondos de detraccion"],
        "significado": "SUNAT autoriza liberar fondos que estaban inmovilizados en la cuenta de detracciones de la empresa.",
        "urgencia": "ninguna",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT liberó los fondos de tu cuenta de detracciones. Puedes solicitar su disposición cuando gustes."},
        "crear_tarea": {"aplica": "si", "texto": "Verificar que el monto liberado de detracciones de [Cliente] se refleje en su cuenta."},
        "escalar_jefe": {"aplica": "no", "motivo": "No requiere escalar."},
    },
    {
        "id": "fiscalizacion",
        "categoria": "Resultado de Fiscalización / Resolución de Determinación",
        "keywords": ["resolucion de determinacion", "resultado de fiscalizacion", "requerimiento de fiscalizacion", "reparos tributarios"],
        "significado": "Resultado parcial o final de un proceso de fiscalización: SUNAT detalla los reparos u observaciones encontrados y, si corresponde, la deuda determinada.",
        "urgencia": "alta",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT notificó el resultado de la fiscalización con observaciones (reparos). Vamos a revisarlas contigo y evaluar si corresponde presentar descargos o un reclamo, antes del plazo indicado en el documento."},
        "crear_tarea": {"aplica": "si", "texto": "Revisar los reparos de fiscalización de [Cliente] con el área tributaria. Evaluar descargos o reclamo antes del plazo del documento."},
        "escalar_jefe": {"aplica": "si", "motivo": "Escala siempre: requiere decidir la estrategia de defensa."},
    },
    {
        "id": "esquela",
        "categoria": "Esquela / Carta Inductiva",
        "keywords": ["esquela", "carta inductiva", "inconsistencia detectada", "se le invita a regularizar"],
        "significado": "SUNAT detectó una inconsistencia, por ejemplo entre lo declarado y lo informado por terceros, e invita a corregirla voluntariamente antes de iniciar una fiscalización formal.",
        "urgencia": "media",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT nos envió una esquela/carta inductiva señalando una inconsistencia en tu información tributaria. Vamos a revisarla contigo para corregirla voluntariamente antes del plazo indicado y evitar que escale a una fiscalización."},
        "crear_tarea": {"aplica": "si", "texto": "Revisar la inconsistencia señalada en la esquela de [Cliente] contra los registros contables. Preparar rectificatoria o sustento si corresponde, antes del plazo."},
        "escalar_jefe": {"aplica": "depende", "motivo": "Escala si no se logra resolver con claridad o si la inconsistencia es relevante."},
    },
    {
        "id": "omision",
        "categoria": "Notificación por Omisión de Declaración",
        "keywords": ["omision de declaracion", "no ha presentado su declaracion", "declaracion jurada omitida"],
        "significado": "SUNAT advierte que no se ha presentado una declaración jurada esperada para un período determinado.",
        "urgencia": "alta",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT advierte que no se ha presentado una declaración del período indicado. La vamos a presentar a la brevedad para evitar multas mayores."},
        "crear_tarea": {"aplica": "si", "texto": "Presentar la declaración omitida de [Cliente] (antes verificar si realmente falta o es un desfase del sistema)."},
        "escalar_jefe": {"aplica": "depende", "motivo": "Escala solo si no se puede resolver rápido o hay dudas."},
    },
    {
        "id": "informativo",
        "categoria": "Comunicación Informativa / Recordatorio",
        "keywords": ["comunicacion informativa", "recordatorio de obligaciones", "le recordamos", "campana", "capacitacion preventiva", "curso de capacitacion"],
        "significado": "Mensaje informativo o recordatorio general: fechas de vencimiento, campañas, invitaciones a capacitaciones. No es un acto administrativo que exija respuesta.",
        "urgencia": "ninguna",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "depende", "texto": "Solo si el mensaje trae una fecha de vencimiento u obligación relevante para [Cliente]. Si es así: Hola [Cliente], te compartimos este recordatorio de SUNAT por si te es útil."},
        "crear_tarea": {"aplica": "no", "texto": ""},
        "escalar_jefe": {"aplica": "no", "motivo": "No requiere escalar."},
    },
    {
        "id": "ose",
        "categoria": "Registro de Operadores / Proveedores de Servicios Electrónicos",
        "keywords": ["registro de operadores", "proveedores de servicios electronicos", "ose", "ple"],
        "significado": "Notificación administrativa relacionada con el registro de la empresa como operador o proveedor de servicios electrónicos, vinculado a comprobantes electrónicos.",
        "urgencia": "ninguna",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "no", "texto": ""},
        "crear_tarea": {"aplica": "no", "texto": ""},
        "escalar_jefe": {"aplica": "no", "motivo": "No requiere escalar."},
    },
]


def normalize(texto):
    """minúsculas y sin tildes, para comparar de forma robusta."""
    texto = (texto or "").lower()
    texto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def match_categoria(texto, catalogo=None):
    """Devuelve una lista de (entry, score) ordenada de mayor a menor coincidencia."""
    catalogo = catalogo if catalogo is not None else DEFAULT_CATALOG
    norm = normalize(texto)
    scored = []
    for entry in catalogo:
        hits = [k for k in entry["keywords"] if normalize(k) in norm]
        if hits:
            scored.append((entry, len(hits)))
    scored.sort(key=lambda par: par[1], reverse=True)
    return scored


def extract_pdf_text(uploaded_file):
    """Extrae el texto de un PDF subido vía st.file_uploader."""
    texto = []
    with pdfplumber.open(uploaded_file) as pdf:
        for page in pdf.pages:
            texto.append(page.extract_text() or "")
    return "\n".join(texto)


def aplicar_cliente(texto, empresa):
    """Sustituye el marcador [Cliente] por el nombre real, si se proporcionó."""
    if not texto:
        return texto
    return texto.replace("[Cliente]", empresa) if empresa else texto


_COLOR_POR_URGENCIA = {"alta": "#A8392E", "media": "#9C6F1E", "ninguna": "#3F6B52", "desconocido": "#52624D"}
_LABEL_POR_URGENCIA = {
    "alta": "ACCIÓN URGENTE",
    "media": "REVISAR Y RESPONDER",
    "ninguna": "INFORMATIVO · SIN ACCIÓN",
    "desconocido": "NO IDENTIFICADO",
}


def render_stamp_header(categoria, significado, urgencia, nota_plazo=""):
    """HTML del encabezado de resultado: el 'sello' + categoría + significado."""
    color = _COLOR_POR_URGENCIA.get(urgencia, _COLOR_POR_URGENCIA["desconocido"])
    label = _LABEL_POR_URGENCIA.get(urgencia, _LABEL_POR_URGENCIA["desconocido"])
    categoria = html.escape(categoria or "")
    significado = html.escape(significado or "")
    nota_plazo = html.escape(nota_plazo or "")
    plazo_html = (
        f'<p style="font-size:0.85rem;color:#52624D;font-style:italic;margin:6px 0 0;">⏱ {nota_plazo}</p>'
        if nota_plazo else ""
    )
    return f"""
    <div style="display:flex;gap:20px;align-items:flex-start;background:#E8EFE2;
                border:1px solid #B9C7AE;border-radius:10px;padding:20px;margin-bottom:6px;">
      <div style="flex-shrink:0;width:112px;height:112px;border:3px double {color};
                  border-radius:50%;display:flex;align-items:center;justify-content:center;
                  text-align:center;font-family:Georgia,serif;font-weight:700;font-size:0.68rem;
                  letter-spacing:0.03em;text-transform:uppercase;color:{color};
                  transform:rotate(-6deg);padding:8px;line-height:1.2;">{label}</div>
      <div style="flex:1;">
        <h3 style="font-family:Georgia,serif;margin:0 0 8px;color:#1C2B22;">{categoria}</h3>
        <p style="margin:0;font-size:0.92rem;color:#1C2B22;">{significado}</p>
        {plazo_html}
      </div>
    </div>
    """


def pill_html(aplica):
    mapa = {"si": ("SÍ", "#3F6B52", "rgba(63,107,82,0.14)"),
            "no": ("NO", "#52624D", "rgba(82,98,77,0.10)"),
            "depende": ("DEPENDE", "#9C6F1E", "rgba(156,111,30,0.14)")}
    texto, color, fondo = mapa.get(aplica, mapa["depende"])
    return (
        f'<span style="display:inline-block;padding:2px 10px;border-radius:10px;'
        f'font-size:0.72rem;font-weight:700;letter-spacing:0.02em;color:{color};'
        f'background:{fondo};">{texto}</span>'
    )
