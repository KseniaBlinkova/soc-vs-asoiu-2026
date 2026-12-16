# Сохранённые результаты многоцикловой версии

Исходники соответствуют SHA-256 из source-sha256.json. Логи обновлены после возврата к одному многоцикловому ядру.

- simulation.log — успешный полный прогон make -B test test-grade5.
- synthesis.log — Yosys, ресурсы и check -assert.
- racing_nextpnr.log и racing_timing.json — размещение, трассировка и Fmax.
- reverse.vcd и reverse_assembled.vcd — ручной и собранный код, оба по 260 тактов.
- control.fst — проверки FSM, памяти, переходов, ошибок и reset.
- reaction.fst — два сценария таймера.

Диаграмма гонки создаётся через make test-racing в build/racing_sim/soc_top.fst. Большой файл здесь не дублируется. Повтор всех проверок описан в основном README.
