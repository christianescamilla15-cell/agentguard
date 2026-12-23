# Runbook · agentguard

agentguard es una **biblioteca**: no hay un servicio que operar. Lo único desplegado es la demo (`demo/`, una copia de
las reglas en JavaScript que corre en el navegador).

| Qué | Dónde | Cómo se despliega hoy | Humo |
|---|---|---|---|
| Demo (`demo/`) | Vercel, proyecto `agentguard` → https://agentguard-amber.vercel.app | a mano, desde la **carpeta `demo/`**, que es la raíz del despliegue; el proyecto **no** está conectado a Git | `herramientas/humo.sh https://agentguard-amber.vercel.app` compara cada archivo publicado con el del repositorio |
| Paquete de Python | **no publicado** en PyPI (el nombre `agentguard` no existe allí) | se instala desde GitHub: `pip install git+https://github.com/christianescamilla15-cell/agentguard` | el job `paquete` del CI construye la rueda, la instala en un entorno limpio y corre el ejemplo |

Notas verificadas:

- `agentguard.vercel.app` **no** es de este proyecto (responde 402 `DEPLOYMENT_DISABLED`); el dominio propio es
  `agentguard-amber.vercel.app`.
- Las cabeceras de la página (CSP incluida) están en `demo/vercel.json`. La `vercel.json` de la raíz se quitó el
  2026-12-23: no se usaba, y con ella los archivos de la página daban 404.

## Desplegar

1. Todo cambio entra por PR a `main` con los checks requeridos en verde (`ci`, `seguridad`). Un check «skipped»
   cuenta como rojo: ningún job se salta en un PR.
2. Demo:

   ```bash
   cd demo
   vercel deploy                                 # vista previa: imprime su URL
   ../herramientas/humo.sh <url-de-la-preview>   # debe salir con 0
   vercel promote <url-de-la-preview>            # pasa esa misma vista previa a producción
   ../herramientas/humo.sh https://agentguard-amber.vercel.app
   ```

3. Si cambia `src/agentguard/policy.py`, `demo/engine.mjs` cambia en el mismo PR: `tests/test_demo.py` falla mientras no
   contesten lo mismo. Al fusionar hay que volver a desplegar la demo.

## Revertir

> **No ensayado todavía.** Esta revisión no despliega nada (regla del programa); el primer ensayo se anotará aquí
> con su fecha.

1. `vercel rollback` (vuelve al despliegue de producción anterior) o `vercel promote <url-anterior>`.
2. `herramientas/humo.sh https://agentguard-amber.vercel.app` sobre la versión restaurada.

## Diagnóstico

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| La demo carga sin estilos o sin botones | se desplegó la raíz del repo en vez de `demo/` | volver a desplegar desde `demo/` |
| La demo publicada contesta distinto que la biblioteca | se fusionó un cambio y no se volvió a desplegar | el humo dice qué archivo no coincide; desplegar otra vez |
| CI `pruebas`: falla `test_the_page_answers_the_same_as_the_library` | cambió una regla en Python o en JavaScript, y no en los dos | igualar `demo/engine.mjs` con `PolicyEngine` en el mismo PR |
| CI `pruebas`: falla `test_readme_output_block_matches_the_golden_file` | el README dejó de reflejar lo que imprime el ejemplo | regenerar `tests/golden/llm_tool_call_guard.txt` sólo si el cambio de comportamiento es intencional, y actualizar el bloque «Output» |
| Después de reiniciar, el freno vuelve a permitir | el integrador no persistió `snapshot()` o lo escribió sin atomicidad | persistir tras cada `register_action()` con escritura atómica (`os.replace`) y `restore()` al arrancar |
