# Reglas de negocio → pruebas · agentguard

Ésta es la compuerta real del proyecto (más que el % de cobertura, que está en 100 % de líneas y ramas): cada
regla tiene al menos una prueba que falla si la regla se rompe. Formato `archivo::prueba`.

## Las 8 reglas duras (`src/agentguard/policy.py::PolicyEngine.evaluate`)

| # | Regla | Prefijo exacto | Pruebas |
|---|---|---|---|
| — | Se evalúan **en este orden** y la primera violada nombra la negación | — | `tests/test_reglas.py::test_the_8_rules_fire_in_their_documented_order` · `tests/test_reglas.py::test_each_rule_alone_denies_with_its_exact_prefix` (8 casos) |
| 1 | Interruptor de paro: niega todo | `DENY:kill_switch` | `tests/test_policy.py::test_kill_switch_denies_everything` |
| 2 | Freno por gasto acumulado: se dispara en `gasto >= max_cost_burn` y se queda disparado | `DENY:circuit_breaker` | `tests/test_policy.py::test_circuit_breaker_trips_and_stays_tripped` · `tests/test_reglas.py::test_breaker_trips_exactly_at_the_burn_limit` |
| 3 | Contexto viejo: niega si la edad supera `max_staleness_s`; inerte sin presupuesto o sin edad; en el límite se permite | `DENY:stale_context` | `tests/test_policy.py::test_staleness_gate` · `tests/test_reglas.py::test_staleness_gate_is_inert_without_budget_or_age_and_allows_at_the_budget` |
| 4 | Sólo herramientas de la lista | `DENY:tool` | `tests/test_policy.py::test_allowlist_denies_unknown_tool` |
| 5 | El costo es un número, de cero para arriba; tope por llamada (en el tope se permite) y piso mínimo opcional | `DENY:invalid_cost` · `DENY:cost` · `DENY:min_cost` | `tests/test_untrusted_input.py::test_what_is_not_a_cost_is_denied_and_leaves_no_trace` (18 casos) · `tests/test_policy.py::test_per_call_cap` · `tests/test_reglas.py::test_cost_exactly_at_the_cap_is_allowed` · `tests/test_reglas.py::test_min_cost_floor_rejects_dust_and_allows_at_the_floor` |
| 6 | Límite de llamadas por ventana móvil; una llamada exactamente en el corte sale de la ventana | `DENY:rate_limit` | `tests/test_policy.py::test_rate_limit` · `tests/test_reglas.py::test_rate_window_evicts_a_call_exactly_at_the_cutoff` |
| 7 | Presupuesto de gasto por ventana (en el límite se permite; se recupera; su ventana puede ser distinta) | `DENY:spend_budget` | `tests/test_policy.py::test_spend_budget` · `tests/test_reglas.py::test_spend_budget_allows_exactly_the_budget_and_recovers_after_its_window` · `tests/test_reglas.py::test_spend_window_can_differ_from_the_rate_window` |
| 8 | Solvencia contra el presupuesto restante (el de la llamada tiene prioridad; lo ejecutado lo descuenta) | `DENY:insufficient_budget` | `tests/test_policy.py::test_budget_solvency` · `tests/test_reglas.py::test_solvency_uses_the_per_call_budget_and_allows_exactly_the_budget` · `tests/test_reglas.py::test_executed_actions_debit_the_remaining_budget` |
| — | Dentro de los límites se permite con razón exacta `ALLOW` | `ALLOW` | `tests/test_policy.py::test_allow_within_limits` |

## Reglas transversales

| Regla | Pruebas |
|---|---|
| La configuración es inmutable: el agente no puede subir sus límites | `tests/test_reglas.py::test_config_is_immutable` |
| Lo negado no consume nada (tasa, gasto por ventana, freno, presupuesto) | `tests/test_policy.py::test_denied_action_does_not_consume_budget` · `tests/test_reglas.py::test_denied_actions_never_consume_anything` |
| Un ALLOW nunca rompe un límite prometido, sobre historias arbitrarias | `tests/test_reglas.py::test_an_allow_never_breaks_a_promised_limit` (200 historias con semilla) |

## Lo que no es un número no abre la puerta ([ADR 0005](adr/0005-lo-que-no-es-un-costo-no-pasa.md))

| Regla | Pruebas |
|---|---|
| Un costo negativo, `NaN`, infinito, en texto o de cualquier otro tipo se niega y no deja rastro en ningún contador | `tests/test_untrusted_input.py::test_what_is_not_a_cost_is_denied_and_leaves_no_trace` |
| `Decimal` y `Fraction` cuentan como cualquier costo | `tests/test_untrusted_input.py::test_money_in_decimal_is_a_cost_like_any_other` |
| El polvo de redondeo por debajo de cero cuenta como cero y no devuelve nada | `tests/test_untrusted_input.py::test_float_dust_below_zero_counts_as_zero` |
| El nombre de la herramienta puede ser cualquier cosa: la negación sigue siendo un renglón corto, que no falsifica otro en la bitácora | `tests/test_untrusted_input.py::test_a_tool_name_can_be_anything_and_the_denial_stays_one_short_line` · `tests/test_untrusted_input.py::test_a_tool_nested_too_deep_to_print_is_denied_too` · `tests/test_untrusted_input.py::test_a_normal_tool_name_reads_the_same_as_before` |
| Lo que corrió por un costo desconocido cuenta como infinito: cierra el freno, y un reinicio no lo perdona | `tests/test_untrusted_input.py::test_an_action_that_ran_for_an_unknown_cost_trips_the_breaker` |
| Un estado guardado con cantidades imposibles vuelve cerrado | `tests/test_untrusted_input.py::test_a_poisoned_state_comes_back_closed` · `tests/test_untrusted_input.py::test_a_poisoned_window_denies_until_it_expires` |
| Una edad o un presupuesto que no es un número niega | `tests/test_untrusted_input.py::test_an_age_or_a_budget_that_is_not_a_number_denies` |
| Un límite que no limita (`NaN`, negativo, ventana de cero segundos) no se acepta | `tests/test_untrusted_input.py::test_a_limit_that_does_not_limit_is_refused` |
| La lista de herramientas es una copia, y nunca un texto | `tests/test_untrusted_input.py::test_the_allowlist_is_a_copy_and_never_a_string` |
| `evaluate()` contesta, no aparta: las acciones propuestas a la vez se registran una por una | `tests/test_untrusted_input.py::test_actions_proposed_at_once_are_counted_one_by_one` |

## Máquina de estados del freno: armado → disparado

| Transición | Pruebas |
|---|---|
| armado → disparado al alcanzar el gasto límite | `tests/test_reglas.py::test_breaker_trips_exactly_at_the_burn_limit` |
| **Inválida** disparado → armado: ninguna acción, costo cero, otra herramienta, hora lejana, contexto fresco ni presupuesto lo rearma | `tests/test_reglas.py::test_tripped_to_armed_is_an_invalid_transition` · `tests/test_policy.py::test_circuit_breaker_trips_and_stays_tripped` |
| **Inválida** disparado → armado por reinicio: el estado restaurado mantiene el freno | `tests/test_policy.py::test_snapshot_restore_preserves_tripped_breaker` |
| El freno se re-deriva del gasto aunque la bandera se haya perdido | `tests/test_reglas.py::test_breaker_rederives_from_spend_even_if_the_flag_was_lost` |
| Disparado con un límite menor, lo dice así: no afirma que se llegó al límite nuevo | `tests/test_untrusted_input.py::test_a_breaker_tripped_under_a_lower_limit_does_not_claim_the_new_one_was_reached` |

## Estado a prueba de caídas (`snapshot` / `restore`)

| Regla | Pruebas |
|---|---|
| El estado sobrevive a JSON y conserva cada contador (no se ponen en cero las ventanas) | `tests/test_reglas.py::test_snapshot_survives_json_and_restores_every_counter` |
| Restaurar un estado vacío equivale a un motor nuevo | `tests/test_reglas.py::test_restore_of_an_empty_state_is_a_fresh_engine` |

## Documentación que no miente (archivo dorado)

| Regla | Pruebas |
|---|---|
| Las decisiones del ejemplo incluido son las del archivo dorado | `tests/test_ejemplo.py::test_example_decisions_match_the_golden_file` |
| El bloque «Output» del README es exactamente lo que imprime el ejemplo | `tests/test_ejemplo.py::test_readme_output_block_matches_the_golden_file` — encontró que el README prometía un 4.º ALLOW que el límite de 3 por ventana niega |
| Este mapa cita todas las pruebas, y ninguna que no exista | `tests/test_reglas_doc.py::test_the_map_of_rules_cites_every_test_and_none_that_does_not_exist` |

## La demo contesta lo mismo que la biblioteca ([ADR 0004](adr/0004-playground-como-puerto-js-sin-backend.md))

Estas pruebas abren la página en un Chrome sin ventana, con las cabeceras con las que se publica.

| Regla | Pruebas |
|---|---|
| La copia en JavaScript da la misma respuesta, letra por letra, a 16,000 acciones al azar, y salen las 10 negaciones posibles | `tests/test_demo.py::test_the_page_answers_the_same_as_the_library` |
| Los ladrones de la página no le sacan más a la biblioteca | `tests/test_demo.py::test_the_thieves_of_the_page_get_no_more_out_of_the_library` |
| Lo que ve el visitante (cajas, respuestas y explicación) es lo que hizo la biblioteca | `tests/test_demo.py::test_what_the_visitor_sees_is_what_the_library_did` |
| El visitante cambia el permiso y el mismo truco se repite con ese límite; lo que no es un límite no cambia nada | `tests/test_demo.py::test_the_allowance_is_the_visitors_to_change` |
| De mil ladrones, ninguno pasa del permiso, y en el camino se ve al que más sacó | `tests/test_demo.py::test_a_thousand_thieves_never_get_past_the_allowance` |
| Cambiar de idioma conserva lo que se probó | `tests/test_demo.py::test_changing_language_keeps_what_was_tried` |
| Con animación o sin ella, el camino termina igual | `tests/test_demo.py::test_the_road_ends_the_same_with_motion_and_without` |
| En un celular de 320 px nada se sale de la pantalla | `tests/test_demo.py::test_nothing_sticks_out_of_the_narrowest_phone` |
| Los dos idiomas dicen lo mismo, con las mismas cifras, y no hay un texto que nadie vaya a leer | `tests/test_demo.py::test_the_page_says_the_same_in_both_languages` |
