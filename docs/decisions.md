# Registro de decisiones

Cada entrada: fecha, decisión y motivo.

## 2026-12-11 — DuckDB fijado en `>=1.1,<2`
Las ruedas de DuckDB 2.x exigen instrucciones AVX y fallan con "Illegal instruction" en CPUs sin AVX
(la máquina de desarrollo es un Intel Pentium Silver N6000). DuckDB 1.5.x funciona y cubre todo lo
que necesita el proyecto. Se revisa cuando haya ruedas 2.x sin AVX obligatorio.
