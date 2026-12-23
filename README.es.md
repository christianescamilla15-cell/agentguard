# Tollgate · `agentguard`

[![ci](https://github.com/christianescamilla15-cell/agentguard/actions/workflows/ci.yml/badge.svg)](https://github.com/christianescamilla15-cell/agentguard/actions/workflows/ci.yml)
[![seguridad](https://github.com/christianescamilla15-cell/agentguard/actions/workflows/seguridad.yml/badge.svg)](https://github.com/christianescamilla15-cell/agentguard/actions/workflows/seguridad.yml)

[English](README.md) · **Español**

**Un agente de IA se puede equivocar sin vaciar la caja.**

Los agentes llaman servicios, gastan dinero y mandan mensajes. El modelo que los mueve se puede equivocar, o puede
convencerlo una página que acaba de leer. Por eso no puede ser él quien cuide sus propios límites.

Tollgate es una biblioteca chica de Python entre lo que un agente propone y lo que de verdad se ejecuta. Ocho reglas fijas,
siempre en el mismo orden, dicen que sí o que no, y cada no trae su motivo. Nada de lo que escriba el agente cambia una
regla. No depende de ninguna otra biblioteca.

[![Los mismos pagos por dos casetas: con la regla de siempre la caja termina en $0, y con Tollgate en $900](docs/capturas/demo-es.png)](https://agentguard-amber.vercel.app/?lang=es)

**[Intenta vaciar la caja en tu navegador](https://agentguard-amber.vercel.app/?lang=es)**: eres el agente, hay $1,000 y sólo
tienes permiso de gastar $100. Escoge uno de seis trucos, o invéntate otro.

## Las ocho reglas

| | Regla | Qué cuida |
|---:|---|---|
| 1 | `kill_switch` | Un alto general: no pasa nada |
| 2 | `circuit_breaker` | Si el gasto total llega al tope, se cierra y se queda cerrado. Aguanta un reinicio si guardas su estado con `snapshot()` y lo devuelves con `restore()` |
| 3 | `staleness_gate` | No decide con información vieja |
| 4 | `tool_allowlist` | Sólo las herramientas permitidas, aunque el agente invente otra |
| 5 | `per_call_cost_cap` | Un costo que de verdad sea un costo (un número, de cero para arriba) y un tope por acción |
| 6 | `rate_limit` | Cuántas acciones caben en una ventana de tiempo |
| 7 | `spend_budget` | Cuánto se puede gastar en esa ventana, para que muchas acciones chicas no sumen una grande |
| 8 | `budget_solvency` | Nunca aprueba más de lo que queda |

## Usarla

```bash
pip install git+https://github.com/christianescamilla15-cell/agentguard   # todavía no está en PyPI
```

**Si la instalaste antes del 23 de diciembre de 2026, actualízala.** En la versión 0.1.0, una sola acción con costo negativo, o con
NaN, recibía un `ALLOW` y descomponía tres de las ocho reglas: con un permiso de $100 podían salir $600, o más. [Qué pasó y qué hacer](SECURITY.md#avisos--advisories).

El ejemplo completo está en el [README en inglés](README.md#30-second-example). Para correrlo hace falta el repositorio, porque
el paquete instalado no lo trae:

```bash
git clone https://github.com/christianescamilla15-cell/agentguard && cd agentguard
python examples/llm_tool_call_guard.py
```

## Lo que no hace

- **No revisa los argumentos** de cada acción. Eso le toca a la herramienta que la ejecuta.
- **No sabe quién es quién.** Va junto a tu control de acceso, no en su lugar.
- **No ejecuta nada.** El ejecutor lo pones tú.
- **No aparta lo que aprueba.** Sólo contesta. Si el agente propone varias acciones a la vez, registra cada una antes de evaluar la
  siguiente; si no, todas ven el mismo presupuesto.
- **No sabe cuánto costó de verdad.** Decide con el costo que le declaras. Al ejecutar, dale el real a `register_action()` para
  que cuente en las siguientes decisiones.
- **No es un secreto.** Un agente que vea las reglas o los motivos puede acomodar lo que propone. Los límites se cumplen igual,
  porque no dependen de que no los conozca.
- **Dentro del límite, el daño es posible.** Acota cuánto se puede perder, no lo evita.

## Cómo está probada

Cada regla tiene su prueba en la frontera exacta, y otra exige el orden en que se aplican. Además, 200 historias al azar buscan un
permiso que rompa un límite, con costos hostiles incluidos.

La demo corre una copia de las reglas en JavaScript. En cada cambio, 16,000 acciones al azar pasan por la página, en un Chrome sin
ventana, y por la biblioteca, y las dos tienen que contestar lo mismo a cada una.

Cada regla apunta a sus pruebas en [`docs/reglas.md`](docs/reglas.md). El CI las corre con Python 3.10 a 3.13, arma el paquete y prueba el ejemplo en una
instalación limpia.

## Licencia

MIT. Ver [LICENSE](LICENSE).
