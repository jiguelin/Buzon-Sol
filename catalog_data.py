"""
Catálogo de tipos de notificación del buzón SOL de SUNAT, con la guía de
"avisar al cliente / crear tarea / informar al jefe", más las funciones de
normalización, coincidencia y lectura de PDF.
Versión 2 — incluye tipos aduaneros y casos reales del equipo.
"""
import html
import unicodedata

import pdfplumber

DEFAULT_CATALOG = [

    # ─── TRIBUTARIOS ──────────────────────────────────────────────────────────

    {
        "id": "op",
        "categoria": "Orden de Pago (OP)",
        "keywords": [
            "orden de pago", "notificacion de orden de pago",
            "tributos declarados y no pagados", "deuda autoliquidada",
        ],
        "significado": (
            "Es un cobro por un tributo que la propia empresa declaró pero no pagó, "
            "o pagó parcialmente. SUNAT no está sancionando: está cobrando una deuda "
            "que ya fue autodeterminada."
        ),
        "urgencia": "alta",
        "notaplazo": "El documento indica el plazo para pagar o reclamar. Si vence sin acción puede iniciarse cobranza coactiva.",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT nos notificó una Orden de Pago por el tributo/período indicado en el documento, por un monto que ya se había declarado pero no se pagó (o se pagó parcialmente). Te recomendamos coordinar el pago o evaluar un fraccionamiento antes de la fecha límite para evitar que pase a cobranza coactiva. Quedamos atentos a tu respuesta."},
        "crear_tarea": {"aplica": "si", "texto": "Revisar Orden de Pago de [Cliente]: confirmar si la deuda es correcta contra los registros contables. Coordinar pago o fraccionamiento antes del vencimiento indicado en el documento."},
        "escalar_jefe": {"aplica": "depende", "motivo": "Escala si el monto es alto, si el cliente no responde, o si hay duda sobre si la deuda es correcta."},
    },
    {
        "id": "multa",
        "categoria": "Resolución de Multa",
        "keywords": [
            "resolucion de multa", "sancion", "infraccion tributaria", "multa por",
        ],
        "significado": (
            "SUNAT está sancionando una infracción detectada, por ejemplo declarar "
            "fuera de plazo o llevar libros de forma incorrecta."
        ),
        "urgencia": "alta",
        "notaplazo": "Los descuentos por gradualidad suelen reducirse con el tiempo: cuanto antes se revise, mejor.",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT notificó una Resolución de Multa por una infracción tributaria. Vamos a revisar si aplica algún descuento por gradualidad o pago voluntario, y te contamos los pasos a seguir antes del plazo indicado en el documento."},
        "crear_tarea": {"aplica": "si", "texto": "Identificar el código de infracción de la multa de [Cliente]. Evaluar gradualidad/descuento. Preparar reclamo si corresponde, antes del plazo del documento."},
        "escalar_jefe": {"aplica": "depende", "motivo": "Escala siempre que se vaya a presentar un reclamo formal o el monto sea significativo."},
    },
    {
        "id": "devolucion",
        "categoria": "Resolución de Devolución",
        "keywords": [
            "resolucion de devolucion", "notificacion resolucion de devolucion",
            "devolucion de impuestos", "saldo a favor aprobado",
            "devolucion pei", "resolucion de devolucion pei",
        ],
        "significado": "Notificación favorable: SUNAT aprueba la devolución de un monto a favor de la empresa (puede ser vía abono en cuenta PEI u otro medio).",
        "urgencia": "ninguna",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], buena noticia: SUNAT aprobó la devolución a tu favor. Te avisamos en cuanto se refleje el depósito en tu cuenta."},
        "crear_tarea": {"aplica": "si", "texto": "Confirmar que el depósito de la devolución de [Cliente] se refleje en su cuenta y registrarlo contablemente."},
        "escalar_jefe": {"aplica": "no", "motivo": "No requiere escalar: es una resolución favorable."},
    },
    {
        "id": "compensacion",
        "categoria": "Resolución de Compensación",
        "keywords": [
            "resolucion de intendencia de compensacion",
            "compensacion de deuda", "compensacion tributaria",
            "notificacion de resolucion de intendencia de compensacion",
        ],
        "significado": (
            "SUNAT aplica una compensación: usa un crédito a favor de la empresa "
            "(por ejemplo un saldo a favor o devolución aprobada) para extinguir una "
            "deuda tributaria pendiente. Puede ser total o parcial."
        ),
        "urgencia": "media",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT notificó una Resolución de Compensación: se aplicó un crédito a tu favor para extinguir (total o parcialmente) una deuda tributaria. Verificamos los montos y te confirmamos si queda algún saldo pendiente."},
        "crear_tarea": {"aplica": "si", "texto": "Revisar la Resolución de Compensación de [Cliente]: verificar qué deuda se extinguió y si queda algún saldo por pagar o crédito remanente. Registrar contablemente."},
        "escalar_jefe": {"aplica": "depende", "motivo": "Escala si el monto es relevante o si la compensación fue parcial y queda una deuda pendiente."},
    },
    {
        "id": "fraccionamiento",
        "categoria": "Resolución de Fraccionamiento",
        "keywords": [
            "fraccionamiento", "notificacion de resolucion de fraccionamiento",
            "resolucion de fraccionamiento aprobatoria",
            "convenio de fraccionamiento", "aplazamiento", "art. 36",
        ],
        "significado": (
            "Responde a una solicitud de fraccionamiento de deuda: puede aprobarla "
            "con un cronograma de cuotas (incluye las aprobatorias del Art. 36), "
            "o desestimarla."
        ),
        "urgencia": "media",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT respondió tu solicitud de fraccionamiento. Te compartimos el resultado y, si fue aprobado, el cronograma de cuotas a cumplir; si fue desestimado, evaluamos juntos los siguientes pasos."},
        "crear_tarea": {"aplica": "si", "texto": "Si fue aprobado: registrar el cronograma de cuotas de [Cliente] y programar recordatorios de pago. Si fue desestimado: evaluar una nueva solicitud o el pago directo."},
        "escalar_jefe": {"aplica": "depende", "motivo": "Escala si la solicitud fue desestimada y hay que decidir la alternativa."},
    },
    {
        "id": "coactiva",
        "categoria": "Ejecución / Cobranza Coactiva",
        "keywords": [
            "ejecucion coactiva", "cobranza coactiva",
            "ejecutor coactivo", "resolucion coactiva",
            "notificacion de resolucion de ejecucion coactiva",
        ],
        "significado": (
            "SUNAT está iniciando o avanzando un procedimiento de cobro forzoso "
            "de una deuda no pagada. Es uno de los actos más serios del buzón."
        ),
        "urgencia": "alta",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], es importante que sepas que SUNAT inició un procedimiento de cobranza coactiva por una deuda pendiente. Necesitamos coordinar contigo de inmediato para evaluar el pago o las alternativas, antes de que se tomen medidas adicionales."},
        "crear_tarea": {"aplica": "si", "texto": "URGENTE — cobranza coactiva de [Cliente]: revisar la deuda, contactar al cliente hoy mismo, coordinar con el área legal/tributaria antes de responder al ejecutor coactivo."},
        "escalar_jefe": {"aplica": "si", "motivo": "Escala siempre y de inmediato: este tipo de caso requiere decisión y posible respaldo legal."},
    },
    {
        "id": "coactiva-conclusion",
        "categoria": "Resolución Coactiva de Conclusión",
        "keywords": [
            "resolucion coactiva de conclusion",
            "conclusion con numeral de sustento",
            "coactiva conclusion", "coactiva de conclusion",
        ],
        "significado": (
            "Notificación favorable: SUNAT concluyó formalmente el procedimiento "
            "de cobranza coactiva. Puede ser porque se pagó la deuda, se obtuvo "
            "una medida cautelar o se acreditó que no existía la deuda."
        ),
        "urgencia": "ninguna",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], buena noticia: SUNAT emitió la Resolución de Conclusión del procedimiento de cobranza coactiva. El proceso coactivo quedó cerrado formalmente."},
        "crear_tarea": {"aplica": "si", "texto": "Verificar y registrar que el procedimiento coactivo de [Cliente] ha concluido formalmente. Guardar la resolución en el expediente del cliente."},
        "escalar_jefe": {"aplica": "no", "motivo": "No requiere escalar: es una resolución favorable que cierra el procedimiento."},
    },
    {
        "id": "retencion-terceros",
        "categoria": "Resolución Coactiva Retención a Terceros",
        "keywords": [
            "retencion a terceros", "resolucion coactiva retencion",
            "medida de retencion a terceros",
        ],
        "significado": (
            "SUNAT ordenó retener fondos que un tercero (cliente, entidad financiera, "
            "deudor del contribuyente) le debe a la empresa, para aplicarlos al pago "
            "de una deuda coactiva. Es una medida grave."
        ),
        "urgencia": "alta",
        "notaplazo": "Surte efecto desde la notificación al tercero. Actuar de inmediato.",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT ordenó una medida de retención a terceros vinculada a una deuda en cobranza coactiva. Necesitamos coordinar contigo de inmediato para evaluar la situación y los pasos a seguir."},
        "crear_tarea": {"aplica": "si", "texto": "URGENTE — retención a terceros de [Cliente]: identificar al tercero retenido y el monto. Coordinar con el área legal y financiera hoy mismo."},
        "escalar_jefe": {"aplica": "si", "motivo": "Escala siempre y de inmediato, sin excepción."},
    },
    {
        "id": "embargo",
        "categoria": "Medida de Embargo",
        "keywords": [
            "embargo", "trabar embargo", "medida de embargo", "retencion bancaria",
        ],
        "significado": (
            "SUNAT ordenó trabar una medida de embargo, por ejemplo retención de "
            "cuentas bancarias, para cobrar una deuda."
        ),
        "urgencia": "alta",
        "notaplazo": "Esta notificación surte efecto desde su recepción, no al día hábil siguiente.",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], te contactamos con urgencia: SUNAT trabó una medida de embargo. Necesitamos coordinar de inmediato para evaluar la situación y los siguientes pasos."},
        "crear_tarea": {"aplica": "si", "texto": "URGENTE — embargo de [Cliente]: verificar qué cuenta o bien está afectado y el monto. Coordinar con el área financiera y un asesor legal hoy mismo."},
        "escalar_jefe": {"aplica": "si", "motivo": "Escala siempre y de inmediato, sin excepción."},
    },
    {
        "id": "levanta-embargo",
        "categoria": "Levantamiento de Embargo",
        "keywords": [
            "levantamiento de embargo", "levanta la medida de embargo",
            "deja sin efecto el embargo", "coactiva levantamiento de embargo",
            "resolucion coactiva levantamiento de embargo",
        ],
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
        "keywords": [
            "liberacion de fondos", "detracciones", "spot", "fondos de detraccion",
        ],
        "significado": "SUNAT autoriza liberar fondos que estaban inmovilizados en la cuenta de detracciones de la empresa.",
        "urgencia": "ninguna",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT liberó los fondos de tu cuenta de detracciones. Puedes solicitar su disposición cuando gustes."},
        "crear_tarea": {"aplica": "si", "texto": "Verificar que el monto liberado de detracciones de [Cliente] se refleje en su cuenta."},
        "escalar_jefe": {"aplica": "no", "motivo": "No requiere escalar."},
    },

    # ─── FISCALIZACIÓN ────────────────────────────────────────────────────────

    {
        "id": "carta-presentacion",
        "categoria": "Carta de Presentación (Inicio de Fiscalización)",
        "keywords": [
            "carta de presentacion", "notificacion de carta de presentacion",
        ],
        "significado": (
            "Es la primera notificación formal de un proceso de fiscalización: "
            "SUNAT se presenta y anuncia que va a auditar a la empresa por los "
            "períodos y tributos indicados. Marca el inicio oficial del proceso."
        ),
        "urgencia": "media",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT nos notificó una Carta de Presentación que da inicio formal a un proceso de fiscalización. Vamos a coordinamos contigo para revisar los períodos y tributos involucrados y preparar la documentación necesaria."},
        "crear_tarea": {"aplica": "si", "texto": "Carta de Presentación de [Cliente]: revisar períodos y tributos involucrados. Preparar documentación de respaldo. Coordinar con el cliente para el proceso de fiscalización."},
        "escalar_jefe": {"aplica": "si", "motivo": "Escala siempre: la carta de presentación es el inicio formal de una fiscalización y requiere supervisión desde el primer momento."},
    },
    {
        "id": "req-fiscalizacion",
        "categoria": "Requerimiento de Fiscalización (en curso)",
        "keywords": [
            "requerimiento de procedimiento de fiscalizacion",
            "requerimiento de fiscalizacion",
            "notificacion de requerimiento de procedimiento de fiscalizacion",
        ],
        "significado": (
            "Durante una fiscalización en curso, SUNAT emite requerimientos "
            "solicitando documentación, información o sustentación específica. "
            "Cada requerimiento tiene un plazo de respuesta."
        ),
        "urgencia": "alta",
        "notaplazo": "El requerimiento indica la fecha límite de respuesta. Incumplirla puede considerarse una infracción adicional.",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT emitió un nuevo requerimiento dentro del proceso de fiscalización solicitando documentación o información. Necesitamos coordinar contigo para preparar la respuesta antes del plazo indicado."},
        "crear_tarea": {"aplica": "si", "texto": "Requerimiento de fiscalización de [Cliente]: revisar qué documentos o información solicita SUNAT. Preparar la respuesta antes del plazo indicado en el requerimiento."},
        "escalar_jefe": {"aplica": "si", "motivo": "Escala siempre: cada requerimiento de fiscalización requiere supervisión y coordinación con el cliente."},
    },
    {
        "id": "resultado-requerimiento",
        "categoria": "Resultado de Requerimiento (Fiscalización)",
        "keywords": [
            "resultado requerimiento", "notificacion de resultado requerimiento",
            "resultado del requerimiento",
        ],
        "significado": (
            "SUNAT notifica el resultado de un requerimiento de fiscalización: "
            "indica qué observaciones o reparos encontró tras revisar la "
            "documentación presentada por la empresa."
        ),
        "urgencia": "alta",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT notificó el resultado de un requerimiento de fiscalización. Vamos a revisarlo contigo para ver qué observaciones o reparos encontraron y coordinar los siguientes pasos."},
        "crear_tarea": {"aplica": "si", "texto": "Revisar el resultado del requerimiento de fiscalización de [Cliente]: identificar observaciones o reparos. Evaluar si se necesita presentar documentación adicional o preparar descargos."},
        "escalar_jefe": {"aplica": "si", "motivo": "Escala siempre: el resultado del requerimiento puede derivar en reparos y deuda determinada."},
    },
    {
        "id": "fiscalizacion",
        "categoria": "Resultado de Fiscalización / Resolución de Determinación",
        "keywords": [
            "resolucion de determinacion", "resultado de fiscalizacion",
            "reparos tributarios", "notificacion de resolucion de determinacion",
        ],
        "significado": (
            "Resultado final de un proceso de fiscalización: SUNAT detalla los "
            "reparos u observaciones encontrados y, si corresponde, la deuda "
            "determinada."
        ),
        "urgencia": "alta",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT notificó el resultado final de la fiscalización con observaciones (reparos). Vamos a revisarlos contigo y evaluar si corresponde presentar descargos o un reclamo, antes del plazo indicado."},
        "crear_tarea": {"aplica": "si", "texto": "Revisar los reparos de la fiscalización de [Cliente] con el área tributaria. Evaluar descargos o reclamo antes del plazo del documento."},
        "escalar_jefe": {"aplica": "si", "motivo": "Escala siempre: requiere decidir la estrategia de defensa con el cliente."},
    },
    {
        "id": "esquela",
        "categoria": "Esquela / Carta Inductiva",
        "keywords": [
            "esquela", "carta inductiva",
            "inconsistencia detectada", "se le invita a regularizar",
        ],
        "significado": (
            "SUNAT detectó una inconsistencia, por ejemplo entre lo declarado y lo "
            "informado por terceros, e invita a corregirla voluntariamente antes de "
            "iniciar una fiscalización formal."
        ),
        "urgencia": "media",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT nos envió una esquela/carta inductiva señalando una inconsistencia en tu información tributaria. Vamos a revisarla contigo para corregirla voluntariamente antes del plazo indicado y evitar que escale a una fiscalización."},
        "crear_tarea": {"aplica": "si", "texto": "Revisar la inconsistencia señalada en la esquela de [Cliente] contra los registros contables. Preparar rectificatoria o sustento si corresponde."},
        "escalar_jefe": {"aplica": "depende", "motivo": "Escala si no se logra resolver con claridad o si la inconsistencia es relevante."},
    },
    {
        "id": "omision",
        "categoria": "Notificación por Omisión de Declaración",
        "keywords": [
            "omision de declaracion", "no ha presentado su declaracion",
            "declaracion jurada omitida",
        ],
        "significado": "SUNAT advierte que no se ha presentado una declaración jurada esperada para un período determinado.",
        "urgencia": "alta",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "si", "texto": "Hola [Cliente], SUNAT advierte que no se ha presentado una declaración del período indicado. La vamos a presentar a la brevedad para evitar multas mayores."},
        "crear_tarea": {"aplica": "si", "texto": "Presentar la declaración omitida de [Cliente] (antes verificar si realmente falta o es un desfase del sistema)."},
        "escalar_jefe": {"aplica": "depende", "motivo": "Escala solo si no se puede resolver rápido o hay dudas."},
    },

    # ─── ADUANAS / COMERCIO EXTERIOR ─────────────────────────────────────────

    {
        "id": "aduanas-informativo",
        "categoria": "Notificación Aduanera / Comercio Exterior",
        "keywords": [
            "operaciones de comercio exterior",
            "portal del operador de comercio exterior",
            "documentos aduaneros", "atencion y consulta de requerimientos",
            "declaracion aduanera", "dua", "dam",
            "manifiesto de carga", "despacho aduanero", "despacho de mercancias",
            "aviso para el tramite de despacho",
            "canal verde", "canal rojo", "asignacion de canal",
            "resolucion de division", "intendencia de aduana",
            "vencimiento de la regularizacion", "despacho anticipado",
            "numeracion dua", "numeracion dam", "aduana maritima", "aduana aerea",
            "agente de aduana", "mandato electronico",
            "fecha de vencimiento de la regularizacion",
        ],
        "significado": (
            "Aviso relacionado con operaciones de importación/exportación o "
            "comercio exterior (DUA, DAM, manifiesto de carga, asignación de canal, "
            "resolución de división, etc.). Este tipo de notificación corresponde "
            "al área de importación o al agente de aduanas, no al área contable."
        ),
        "urgencia": "ninguna",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "no", "texto": ""},
        "crear_tarea": {"aplica": "no", "texto": ""},
        "escalar_jefe": {"aplica": "no", "motivo": "No requiere acción del área contable. Es un aviso aduanero que gestiona el área de importación o el agente de aduanas directamente."},
    },

    # ─── COMPROBANTES ELECTRÓNICOS ────────────────────────────────────────────

    {
        "id": "comprobantes-disposicion",
        "categoria": "Puesta a Disposición de Comprobantes (RHE / FE)",
        "keywords": [
            "puesta a disposicion de comprobantes",
            "plataforma de confirmacion del rhe",
            "rhe y de la fe", "comprobantes de pago puestos a disposicion",
            "plataforma de confirmacion", "recibo por honorarios electronico",
        ],
        "significado": (
            "SUNAT informa que hay comprobantes de pago electrónicos (facturas "
            "electrónicas o recibos por honorarios) puestos a disposición en la "
            "plataforma de confirmación. Es una notificación de rutina."
        ),
        "urgencia": "ninguna",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "no", "texto": ""},
        "crear_tarea": {"aplica": "no", "texto": ""},
        "escalar_jefe": {"aplica": "no", "motivo": "No requiere acción: es un aviso automático de rutina sobre comprobantes electrónicos disponibles."},
    },
    {
        "id": "factura-electronica-recibida",
        "categoria": "Emisión de Factura Electrónica de Proveedor",
        "keywords": [
            "emision factura electronica", "se le ha emitido la siguiente factura electronica",
            "se le ha emitido", "ruc del emisor",
        ],
        "significado": (
            "SUNAT informa que un proveedor emitió una factura electrónica a nombre "
            "de la empresa. Es un aviso informativo automático."
        ),
        "urgencia": "ninguna",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "no", "texto": ""},
        "crear_tarea": {"aplica": "no", "texto": ""},
        "escalar_jefe": {"aplica": "no", "motivo": "No requiere acción: es un aviso automático de que un proveedor emitió una factura electrónica."},
    },
    {
        "id": "gre",
        "categoria": "Guía de Remisión Electrónica (GRE)",
        "keywords": [
            "comunicacion de gre", "guia de remision electronica",
            "gre - remitente", "no conformidad gre",
            "guia de remision electronica remitente",
        ],
        "significado": (
            "SUNAT informa que la empresa ha sido incluida como destinataria en "
            "una Guía de Remisión Electrónica. Si hay algo incorrecto, puede "
            "registrar su no conformidad en la plataforma SOL."
        ),
        "urgencia": "ninguna",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "no", "texto": ""},
        "crear_tarea": {"aplica": "no", "texto": ""},
        "escalar_jefe": {"aplica": "no", "motivo": "No requiere acción del área contable salvo que el cliente quiera registrar una no conformidad (lo gestiona el área de operaciones/logística)."},
    },

    # ─── INFORMATIVOS GENERALES ───────────────────────────────────────────────

    {
        "id": "informativo",
        "categoria": "Comunicación Informativa / Recordatorio",
        "keywords": [
            "comunicacion informativa", "recordatorio de obligaciones",
            "le recordamos", "campana", "capacitacion preventiva",
            "curso de capacitacion",
        ],
        "significado": (
            "Mensaje informativo o recordatorio general: fechas de vencimiento, "
            "campañas, invitaciones a capacitaciones. No es un acto administrativo "
            "que exija respuesta."
        ),
        "urgencia": "ninguna",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "depende", "texto": "Solo si el mensaje trae una fecha de vencimiento u obligación relevante para [Cliente]. Si es así: Hola [Cliente], te compartimos este recordatorio de SUNAT por si te es útil."},
        "crear_tarea": {"aplica": "no", "texto": ""},
        "escalar_jefe": {"aplica": "no", "motivo": "No requiere escalar."},
    },
    {
        "id": "ose",
        "categoria": "Registro de Operadores / Proveedores de Servicios Electrónicos",
        "keywords": [
            "registro de operadores", "proveedores de servicios electronicos",
            "ose", "ple",
        ],
        "significado": (
            "Notificación administrativa relacionada con el registro de la empresa "
            "como operador o proveedor de servicios electrónicos, vinculado a "
            "comprobantes electrónicos."
        ),
        "urgencia": "ninguna",
        "notaplazo": "",
        "avisar_cliente": {"aplica": "no", "texto": ""},
        "crear_tarea": {"aplica": "no", "texto": ""},
        "escalar_jefe": {"aplica": "no", "motivo": "No requiere escalar."},
    },
]


def normalize(texto):
    """Minúsculas y sin tildes, para comparar de forma robusta."""
    texto = (texto or "").lower()
    texto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def match_categoria(texto, catalogo=None):
    """Devuelve lista de (entry, score) ordenada de mayor a menor coincidencia."""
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
    """Sustituye [Cliente] por el nombre real si se proporcionó."""
    if not texto:
        return texto
    return texto.replace("[Cliente]", empresa) if empresa else texto


_COLOR_POR_URGENCIA = {
    "alta": "#A8392E", "media": "#9C6F1E",
    "ninguna": "#3F6B52", "desconocido": "#52624D",
}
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
    mapa = {
        "si": ("SÍ", "#3F6B52", "rgba(63,107,82,0.14)"),
        "no": ("NO", "#52624D", "rgba(82,98,77,0.10)"),
        "depende": ("DEPENDE", "#9C6F1E", "rgba(156,111,30,0.14)"),
    }
    texto, color, fondo = mapa.get(aplica, mapa["depende"])
    return (
        f'<span style="display:inline-block;padding:2px 10px;border-radius:10px;'
        f'font-size:0.72rem;font-weight:700;letter-spacing:0.02em;color:{color};'
        f'background:{fondo};">{texto}</span>'
    )
