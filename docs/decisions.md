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

## 2026-12-11 — No se omite la verificación TLS
suameca.banrep.gov.co falló la verificación del certificado. No se descarga con la verificación
desactivada; la serie de inflación queda como plantilla para llenar a mano.
