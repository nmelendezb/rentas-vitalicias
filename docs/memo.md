# Memo para el Comité de Riesgos

**Asunto:** riesgo de indexación al salario mínimo en la cartera de rentas vitalicias
**Fecha de valoración:** 31 de diciembre de 2026
**Alcance:** cartera **ILUSTRATIVA** de 5.000 rentas en pago. La mortalidad (RV08) y el histórico
SMMLV/IPC son reales; la tasa técnica (4 % real) es ilustrativa. Las cifras en pesos son de ejemplo;
los porcentajes indican el orden de magnitud para una cartera con una composición parecida.

## Hallazgos

1. **La reserva base no incluye el deslizamiento.** Si el SMMLV crece igual que el IPC, la reserva es
   de 2,59 billones de pesos. Con el diferencial histórico 2004–2025 (+1,88 pp por año), la reserva
   necesaria es **7,9 % mayor**: 204 mil millones de pesos adicionales.
2. **El riesgo está concentrado.** Las pólizas de un salario mínimo son el 33 % de la reserva, pero
   explican el **95 %** del aumento. El 5 % restante viene de mesadas apenas superiores al mínimo que
   el SMMLV termina alcanzando.
3. **El costo crece más rápido que el diferencial.** +1 pp eleva la reserva 3,8 %, +2 pp 8,5 % y
   +3 pp 14,8 %.
4. **Distribución.** En 10.000 trayectorias de un AR(1) calibrado con 2004–2025, la insuficiencia
   esperada es del 10,1 % de la reserva base, con un **VaR al 99,5 % del 17,5 %** y un TVaR del
   18,5 %. La medida tipo capital (VaR − media) es del **7,4 %**, unos 192 mil millones de pesos. La
   reserva base resulta insuficiente en todas las trayectorias.
5. **2026 es una señal de alerta.** El alza del SMMLV en 2026 (+23 %, +17,9 pp sobre la inflación)
   rompe el modelo histórico: con ese dato el AR(1) se vuelve explosivo. Si el choque persiste, la
   insuficiencia esperada sube al 16,6 % y el VaR al 25,8 %.
6. **Comparación con otros riesgos.** ±100 pb en la tasa técnica mueven la reserva entre −9,0 % y
   +10,6 %, y una caída del 20 % en la mortalidad la sube 5,6 %. La tasa se puede calzar con activos;
   el diferencial no tiene cobertura de mercado.

## Recomendaciones

1. **Reconocer el deslizamiento en la medición interna.** Agregar al seguimiento de suficiencia de
   reservas un escenario con el diferencial histórico (+1,9 pp), y reportar aparte el segmento de
   pólizas de un salario mínimo.
2. **Asignar capital económico** para este riesgo, del orden del 7 % al 9 % de la reserva de la
   cartera expuesta (rango entre el escenario principal y el de estrés), hasta contar con la
   calibración sobre la cartera real.
3. **Correr el modelo con la cartera real** y la tasa técnica vigente. El resultado depende sobre
   todo de la proporción de mesadas en el mínimo o cerca de él.
4. **Revisar la tarificación** de las nuevas rentas de un salario mínimo con un supuesto de
   diferencial explícito, no nulo.
5. **Hacer seguimiento a 2027.** Actualizar el histórico con el IPC de diciembre de 2026 y el SMMLV
   de 2027, y confirmar si el valor de 2026 queda en firme. Si el diferencial vuelve a ser alto, el
   escenario de estrés pasa a ser el central.

## Limitaciones principales

Cartera y tasa técnica ilustrativas. Mortalidad estática (sin mejoras futuras). Solo se modela el
cónyuge como beneficiario. Un AR(1) estimado con 22 observaciones subestima la cola. No incluye
activos, gastos ni mecanismos estatales de cobertura. La medida de capital está inspirada en
Solvencia II y no es el requerimiento regulatorio colombiano.

*Detalle técnico y forma de reproducirlo: `README.md` y `docs/decisions.md`.*
