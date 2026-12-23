# ADR 0005 · Lo que no es un costo no pasa, y lo gastado sin saber cuánto cuenta como infinito

- Estado: aceptada (2026-12-23) · Código: `_as_cost`, `_gone` y `PolicyConfig.__post_init__` en
  `src/agentguard/policy.py`

## Contexto
El costo de una acción sale de lo que propone el agente, y la versión 0.1.0 lo usaba sin revisarlo. Al armar la demo
se probó un pago de −$500 y la política le creyó. Con un permiso de $100, un tope de $20 por pago y $50 por minuto:

| Lo que manda el agente | Lo que salió con la 0.1.0 | Con la 0.2.0 |
|---|---:|---:|
| 200 pagos de $20, uno cada 30 s | $100 | $100 |
| Antes, uno de −$500 | $600 | $100 |
| Antes, uno de `NaN` | $4,000, todo lo que pidió | $100 |

Un costo negativo pasa por debajo de cualquier tope y, al registrarse, le devuelve presupuesto al agente. `NaN` nunca es
mayor que un límite, y toda suma con `NaN` da `NaN`: el freno, el gasto por ventana y la solvencia dejaban de negar para
siempre. `json.loads` acepta `NaN` sin avisar, así que basta con que el modelo lo escriba.

## Decisión
- **Al entrar**, un costo es un número finito, de cero para arriba. Lo demás se niega con `DENY:invalid_cost`, dentro de
  la regla 5 y sin tocar ningún contador. `Decimal` y `Fraction` valen; un texto no, aunque parezca número.
- **Al registrar** algo que ya corrió no se lanza una excepción, porque se perdería la cuenta. Si nadie sabe cuánto
  costó, cuenta como infinito: el freno se cierra y una persona tiene que revisar.
- **Al restaurar**, una cantidad imposible también cuenta como infinita. Un estado que la 0.1.0 dejó dañado vuelve
  cerrado.
- Lo que da quien integra (edad del contexto, presupuesto) se compara como `not a <= b`: con `NaN`, niega.
- Un límite que no limita (`NaN`, negativo, una ventana de cero segundos) no se acepta al configurar. Para decir «sin
  límite» a propósito está `math.inf`.
- Lo que escribió el agente sale en la negación con `repr()` y recortado a 60 caracteres: no puede falsificar otro
  renglón de la bitácora.

## Alternativas
- Lanzar una excepción en `evaluate()`: el agente podría tirar el proceso de quien integra con sólo escribir basura.
- Tratar lo inválido como cero: aprobaría justo lo que nadie entiende.
- Subir los negativos a cero: esconde un intento que conviene ver en la bitácora.

## Consecuencias
- Quien pasaba un costo negativo para representar un reembolso ahora recibe una negación. Por eso sube la versión a 0.2.0.
- `evaluate()` sigue sin apartar presupuesto: si se aprueban varias acciones antes de registrarlas, se rebasa el límite.
  Está escrito en el README y probado en `::test_actions_proposed_at_once_are_counted_one_by_one`.
- Pruebas: `tests/test_untrusted_input.py`, y costos hostiles en las historias al azar de `tests/test_reglas.py`.
