# ADR 0004 · El playground es un puerto a JavaScript, sin backend

- Estado: aceptada (se registra el 2026-11-19; actualizada el 2026-12-23) · Código: `demo/engine.mjs`

## Contexto
El playground debe dejar probar las 8 reglas sin instalar nada. treasuryforge resolvió lo mismo con una API en
Render que corre el motor real; aquí se eligió otra cosa.

## Decisión
`demo/` es una página estática (HTML + CSS + JS sin dependencias) con un puerto manual de
`PolicyEngine.evaluate`: mismas reglas, mismo orden y mismos prefijos `DENY:`. Se despliega en Vercel desde la
carpeta `demo/`.

## Alternativas
- Llamar a una API con la biblioteca real (como treasuryforge): cero desviación, pero un servicio que mantener y
  que se duerme en el plan gratuito.
- Pyodide (Python en el navegador): sin desviación, pero varios MB de descarga para una página de demostración.

## Consecuencias
- La copia puede desviarse del original. Hasta diciembre lo cuidaban el runbook y un humo que buscaba los prefijos.

## Actualización · 2026-12-23
- La demo se rehízo: el visitante intenta vaciar una caja que cuidan la regla de siempre y Tollgate.
- `tests/test_demo.py` cierra lo que había quedado pendiente (N08b): abre la página en un Chrome sin ventana, le pasa
  16,000 acciones al azar a las dos copias y exige la misma respuesta a cada una, letra por letra. También revisa que lo
  que ve el visitante sea lo que hizo la biblioteca.
- `herramientas/humo.sh` compara cada archivo publicado con el del repositorio, así que la demo publicada no puede quedarse
  atrás sin que se note.
