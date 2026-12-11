# Registro de decisiones

Cada entrada: fecha, decisión y motivo.

## 2026-12-11 — DuckDB fijado en `>=1.1,<2`
Las ruedas de DuckDB 2.x exigen instrucciones AVX y fallan con "Illegal instruction" en CPUs sin AVX
(la máquina de desarrollo es un Intel Pentium Silver N6000). DuckDB 1.5.x funciona y cubre todo lo
que necesita el proyecto. Se revisa cuando haya ruedas 2.x sin AVX obligatorio.

## 2026-12-11 — Tabla de mortalidad: RV08 real, extraída del HTML de Colpensiones
Se usa la tabla RV08 (Resolución 1555 de 2010 de la Superfinanciera) extraída del HTML de la compilación
normativa de Colpensiones; no hizo falta recurrir al PDF de Fasecolda. Se guarda el HTML original y el
CSV es reproducible con `make data`; una prueba verifica que re-extraer el HTML da el mismo CSV.
Se descarta la columna e°(x) publicada (es derivada y se recalcula). La tabla se valida con las
identidades l(x+1) = l(x) − d(x) y q(x) = d(x)/l(x) con tolerancia de medio dígito en el sexto decimal.

## 2026-12-11 — Fuentes del histórico SMMLV / IPC
- **Inflación: DANE**, anexos oficiales del IPC (variación "en año corrido" en diciembre = dic–dic),
  validada contra los índices de diciembre (diferencia ≤ 0,02 pp).
- **Salario mínimo: Actualícese** (secundaria). El Excel del Banco de la República estaba en
  mantenimiento, banrep.gov.co bloquea la descarga automática con una página antibots y suameca no envía
  su certificado intermedio. No se desactivó la verificación TLS ni se usó la API interna de suameca.
  El incremento se calcula con los valores en COP, no con el porcentaje redondeado de la página.
- Emparejamiento: incremento del SMMLV del año t frente a la inflación dic–dic de t−1.

## 2026-12-11 — 2026 se conserva, marcado como atípico y provisional
El incremento del SMMLV de 2026 (+23 %, vigente transitoriamente por el Decreto 0159 de 2026 tras una
orden judicial; el Decreto 1469 de 2025 había fijado +23,7 %) da un diferencial de unos 17,9 pp, muy por
encima del resto de la serie. Se deja en los datos. En la calibración del modelo estocástico (fase 6) se
reportará el resultado con y sin 2026, porque un solo punto así domina la media y la varianza.

## 2026-12-11 — Sin tabla sintética de Gompertz-Makeham
El plan preveía una tabla sintética ILUSTRATIVA para que el pipeline corriera mientras faltaba la
tabla oficial. Como la RV08 real ya está extraída y validada, no se genera ni la plantilla vacía ni la
tabla sintética: serían archivos sin uso que confunden sobre qué datos son reales. Las pruebas que
necesitan casos cerrados (fase 2) construyen sus propias tablas dentro del test.

## 2026-12-11 — Edades fraccionarias con UDD
La supervivencia entre edades enteras usa distribución uniforme de muertes (l_x lineal dentro del
año). Con ese supuesto, la esperanza de vida completa calculada reproduce la columna e°(x) publicada
en la Resolución 1555 de 2010 (prueba automática), lo que indica que es el mismo supuesto de la tabla.
Las funciones aceptan edades fraccionarias, así que la cartera puede usar edad exacta.

## 2026-12-11 — Codificación de sexo
En el código y en DuckDB: `M` (hombre) y `F` (mujer). Los CSV de origen conservan los sufijos en
español (`_h`, `_m`); la conversión está en `rentas.mortality.RV08_SEX_COLUMNS`.

## 2026-12-11 — Convención de pagos de la renta
- Mesada anticipada: se paga al inicio de cada mes; la primera, en la fecha de valoración.
- 13 mesadas al año: la adicional se paga junto con la de diciembre (Ley 100, art. 50 la paga con la
  de noviembre en la primera quincena de diciembre; la diferencia de días no es material).
- No se modela la mesada 14 (subsiste solo para ciertos casos anteriores a 2011).
- Reajuste anual en enero. Los flujos se agrupan por "año de reajuste" (`pv_by_adjustment_year`):
  cualquier trayectoria de crecimiento, determinística o simulada, se aplica con un producto
  matricial sin recalcular la supervivencia.
- Fecha de valoración 2026-12-31; la primera mesada valorada es la de enero de 2027. Las mesadas de
  la cartera están en pesos de 2026, así que ya ese primer enero hay un reajuste. Las funciones de
  `annuities` tratan los pagos hasta el primer enero como nivel 0; el reajuste de enero de 2027 se
  aplica como un factor explícito al valorar la cartera (fase 5). En el escenario base, en términos
  reales, ese factor es 1 para las mesadas indexadas al IPC.

## 2026-12-11 — Beneficiarios: solo cónyuge, de por vida, vidas independientes
La renta conjunta modela al rentista y un cónyuge con sustitución al 100 % y vidas independientes.
Se simplifica: no se modelan hijos beneficiarios (rentas temporales hasta los 25 años o por
invalidez) ni la pensión temporal de 20 años del cónyuge menor de 30 sin hijos. Ambos efectos son
pequeños en una cartera de rentistas de edad y quedan como limitación documentada.

## 2026-12-11 — Tasa técnica ILUSTRATIVA
La tasa técnica real (4 % anual) está marcada como ilustrativa en el config: no se verificó la tasa
vigente de la Superfinanciera para la reserva de rentas vitalicias. Las sensibilidades de la fase 7
muestran el efecto de ±100 pb.

## 2026-12-11 — Cartera sintética
- Marcada como ILUSTRATIVA: la constante `DATA_LABEL` en `rentas.portfolio`, la columna `data_label`
  de la tabla `policies` en DuckDB (con CHECK `'ILUSTRATIVO'`/`'REAL'`, para poder cargar algún día una
  cartera real sin cambiar el esquema) y el rótulo de las gráficas.
- Edades enteras a la fecha de valoración. Las funciones aceptan edades fraccionarias, pero con edades
  enteras los factores se pueden reutilizar entre pólizas iguales, lo que abarata el Monte Carlo.
- Cónyuge de sexo opuesto (simplificación); diferencia de edad normal, en promedio el hombre 3 años mayor.
- Mesada: 55 % exactamente en 1 SMMLV; el resto 1 + lognormal, mínimo 1,01 y tope de 25 SMMLV.
- Las mesadas se guardan en múltiplos del SMMLV y en pesos con el SMMLV de 2026 (valor real).
- Piso del salario mínimo: una mesada indexada al IPC no puede quedar por debajo de 1 SMMLV
  (Constitución, art. 48; Ley 100, art. 35). Si el SMMLV crece más que el IPC, las mesadas cercanas al
  mínimo terminan alcanzadas por el piso. Se modela en la fase 5 y su efecto se reporta aparte del de
  las pólizas que hoy están en el mínimo.

## 2026-12-11 — Indexación en términos reales
Todo se valora en pesos reales de la fecha de valoración (deflactados con el IPC), descontando a la
tasa técnica real. Una mesada indexada al IPC es constante en términos reales; el salario mínimo real
crece con el diferencial d entre el incremento del SMMLV y la inflación: 1 + g = (1 + π + d) / (1 + π),
con π = 3 % (meta de largo plazo del Banco de la República). El diferencial se aplica desde el reajuste
de enero de 2027.

## 2026-12-11 — Escenarios históricos
Hay datos reales, así que el escenario de "promedio histórico" no se omite. Se reportan dos: 2004-2025
(principal, +1,88 pp) y 2004-2026 (+2,57 pp), porque el dato de 2026 (+17,9 pp) es provisional y
atípico. El promedio es aritmético, en puntos porcentuales.

## 2026-12-11 — Descomposición del aumento de la reserva
El aumento frente a la base se divide en (a) pólizas que hoy están en 1 SMMLV y (b) pólizas por encima
del mínimo que el piso alcanza. Para valorar muchas trayectorias sin materializar trayectorias × pólizas,
`IndexedValuation` usa que Σ_i pv_ij · max(m_i, s) es lineal por tramos en s (orden por m, sumas
acumuladas y `searchsorted`). Una prueba lo compara con el cálculo póliza por póliza.

## 2026-12-11 — Modelo estocástico
- AR(1) conjunto para el diferencial (SMMLV − IPC) y la inflación, con innovaciones normales correlacionadas,
  estimado por MCO con 2004–2025: diferencial μ ≈ 2,05 pp, φ ≈ 0,52, σ ≈ 1,05 pp; inflación φ ≈ 0,42,
  σ ≈ 2,5 pp; correlación de innovaciones ≈ −0,23.
- **2026 no entra en la calibración.** Con 2026, el MCO da φ ≈ 1,84 (explosivo): un solo dato rompe el
  modelo. 2026 se usa como estrés: el AR(1) arranca en el diferencial de 2026 (+17,9 pp) en vez del de 2025.
- La media de la inflación se ancla en la meta del 3 % (la histórica 2003–2024 es ≈ 4,9 %); persistencia y
  volatilidad son las estimadas. La inflación solo entra al convertir el diferencial en crecimiento real.
- Piso del diferencial en 0 pp (simplificación inspirada en la Sentencia C-815 de 1999).
- No se modela la incertidumbre de los parámetros (22 observaciones): el VaR subestima la cola. Queda
  como limitación.
- VaR empírico (cuantil "higher") y TVaR como media de la peor fracción 1 − α de las trayectorias.
  Medida tipo capital: VaR 99,5 % − media, inspirada en Solvencia II; no es el cálculo regulatorio
  colombiano.
