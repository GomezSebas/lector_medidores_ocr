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


## Declaración de uso de inteligencia artificial

El código de este repositorio (`lector_medidores.py` y `metricas.py`) fue elaborado con
asistencia de inteligencia artificial generativa: se utilizó Claude (Claude Sonnet 5.5,
Anthropic) en noviembre de 2026 para generar y modificar el código del prototipo.

**Qué hizo la IA:** generó el código base del pipeline (preprocesamiento con OpenCV,
lectura con EasyOCR, reglas de validación), el cálculo de las métricas ELC, ED y CER, y
las modificaciones posteriores que pidió el grupo, como la regla de acuerdo entre variantes.

**Qué hizo el grupo:** Hemos definido el tema, el problema, la eleccion de EasyOCR y el vinculo de ODS 7, los objetivos, la definicion de las 3 metricas, el diseño general del 
prototipo, el diagrama de flujo, la planificación del proyecto, probamos fotos, ejecutamos el codigo,.

**Verificación:** el código fue ejecutado y probado por el grupo con fotografías propias
[30]. Los resultados reportados en el informe provienen de esas
ejecuciones.

El texto del informe fue redactado por los autores. Los prompts utilizados se encuentran en
[].

**Referencia (APA 7):**
Anthropic. (2026). *Claude* (Claude Sonnet 5.5) [Modelo de lenguaje de gran tamaño]. https://claude.ai
