# Seguridad

## Reportar una vulnerabilidad

Escribe a **christianescamilla15@gmail.com** con el asunto «Seguridad: agentguard». Respondo en 72 horas
hábiles y publico el arreglo con su aviso. Por favor no abras un issue público para vulnerabilidades.

Un hallazgo de seguridad aquí es, sobre todo, **una forma de que una acción pase cuando una regla debía negarla**
(o de que el estado con cierre se pierda): eso tiene prioridad sobre cualquier otra cosa.

## Avisos · Advisories

### 2026-12-23 · Un costo negativo o NaN descomponía tres reglas

**Afecta a la 0.1.0. Corregido en la 0.2.0.** Una sola acción con `cost` negativo o `NaN` recibía `ALLOW` y, al
registrarla, echaba a perder la cuenta del freno, del gasto por ventana y de la solvencia. Con un permiso de $100, un pago de −$500
dejaba salir $600; con `NaN` ya no había límite. Además, un nombre de herramienta con salto de línea falsificaba un
renglón de la bitácora, y uno que fuera una lista hacía que `evaluate()` lanzara una excepción.

- **Qué hacer:** `pip install --upgrade git+https://github.com/christianescamilla15-cell/agentguard`. Un estado que la 0.1.0
  haya guardado con cantidades imposibles vuelve con el freno cerrado, para que alguien lo revise.
- **Si todavía no puedes:** antes de `evaluate()`, niega toda acción cuyo costo no cumpla
  `isinstance(cost, (int, float)) and 0 <= cost < math.inf`.
- Lo encontré al armar la demo. El detalle y las alternativas están en el
  [ADR 0005](docs/adr/0005-lo-que-no-es-un-costo-no-pasa.md).

**In English.** *Affects 0.1.0, fixed in 0.2.0.* A single action with a negative or `NaN` cost got `ALLOW` and, once
registered, threw off the circuit breaker, the spend budget and the solvency rule. With a $100 allowance, one payment
of −$500 let $600 out; with `NaN` there was no limit left. A tool name with a line break could also forge a log line, and
one that was a list made `evaluate()` raise. Upgrade with the command above. If you can't yet, deny any action whose cost
fails `isinstance(cost, (int, float)) and 0 <= cost < math.inf` before calling `evaluate()`.

## Qué revisa cada cambio

| Revisión | Herramienta | Bloquea |
|---|---|---|
| Análisis estático | CodeQL (Python + JS de la demo) + Semgrep `p/default` (imagen 1.186.0 fijada por digest) | sí (Semgrep) |
| Tipos | mypy `--strict` | sí |
| Dependencias | Trivy fs sobre `ci/requirements.txt` | sí, en CRITICAL/HIGH con arreglo publicado |
| Configuración e IaC | Trivy config (hoy no hay Dockerfile ni IaC) | sí, en CRITICAL/HIGH |
| Secretos en toda la historia | gitleaks v8.21.2 (imagen fija; el job exige ver «N commits scanned» en la bitácora), CI y pre-commit | sí |
| Datos de terceros | `herramientas/confidencialidad.py` (CI y pre-commit) | sí |
| Inventario de componentes | SBOM (syft, SPDX) | no: se publica con cada versión |

La biblioteca **no tiene dependencias de ejecución**; lo único de terceros que corre es la cadena de
herramientas del CI, fijada con versión exacta en `ci/requirements.txt` (Dependabot propone las subidas con 7 días
de espera). Las acciones de GitHub van fijadas por SHA.

Cada revisión debe probar que analizó algo (archivos o paquetes > 0, `herramientas/verificar_reportes.py`); un
reporte vacío cuenta como fallo.

## Excepciones vigentes

| Excepción | Motivo | Revisar |
|---|---|---|

Las excepciones de Trivy viven en `.trivyignore`, cada una con fecha de vencimiento y motivo (hoy: ninguna).

## Límites conocidos (por diseño)

- La política trata `ProposedAction.args` como opaco: validar los argumentos es responsabilidad de cada herramienta.
- `evaluate()` sólo contesta, no aparta presupuesto. Si el agente propone varias acciones a la vez, hay que registrar cada
  una antes de evaluar la siguiente.
- `actor` se registra pero todavía no se usa para separar límites por actor.
- `snapshot()`/`restore()` sólo dan seguridad ante caídas si quien integra persiste el estado de forma atómica
  después de cada `register_action()`.
