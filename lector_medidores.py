#!/usr/bin/env python3
"""
Lectura automática de medidores eléctricos a partir de fotografías
con un OCR preentrenado (EasyOCR) y preprocesamiento con OpenCV.

Etapas (sección 2.1 del informe):
    1. Captura          -> la fotografía de entrada
    2. Preprocesamiento -> gris, CLAHE, (opcional) Otsu y corrección de perspectiva
    3. Localización     -> detección de texto de EasyOCR (CRAFT)
    4. Reconocimiento   -> EasyOCR (CRNN + CTC) restringido a dígitos
    5. Validación       -> reglas de longitud y confianza

Uso:
    # Leer una sola foto
    python lector_medidores.py leer fotos/medidor1.jpg --digitos 5 --guardar-debug

    # Evaluar todo el conjunto (necesita etiquetas.csv)
    python lector_medidores.py evaluar --carpeta fotos --etiquetas etiquetas.csv --digitos 5

Declaración de uso de IA: este código fue generado con asistencia de IA
(Claude, Anthropic) y debe declararse en el informe según APA 7 / IEEE.
"""

import argparse
import csv
import os
import re
import sys
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import cv2
import numpy as np

# ---------------------------------------------------------------------------
# Configuración
# ---------------------------------------------------------------------------

EXTENSIONES = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
ALTURA_MIN = 400        # si la imagen es más baja, se amplía (el OCR lo agradece)
CONF_MIN = 0.40         # confianza media mínima para marcar la lectura como OK

# Variantes de preprocesamiento que se prueban; se elige la mejor por confianza.
# "crudo" sirve además como línea base para comparar en el informe (ablación).
VARIANTES = ["crudo", "gris", "clahe", "clahe_otsu"]


# ---------------------------------------------------------------------------
# Resultado de una lectura
# ---------------------------------------------------------------------------

@dataclass
class Lectura:
    texto: str = ""                 # cadena de dígitos final
    confianza: float = 0.0          # confianza media de los dígitos leídos
    estado: str = "REVISAR"         # "OK" o "REVISAR"
    motivo: str = ""                # por qué quedó en REVISAR
    variante: str = ""              # variante de preprocesamiento ganadora
    acuerdo: int = 0                # cuántas variantes dieron exactamente esta lectura
    candidatos: List[Tuple[str, str, float]] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Etapa 2: preprocesamiento
# ---------------------------------------------------------------------------

def a_gris(img: np.ndarray) -> np.ndarray:
    """Y = 0.299 R + 0.587 G + 0.114 B (ec. del informe). OpenCV ya la usa."""
    if img.ndim == 2:
        return img
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def ampliar(img: np.ndarray, altura_min: int = ALTURA_MIN) -> np.ndarray:
    h = img.shape[0]
    if h >= altura_min:
        return img
    f = altura_min / h
    return cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)


def aplicar_clahe(gris: np.ndarray, clip: float = 2.0, bloque: int = 8) -> np.ndarray:
    """Ecualización adaptativa con límite de contraste (Zuiderveld, 1994)."""
    clahe = cv2.createCLAHE(clipLimit=clip, tileGridSize=(bloque, bloque))
    return clahe.apply(gris)


def binarizar_otsu(gris: np.ndarray) -> np.ndarray:
    """Binarización de Otsu (1979), con un leve desenfoque previo contra el ruido."""
    suave = cv2.GaussianBlur(gris, (3, 3), 0)
    _, bw = cv2.threshold(suave, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return bw


def _ordenar_esquinas(pts: np.ndarray) -> np.ndarray:
    """Ordena 4 puntos como: sup-izq, sup-der, inf-der, inf-izq."""
    pts = pts.reshape(4, 2).astype("float32")
    s = pts.sum(axis=1)
    d = np.diff(pts, axis=1).ravel()
    return np.array([pts[np.argmin(s)], pts[np.argmin(d)],
                     pts[np.argmax(s)], pts[np.argmax(d)]], dtype="float32")


def corregir_perspectiva(img: np.ndarray, area_min_frac: float = 0.15) -> Tuple[np.ndarray, bool]:
    """
    Busca el cuadrilátero más grande (la pantalla o el cuerpo del medidor) y le
    aplica una homografía para obtener una vista frontal (Hartley & Zisserman, 2004).
    Si no encuentra un cuadrilátero convincente devuelve la imagen original.
    """
    gris = a_gris(img)
    suave = cv2.GaussianBlur(gris, (5, 5), 0)
    bordes = cv2.Canny(suave, 50, 150)
    bordes = cv2.dilate(bordes, np.ones((3, 3), np.uint8), iterations=1)

    contornos, _ = cv2.findContours(bordes, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    area_img = img.shape[0] * img.shape[1]
    mejor = None
    for c in sorted(contornos, key=cv2.contourArea, reverse=True)[:10]:
        if cv2.contourArea(c) < area_min_frac * area_img:
            break
        peri = cv2.arcLength(c, True)
        aprox = cv2.approxPolyDP(c, 0.02 * peri, True)
        if len(aprox) == 4 and cv2.isContourConvex(aprox):
            mejor = aprox
            break
    if mejor is None:
        return img, False

    src = _ordenar_esquinas(mejor)
    ancho = int(max(np.linalg.norm(src[0] - src[1]), np.linalg.norm(src[3] - src[2])))
    alto = int(max(np.linalg.norm(src[0] - src[3]), np.linalg.norm(src[1] - src[2])))
    if ancho < 50 or alto < 20:
        return img, False
    dst = np.array([[0, 0], [ancho - 1, 0], [ancho - 1, alto - 1], [0, alto - 1]], dtype="float32")
    H = cv2.getPerspectiveTransform(src, dst)
    return cv2.warpPerspective(img, H, (ancho, alto)), True


def preprocesar(img: np.ndarray, variante: str, perspectiva: bool = False) -> np.ndarray:
    """Aplica una variante de preprocesamiento. Devuelve imagen apta para EasyOCR."""
    if perspectiva:
        img, _ = corregir_perspectiva(img)
    img = ampliar(img)
    if variante == "crudo":
        return img
    gris = a_gris(img)
    if variante == "gris":
        return gris
    gris = aplicar_clahe(gris)
    if variante == "clahe":
        return gris
    if variante == "clahe_otsu":
        return binarizar_otsu(gris)
    raise ValueError(f"Variante desconocida: {variante}")


# ---------------------------------------------------------------------------
# Etapas 3 y 4: localización + reconocimiento (EasyOCR)
# ---------------------------------------------------------------------------

_READER = None


def obtener_lector(gpu: bool = False):
    """Crea el lector de EasyOCR una sola vez (la primera vez descarga los modelos)."""
    global _READER
    if _READER is None:
        try:
            import easyocr
        except ImportError:
            sys.exit("Falta EasyOCR. Instala con: pip install -r requirements.txt")
        _READER = easyocr.Reader(["en"], gpu=gpu, verbose=False)
    return _READER


def ocr_digitos(img: np.ndarray, lector=None) -> Tuple[str, float]:
    """
    Corre EasyOCR restringido a dígitos. Une los fragmentos de izquierda a derecha
    y devuelve (cadena, confianza media ponderada por cantidad de dígitos).
    """
    lector = lector or obtener_lector()
    res = lector.readtext(
        img,
        allowlist="0123456789",
        detail=1,
        paragraph=False,
        decoder="greedy",
        mag_ratio=1.0,
        text_threshold=0.5,
        low_text=0.3,
    )
    piezas = []
    for caja, texto, conf in res:
        texto = re.sub(r"\D", "", texto)
        if not texto:
            continue
        x_izq = min(p[0] for p in caja)
        piezas.append((x_izq, texto, float(conf)))
    if not piezas:
        return "", 0.0
    piezas.sort(key=lambda t: t[0])
    cadena = "".join(p[1] for p in piezas)
    total = sum(len(p[1]) for p in piezas)
    conf = sum(len(p[1]) * p[2] for p in piezas) / total
    return cadena, conf


# ---------------------------------------------------------------------------
# Etapa 5: validación
# ---------------------------------------------------------------------------

def validar(texto: str, conf: float, n_digitos: Optional[int],
            conf_min: float = CONF_MIN, acuerdo: int = 99,
            min_acuerdo: int = 1) -> Tuple[str, str]:
    """Devuelve (estado, motivo). Un error en un solo dígito invalida la lectura,
    por eso es mejor marcar 'REVISAR' que entregar un valor dudoso.

    Reglas: (1) hay dígitos, (2) longitud esperada, (3) confianza mínima y
    (4) acuerdo entre variantes: al menos `min_acuerdo` variantes de preprocesamiento
    deben haber producido exactamente la misma lectura. Con min_acuerdo=1 (por
    defecto) la regla está desactivada."""
    if not texto:
        return "REVISAR", "no se detectaron dígitos"
    if n_digitos is not None and len(texto) != n_digitos:
        return "REVISAR", f"longitud {len(texto)} (se esperaban {n_digitos})"
    if conf < conf_min:
        return "REVISAR", f"confianza baja ({conf:.2f} < {conf_min})"
    if acuerdo < min_acuerdo:
        return "REVISAR", f"las variantes discrepan ({acuerdo} de acuerdo, se piden {min_acuerdo})"
    return "OK", ""


def _puntaje(texto: str, conf: float, n_digitos: Optional[int]) -> float:
    """Para elegir entre variantes: prioriza la longitud esperada y luego la confianza."""
    bono = 1.0 if (n_digitos is not None and len(texto) == n_digitos) else 0.0
    return bono + conf if texto else -1.0


def leer_medidor(img: np.ndarray, n_digitos: Optional[int] = None,
                 variantes: Optional[List[str]] = None, perspectiva: bool = False,
                 conf_min: float = CONF_MIN, min_acuerdo: int = 1,
                 lector=None) -> Lectura:
    """Pipeline completo para una imagen ya cargada (BGR)."""
    variantes = variantes or VARIANTES
    lec = Lectura()
    mejor = (-2.0, "", 0.0, "")
    for v in variantes:
        proc = preprocesar(img, v, perspectiva=perspectiva)
        texto, conf = ocr_digitos(proc, lector)
        lec.candidatos.append((v, texto, conf))
        p = _puntaje(texto, conf, n_digitos)
        if p > mejor[0]:
            mejor = (p, texto, conf, v)
    _, lec.texto, lec.confianza, lec.variante = mejor
    lec.acuerdo = sum(1 for _, t, _ in lec.candidatos if t and t == lec.texto)
    lec.estado, lec.motivo = validar(lec.texto, lec.confianza, n_digitos, conf_min,
                                     lec.acuerdo, min_acuerdo)
    return lec


# ---------------------------------------------------------------------------
# Evaluación (usa metricas.py)
# ---------------------------------------------------------------------------

def listar_fotos(carpeta: str) -> List[str]:
    return sorted(f for f in os.listdir(carpeta) if f.lower().endswith(EXTENSIONES))


def cargar_etiquetas(ruta: str) -> dict:
    """
    CSV con columnas: archivo, lectura_real  [, condicion]
    - Detecta solo el separador (coma, punto y coma o tabulador): Excel en español
      guarda los CSV con ';'.
    - Acepta UTF-8 o la codificación de Windows (cp1252).
    - 'lectura_real' se lee como TEXTO para no perder ceros a la izquierda.
    """
    crudo = open(ruta, "rb").read()
    try:
        texto = crudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = crudo.decode("cp1252")
    lineas = texto.splitlines()
    if not lineas:
        sys.exit(f"El archivo de etiquetas está vacío: {ruta}")
    cab = lineas[0]
    sep = max([",", ";", "\t"], key=cab.count)

    lector = csv.DictReader(lineas, delimiter=sep)
    # normaliza los nombres de columna (espacios, mayúsculas, acentos de 'condición')
    campos = {c: c.strip().lower().replace("ó", "o") for c in (lector.fieldnames or [])}
    for obligatorio in ("archivo", "lectura_real"):
        if obligatorio not in campos.values():
            sys.exit(f"Falta la columna '{obligatorio}' en {ruta}. "
                     f"Columnas encontradas: {list(campos.keys())}")

    etiquetas = {}
    for fila in lector:
        f = {campos[k]: (v or "") for k, v in fila.items() if k in campos}
        nombre = f["archivo"].strip()
        if not nombre:
            continue
        etiquetas[nombre] = {
            "real": re.sub(r"\D", "", f["lectura_real"]),
            "condicion": (f.get("condicion") or "sin_dato").strip() or "sin_dato",
        }
    return etiquetas


def cmd_leer(args):
    img = cv2.imread(args.imagen)
    if img is None:
        sys.exit(f"No se pudo abrir la imagen: {args.imagen}")
    variantes = [args.variante] if args.variante else None
    lec = leer_medidor(img, args.digitos, variantes, args.perspectiva,
                       args.conf_min, args.min_acuerdo)

    print(f"Lectura   : {lec.texto or '(vacía)'}")
    print(f"Confianza : {lec.confianza:.2f}")
    print(f"Estado    : {lec.estado}" + (f"  ({lec.motivo})" if lec.motivo else ""))
    print(f"Variante  : {lec.variante}")
    print(f"Acuerdo   : {lec.acuerdo} de {len(lec.candidatos)} variantes dieron esta lectura")
    print("Candidatos:")
    for v, t, c in lec.candidatos:
        print(f"   {v:<11} -> {t or '(vacío)':<12} conf={c:.2f}")

    if args.guardar_debug:
        base = os.path.splitext(os.path.basename(args.imagen))[0]
        os.makedirs("debug", exist_ok=True)
        for v in (variantes or VARIANTES):
            cv2.imwrite(f"debug/{base}_{v}.png", preprocesar(img, v, args.perspectiva))
        print("Imágenes intermedias guardadas en ./debug")


def cmd_evaluar(args):
    from metricas import resumen, resumen_por_grupo, imprimir_resumen

    etiquetas = cargar_etiquetas(args.etiquetas)
    fotos = [f for f in listar_fotos(args.carpeta) if f in etiquetas]
    faltan = [f for f in listar_fotos(args.carpeta) if f not in etiquetas]
    if faltan:
        print(f"Aviso: {len(faltan)} foto(s) sin etiqueta se omiten: {faltan[:5]}...")
    if not fotos:
        sys.exit("No hay fotos con etiqueta para evaluar.")

    # Configuraciones a comparar:
    #  1) línea base: OCR sobre la foto cruda
    #  2) propuesta: preprocesamiento + validación (longitud y confianza)
    #  3) propuesta + acuerdo: además exige que >= 2 variantes coincidan
    configuraciones = {
        "base_sin_preproc": dict(variantes=["crudo"], perspectiva=False, min_acuerdo=1),
        "propuesta": dict(variantes=None, perspectiva=args.perspectiva, min_acuerdo=1),
        "propuesta_con_acuerdo": dict(variantes=None, perspectiva=args.perspectiva, min_acuerdo=2),
    }

    if not args.digitos:
        print("Sin --digitos: se usa la cantidad de dígitos de cada lectura real como longitud esperada.")
    os.makedirs(args.salida, exist_ok=True)
    lector = obtener_lector(gpu=args.gpu)
    tabla = []  # filas para el resumen comparativo final

    # Se corre el OCR una sola vez por foto y variante, y las tres configuraciones
    # se calculan a partir de esos mismos candidatos (más rápido y comparación justa).
    cache = {}
    for i, archivo in enumerate(fotos, 1):
        img = cv2.imread(os.path.join(args.carpeta, archivo))
        if img is None:
            print(f"   [!] no se pudo abrir {archivo}")
            continue
        cands = {}
        for v in VARIANTES:
            texto, conf = ocr_digitos(preprocesar(img, v, perspectiva=args.perspectiva), lector)
            cands[v] = (texto, conf)
        cache[archivo] = cands
        print(f"   OCR {i:>3}/{len(fotos)} {archivo}")

    for nombre, cfg in configuraciones.items():
        filas = []
        for archivo in fotos:
            if archivo not in cache:
                continue
            vs = cfg["variantes"] or VARIANTES
            real = etiquetas[archivo]["real"]
            # Sin --digitos, se asume que cada medidor tiene un número fijo de dígitos
            # conocido (el de su lectura real). Debe declararse en el informe (sec. 3.5).
            n_dig = args.digitos if args.digitos else len(real)
            lec = Lectura()
            mejor = (-2.0, "", 0.0, "")
            for v in vs:
                texto, conf = cache[archivo][v]
                lec.candidatos.append((v, texto, conf))
                p = _puntaje(texto, conf, n_dig)
                if p > mejor[0]:
                    mejor = (p, texto, conf, v)
            _, lec.texto, lec.confianza, lec.variante = mejor
            lec.acuerdo = sum(1 for _, t, _ in lec.candidatos if t and t == lec.texto)
            lec.estado, lec.motivo = validar(lec.texto, lec.confianza, n_dig,
                                             args.conf_min, lec.acuerdo, cfg["min_acuerdo"])
            filas.append({
                "archivo": archivo, "condicion": etiquetas[archivo]["condicion"],
                "real": real, "pred": lec.texto, "confianza": round(lec.confianza, 3),
                "estado": lec.estado, "motivo": lec.motivo, "variante": lec.variante,
                "acuerdo": lec.acuerdo, "acierto": int(lec.texto == real),
            })

        ruta_csv = os.path.join(args.salida, f"resultados_{nombre}.csv")
        with open(ruta_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
            w.writeheader()
            w.writerows(filas)

        reales = [r["real"] for r in filas]
        preds = [r["pred"] for r in filas]
        res = resumen(reales, preds)
        print(f"\n=== {nombre} ({len(filas)} fotos) ===")
        imprimir_resumen(res)

        grupos = [r["condicion"] for r in filas]
        if len(set(grupos)) > 1:
            print(f"--- Por condición ---")
            for g, rg in resumen_por_grupo(reales, preds, grupos).items():
                print(f"[{g}]")
                imprimir_resumen(rg, sangria="   ")

        ok = [r for r in filas if r["estado"] == "OK"]
        acierto_ok = (sum(r["acierto"] for r in ok) / len(ok)) if ok else float("nan")
        errores_aceptados = sum(1 for r in ok if not r["acierto"])
        print(f"Aceptadas (OK): {len(ok)}/{len(filas)} | acierto entre aceptadas: "
              f"{(f'{acierto_ok*100:.1f} %' if ok else '-')} | errores que pasaron como OK: {errores_aceptados}")
        print(f"Detalle: {ruta_csv}")
        tabla.append((nombre, res, len(ok), len(filas), acierto_ok, errores_aceptados))

    print("\n" + "=" * 86)
    print(f"{'Configuración':<24}{'ELC':>8}{'ED':>8}{'CER':>8}{'Aceptadas':>12}{'Acierto OK':>12}{'Err. en OK':>12}")
    for nombre, res, n_ok, n, a_ok, e_ok in tabla:
        print(f"{nombre:<24}{res['ELC']*100:>7.1f}%{res['ED']*100:>7.1f}%{res['CER']*100:>7.1f}%"
              f"{f'{n_ok}/{n}':>12}{(f'{a_ok*100:.1f}%' if n_ok else '-'):>12}{e_ok:>12}")
    print("=" * 86)
    print("Err. en OK = lecturas incorrectas que el sistema dio por buenas (lo más peligroso).")


def main():
    p = argparse.ArgumentParser(description="Lectura automática de medidores eléctricos con EasyOCR")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("leer", help="Leer una sola fotografía")
    a.add_argument("imagen")
    a.add_argument("--digitos", type=int, default=None, help="cantidad esperada de dígitos")
    a.add_argument("--variante", choices=VARIANTES, default=None,
                   help="usar una sola variante (por defecto prueba todas)")
    a.add_argument("--perspectiva", action="store_true", help="aplicar corrección de perspectiva")
    a.add_argument("--conf-min", type=float, default=CONF_MIN)
    a.add_argument("--min-acuerdo", type=int, default=1,
                   help="mínimo de variantes que deben coincidir (1 = regla desactivada)")
    a.add_argument("--guardar-debug", action="store_true", help="guarda las imágenes preprocesadas")
    a.set_defaults(func=cmd_leer)

    b = sub.add_parser("evaluar", help="Evaluar un conjunto de fotos con etiquetas")
    b.add_argument("--carpeta", required=True)
    b.add_argument("--etiquetas", required=True)
    b.add_argument("--digitos", type=int, default=None)
    b.add_argument("--perspectiva", action="store_true")
    b.add_argument("--conf-min", type=float, default=CONF_MIN)
    b.add_argument("--salida", default="resultados")
    b.add_argument("--gpu", action="store_true")
    b.set_defaults(func=cmd_evaluar)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
