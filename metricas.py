"""
Métricas de evaluación de la sección 2.5 del informe.

    ELC = (1/N) Σ 1[ŷᵢ = yᵢ]                         exactitud de lectura completa
    ED  = (1/N) Σ [(1/Lᵢ) Σⱼ 1[ŷᵢⱼ = yᵢⱼ]]            exactitud por dígito
    CER = (1/N) Σ [d_L(yᵢ, ŷᵢ) / Lᵢ]                  tasa de error de caracteres

Las lecturas son SIEMPRE cadenas de texto (para no perder ceros a la izquierda).
"""

from collections import defaultdict
from typing import Dict, List, Sequence


def levenshtein(a: str, b: str) -> int:
    """Distancia de Levenshtein (1966): mínimo de sustituciones, inserciones y
    eliminaciones para convertir a en b. Programación dinámica O(len(a)·len(b))."""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    anterior = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        actual = [i]
        for j, cb in enumerate(b, 1):
            costo = 0 if ca == cb else 1
            actual.append(min(anterior[j] + 1,        # eliminación
                              actual[j - 1] + 1,      # inserción
                              anterior[j - 1] + costo))  # sustitución
        anterior = actual
    return anterior[-1]


def elc(reales: Sequence[str], preds: Sequence[str]) -> float:
    n = len(reales)
    return sum(1 for y, p in zip(reales, preds) if p == y) / n


def exactitud_digito(reales: Sequence[str], preds: Sequence[str]) -> float:
    """Compara posición por posición sobre la longitud REAL Lᵢ.
    Si la predicción es más corta, las posiciones faltantes cuentan como error;
    si es más larga, los dígitos sobrantes se ignoran aquí (los penaliza el CER)."""
    n = len(reales)
    total = 0.0
    for y, p in zip(reales, preds):
        L = len(y)
        if L == 0:
            continue
        aciertos = sum(1 for j in range(L) if j < len(p) and p[j] == y[j])
        total += aciertos / L
    return total / n


def cer(reales: Sequence[str], preds: Sequence[str]) -> float:
    n = len(reales)
    total = 0.0
    for y, p in zip(reales, preds):
        L = len(y)
        if L == 0:
            continue
        total += levenshtein(y, p) / L
    return total / n


def resumen(reales: Sequence[str], preds: Sequence[str]) -> Dict[str, float]:
    return {
        "N": len(reales),
        "ELC": elc(reales, preds),
        "ED": exactitud_digito(reales, preds),
        "CER": cer(reales, preds),
    }


def resumen_por_grupo(reales: Sequence[str], preds: Sequence[str],
                      grupos: Sequence[str]) -> Dict[str, Dict[str, float]]:
    """Mismas métricas, separadas por condición (iluminación, ángulo, etc.)."""
    por_grupo = defaultdict(lambda: ([], []))
    for y, p, g in zip(reales, preds, grupos):
        por_grupo[g][0].append(y)
        por_grupo[g][1].append(p)
    return {g: resumen(r, p) for g, (r, p) in sorted(por_grupo.items())}


def imprimir_resumen(res: Dict[str, float], sangria: str = "") -> None:
    print(f"{sangria}N   = {res['N']}")
    print(f"{sangria}ELC = {res['ELC']:.4f}  ({res['ELC']*100:.1f} %)")
    print(f"{sangria}ED  = {res['ED']:.4f}  ({res['ED']*100:.1f} %)")
    print(f"{sangria}CER = {res['CER']:.4f}  ({res['CER']*100:.1f} %)")
