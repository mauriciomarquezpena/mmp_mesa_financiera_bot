"""Genera el reporte PDF con paleta de colores fríos (azules, turquesas e índigo)."""
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Circle, Drawing, Line, PolyLine, Rect, String
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .agentes import DESCARGO, a_numero

MARINO, AZUL, TURQUESA = HexColor("#0B2545"), HexColor("#1F6FB2"), HexColor("#1B9AAA")
INDIGO, HIELO, BRUMA = HexColor("#4B4E9E"), HexColor("#EAF4FA"), HexColor("#BBD5E6")
PIZARRA = HexColor("#48627A")

MARGEN = 1.8 * cm
ANCHO = letter[0] - 2 * MARGEN
ALTO_CABECERA = 2.9 * cm

TEXTO = ParagraphStyle("texto", fontName="Helvetica", fontSize=10, leading=14.5, textColor=MARINO)
SECCION = ParagraphStyle("seccion", parent=TEXTO, fontName="Helvetica-Bold", fontSize=12.5, leading=16,
                         textColor=AZUL, spaceBefore=13, spaceAfter=5)
AVISO = ParagraphStyle("aviso", parent=TEXTO, fontName="Helvetica-Bold", textColor=white, backColor=INDIGO,
                       borderPadding=7, spaceBefore=7, spaceAfter=14)
ETIQUETA = ParagraphStyle("etiqueta", parent=TEXTO, fontSize=8, leading=11, textColor=PIZARRA)
CIFRA = ParagraphStyle("cifra", parent=TEXTO, fontName="Helvetica-Bold", fontSize=12, leading=16)


def limpiar(texto):
    """Las fuentes estándar del PDF no incluyen emojis: los quita y conserva acentos y signos."""
    texto = str(texto).replace("→", "a").replace("−", "-").replace("\u202f", " ")
    return texto.encode("cp1252", "ignore").decode("cp1252").strip()


def _p(texto, estilo=TEXTO):
    return Paragraph(escape(limpiar(texto)).replace("\n", "<br/>"), estilo)


def formato(valor, sufijo="", signo=False):
    numero = a_numero(valor)
    if numero is None:
        return "Sin dato"
    return f"{numero:{'+' if signo else ''},.2f}{sufijo}"


def formato_grande(valor):
    numero = a_numero(valor)
    if numero is None:
        return "Sin dato"
    return f"{numero / 1e6:,.0f} millones" if abs(numero) >= 1e6 else f"{numero:,.0f}"


def _tarjetas(ficha, ind):
    moneda = f" {ficha['moneda']}" if ficha.get("moneda") else ""
    datos = [
        ("Precio", formato(ficha.get("precio"), moneda)),
        ("Cambio del día", formato(ind["cambio_pct"], " %", signo=True)),
        ("Valor de mercado" + (f" ({ficha['moneda']})" if moneda else ""), formato_grande(ficha.get("cap_mercado"))),
        ("P/E (precio / utilidad)", formato(ind["pe_ratio"])),
        ("Beta", formato(ind["beta"])),
        ("Riesgo según beta", limpiar(ind["semaforo_beta"]).capitalize()),
    ]
    celdas = [[_p(nombre, ETIQUETA), _p(valor, CIFRA)] for nombre, valor in datos]
    tabla = Table([celdas[:3], celdas[3:]], colWidths=[ANCHO / 3] * 3)
    tabla.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), HIELO), ("INNERGRID", (0, 0), (-1, -1), 5, white),
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 11),
        ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))
    return tabla


def _rango(ficha, posicion):
    """Barra de mínimo a máximo de 52 semanas, con un punto donde está el precio."""
    dibujo = Drawing(ANCHO, 46)
    x = min(max(posicion, 0), 100) / 100 * (ANCHO - 12) + 6
    dibujo.add(Rect(0, 20, ANCHO, 8, rx=4, ry=4, fillColor=BRUMA, strokeColor=None))
    dibujo.add(Rect(0, 20, x, 8, rx=4, ry=4, fillColor=TURQUESA, strokeColor=None))
    dibujo.add(Circle(x, 24, 6, fillColor=MARINO, strokeColor=white, strokeWidth=1.5))
    ancla = "start" if posicion < 15 else "end" if posicion > 85 else "middle"
    for px, py, texto, lado in ((0, 5, f"Mínimo {formato(ficha['min_52s'])}", "start"),
                                (ANCHO, 5, f"Máximo {formato(ficha['max_52s'])}", "end"),
                                (x, 35, f"{posicion} % del rango", ancla)):
        dibujo.add(String(px, py, texto, fontName="Helvetica", fontSize=8.5, fillColor=PIZARRA, textAnchor=lado))
    return dibujo


def _grafica(historial):
    alto, izquierda, base = 135, 52, 18
    cierres = [cierre for _, cierre in historial]
    minimo, maximo = min(cierres), max(cierres)
    amplitud = (maximo - minimo) or 1
    dibujo = Drawing(ANCHO, alto)

    def y_de(valor):
        return base + (valor - minimo) / amplitud * (alto - base - 10)

    for valor in (minimo, (minimo + maximo) / 2, maximo):
        dibujo.add(Line(izquierda, y_de(valor), ANCHO, y_de(valor), strokeColor=BRUMA, strokeWidth=0.5))
        dibujo.add(String(izquierda - 6, y_de(valor) - 3, f"{valor:,.2f}", fontName="Helvetica", fontSize=8,
                          fillColor=PIZARRA, textAnchor="end"))
    paso = (ANCHO - izquierda) / (len(cierres) - 1)
    puntos = [c for i, valor in enumerate(cierres) for c in (izquierda + i * paso, y_de(valor))]
    dibujo.add(PolyLine(puntos, strokeColor=AZUL, strokeWidth=1.7, strokeLineJoin=1))
    for px, fecha, lado in ((izquierda, historial[0][0], "start"), (ANCHO, historial[-1][0], "end")):
        dibujo.add(String(px, 3, fecha, fontName="Helvetica", fontSize=8, fillColor=PIZARRA, textAnchor=lado))
    return dibujo


def generar_pdf(resultado, ruta, historial=()):
    """Crea el PDF con la ficha de Iris y el análisis de Euler, y devuelve su ruta."""
    analisis = resultado["entrega_2_analisis"]
    ficha, ind, lectura = analisis["ficha"], analisis["indicadores"], analisis["lectura"]
    nombre = limpiar(ficha.get("nombre") or "")
    fecha = resultado["fecha_utc"][:16].replace("T", " ") + " UTC"

    def pie(lienzo, documento):
        lienzo.setFillColor(PIZARRA)
        lienzo.setFont("Helvetica", 8)
        lienzo.drawString(MARGEN, 1 * cm, DESCARGO)
        lienzo.drawRightString(letter[0] - MARGEN, 1 * cm, f"Página {documento.page}")

    def portada(lienzo, documento):
        abajo = letter[1] - ALTO_CABECERA
        lienzo.setFillColor(MARINO)
        lienzo.rect(0, abajo, letter[0], ALTO_CABECERA, stroke=0, fill=1)
        lienzo.setFillColor(TURQUESA)
        lienzo.rect(0, abajo - 4, letter[0], 4, stroke=0, fill=1)
        lienzo.setFillColor(white)
        lienzo.setFont("Helvetica-Bold", 23)
        lienzo.drawString(MARGEN, abajo + 1.45 * cm, resultado["ticker"])
        lienzo.setFont("Helvetica", 11)
        lienzo.drawString(MARGEN, abajo + 0.75 * cm, nombre[:60])
        lienzo.setFillColor(BRUMA)
        lienzo.drawRightString(letter[0] - MARGEN, abajo + 1.45 * cm, "Mesa Financiera")
        lienzo.setFont("Helvetica", 9)
        lienzo.drawRightString(letter[0] - MARGEN, abajo + 0.75 * cm, fecha)
        pie(lienzo, documento)

    partes = [Spacer(1, ALTO_CABECERA - MARGEN + 0.6 * cm)]
    if "DEMO" in ficha["fuente"]:
        partes.append(_p(ficha["fuente"], AVISO))
    partes.append(_tarjetas(ficha, ind))
    if ind["posicion_rango_52s_pct"] is not None:
        partes.append(KeepTogether([_p("Rango de 52 semanas", SECCION), _rango(ficha, ind["posicion_rango_52s_pct"])]))
    if len(historial) > 1:
        partes.append(KeepTogether([_p("Precio de cierre, último año", SECCION), _grafica(historial)]))

    partes.append(_p("Análisis de Euler", SECCION))
    for clave, titulo in (("lectura_precio", "Precio"), ("lectura_riesgo", "Riesgo"),
                          ("lectura_valuacion", "Valuación"), ("pregunta_para_investigar", "Para investigar")):
        if lectura.get(clave):
            partes.append(Paragraph(f"<b>{titulo}:</b> {escape(limpiar(lectura[clave]))}", TEXTO))
            partes.append(Spacer(1, 3))

    datos = f"Fuente: {ficha['fuente']}. Sector: {ficha.get('sector') or 'sin dato'}. " \
            f"Fecha del dato: {ficha.get('fecha_dato') or 'sin dato'}."
    partes += [Spacer(1, 8), _p(datos, ETIQUETA)]

    # reportlab agrega 6 puntos de relleno a cada lado; se descuentan para alinear todo con la cabecera
    SimpleDocTemplate(ruta, pagesize=letter, leftMargin=MARGEN - 6, rightMargin=MARGEN - 6, topMargin=MARGEN,
                      bottomMargin=MARGEN, title=f"Mesa Financiera: {resultado['ticker']}",
                      author="Mesa Financiera").build(partes, onFirstPage=portada, onLaterPages=pie)
    return ruta
