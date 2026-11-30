# Prompts utilizados durante el desarrollo

Este documento reúne las instrucciones del usuario identificadas en el historial compartido de Claude. Se conservan las expresiones originales en los prompts principales. Los mensajes breves de seguimiento se incluyen únicamente cuando dieron lugar a una modificación o decisión del prototipo.

## 1. Solicitud inicial del prototipo

> Elaborame un codigo en python para poder obtener una lectura de un medidor de electricidad real, añadele tambien porcentajes de precision y si hay diversos casos como falta de luz, cambio de cifra, distorsion en la imagen, entre otros. Explicame a su vez como ejecutar dicho codigo

## 2. Solicitud de mejora del prototipo

> hazme el prototipo mejor, hazlo en python esta vez por favor

## 3. Solicitud de incorporación de una validación por concordancia

Durante las pruebas se observó que algunas variantes de preprocesamiento podían producir lecturas diferentes. Ante la propuesta de incorporar una señal para detectar esas discrepancias, el usuario respondió:

> si

Esta confirmación dio lugar a la incorporación de un criterio de acuerdo entre variantes, con la opción `--min-acuerdo`, para que el programa pueda marcar como `REVISAR` las lecturas que no alcancen el número mínimo de coincidencias configurado.

## 4. Otras indicaciones y decisiones tomadas durante las pruebas

Los siguientes mensajes del historial documentan decisiones y aclaraciones que orientaron las pruebas del sistema:

- Se confirmó que el valor mostrado por una de las fotografías era `001159`.
- Se aclaró que otra lectura real era `047943`, y no `047941`.
- Se explicó que el último dígito de esa fotografía estaba en transición, debido al cambio mecánico del contador.
- Se decidió buscar más fotografías para ampliar el conjunto de evaluación.

## 5. Alcance de la documentación

El historial compartido contiene tanto solicitudes como consultas de uso y mensajes de seguimiento. Por ello, este documento recoge las instrucciones y decisiones relacionadas con la creación y mejora del prototipo, y no presenta las respuestas de Claude como si fueran prompts del usuario.

La conversación también muestra que el código fue probado progresivamente con fotografías individuales antes de preparar un conjunto mayor de evaluación.
