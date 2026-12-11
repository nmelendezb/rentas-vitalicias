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
