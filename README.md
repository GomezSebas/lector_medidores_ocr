# Lector automático de medidores eléctricos (EasyOCR + OpenCV)
 
## Instalación
    pip install -r requirements.txt
(La primera ejecución descarga los modelos de EasyOCR; necesita internet una vez.)
 
## Archivos
- `lector_medidores.py`  pipeline completo (preprocesar → OCR → validar) y comandos `leer` / `evaluar`
- `metricas.py`          ELC, ED y CER (sección 2.5 del informe)
- `etiquetas_ejemplo.csv` formato de las etiquetas
## Preparar tus datos
1. Pon las fotos en una carpeta (ej. `fotos/`).
2. Crea `etiquetas.csv` con columnas `archivo,lectura_real,condicion`.
   - `lectura_real`: los dígitos que realmente muestra el medidor (con ceros a la izquierda).
   - `condicion`: etiqueta libre (luz_normal, poca_luz, reflejo, angulo_inclinado...). Sirve para
     el análisis de "en qué condiciones pierde confiabilidad".
## Uso
Una foto (guarda las imágenes intermedias en `./debug` para poner en el informe):
    python lector_medidores.py leer fotos/medidor_001.jpg --digitos 5 --guardar-debug
 
Evaluación completa:
    python lector_medidores.py evaluar --carpeta fotos --etiquetas etiquetas.csv --digitos 5 --perspectiva
 
Genera en `resultados/`:
- `resultados_base_sin_preproc.csv`  línea base: OCR sobre la foto cruda
- `resultados_propuesta.csv`         con preprocesamiento y validación
y en pantalla: ELC, ED y CER globales y por condición, y el % de acierto entre las lecturas aceptadas (OK).
## Qué parámetros ajustar
- `--digitos`: cantidad de dígitos del medidor (regla de validación).
- `--conf-min`: umbral de confianza (por defecto 0.40). Súbelo si quieres que acepte menos lecturas dudosas.
- `--perspectiva`: úsalo solo si las fotos incluyen el medidor completo inclinado; si recortas la pantalla, déjalo apagado.
## Declaración de IA (para el informe)
Código elaborado con asistencia de IA (Claude, Anthropic, 2026). Cítalo en la Introducción según APA 7 / IEEE.
 
## Regla de acuerdo entre variantes (opcional)
`--min-acuerdo N` (en `leer`) marca como REVISAR toda lectura que no coincida exactamente en al menos N variantes de preprocesamiento. Por defecto está desactivada (N=1). El comando `evaluar` compara automáticamente tres configuraciones (línea base, propuesta, propuesta con acuerdo ≥ 2) para que decidas con datos si conviene usarla.
