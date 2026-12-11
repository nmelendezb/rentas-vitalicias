# Reserva de rentas vitalicias y riesgo de indexación al salario mínimo

Modelo en Python, con DuckDB, que calcula la reserva matemática de una cartera de rentas vitalicias
del sistema pensional colombiano y cuantifica el riesgo de que el salario mínimo (SMMLV) crezca más
que el IPC.

> **Advertencia sobre los datos.** La **cartera de 5.000 pólizas es ILUSTRATIVA** (sintética) y la
> **tasa técnica del 4 % real también es ilustrativa**. Los datos de entrada sí son reales: la tabla
> de mortalidad RV08 (Superfinanciera) y el histórico 2004–2026 del SMMLV y del IPC (DANE). Las cifras
> en pesos describen la cartera de ejemplo, no la de ninguna aseguradora. Lo que se puede llevar a
> otra cartera es el método y el orden de magnitud de los efectos relativos.

## La pregunta de negocio

¿Cuánta reserva adicional necesita una cartera de rentas vitalicias si el salario mínimo sigue
subiendo por encima de la inflación, y cuánto capital haría falta para cubrir ese riesgo con un
99,5 % de confianza?

## Contexto colombiano

Ninguna pensión puede ser inferior a un salario mínimo (Constitución, art. 48). Las mesadas por
encima del mínimo se reajustan cada enero con el IPC del año anterior (Ley 100 de 1993, art. 14),
mientras que las de un salario mínimo suben con el SMMLV decretado. En los últimos 22 años el SMMLV
creció, en promedio, 1,9 puntos por encima de la inflación, y en 2026 subió 23 % frente a una
inflación del 5,1 %. La aseguradora que paga una renta vitalicia de un salario mínimo asume ese
diferencial durante toda la vida del pensionado y la de su cónyuge. En la industria se le llama
riesgo de *deslizamiento* del salario mínimo.

## Metodología

| Paso | Qué hace | Dónde |
|---|---|---|
| Mortalidad | Tablas RV08 hombres y mujeres, extraídas de la Resolución 1555 de 2010 y validadas (l(x+1) = l(x) − d(x), q = d/l). Supervivencia mensual con distribución uniforme de muertes (UDD), que reproduce la e°(x) publicada. Choque de longevidad q_x · (1 − s). | `mortality.py` |
| Rentas | Renta mensual anticipada con 13 mesadas al año (la adicional en diciembre). Vida individual o conjunta con sustitución al 100 % al cónyuge. Probada contra fórmulas cerradas y casos calculados a mano. | `annuities.py` |
| Cartera | 5.000 pólizas sintéticas con semilla fija: 55 % en exactamente 1 SMMLV, el resto entre 1,01 y 25 SMMLV, y 57 % con cónyuge. | `portfolio.py` |
| Reserva | Valor presente esperado de las mesadas, descontado a la tasa técnica real. Reserva por póliza en Python; agregados y cortes en SQL. | `reserves.py`, `sql/` |
| Indexación | En términos reales: las mesadas de 1 SMMLV crecen con el diferencial SMMLV − IPC, y las demás son constantes, salvo que el piso del salario mínimo las alcance (`max(m, S_t)`). | `indexation.py` |
| Riesgo | AR(1) conjunto del diferencial y la inflación, calibrado por MCO con 2004–2025. 10.000 trayectorias vectorizadas. VaR y TVaR al 99,5 %. | `indexation.py`, `risk.py` |

Todos los supuestos, con valor, unidad y fuente, están en
[`config/assumptions.yaml`](config/assumptions.yaml). Las decisiones de diseño están en
[`docs/decisions.md`](docs/decisions.md).

## Resultados clave

La reserva base, con el SMMLV creciendo igual que el IPC, es de **2,59 billones de pesos**, unas 177
veces la masa mensual de mesadas. Las pólizas de 1 SMMLV son el 55 % de la cartera y el 33 % de la
reserva.

**1. Cada punto de diferencial cuesta cerca de 4 % de reserva, y el costo se acelera.** Con el
diferencial promedio de 2004–2025 (+1,88 pp), la reserva necesaria es 7,9 % mayor que la base: 204
mil millones de pesos más. Del aumento, el 95 % lo explican las pólizas que hoy están en el mínimo.
El resto viene de mesadas algo superiores al mínimo que el SMMLV termina alcanzando (el piso).

![Escenarios determinísticos](reports/figures/indexacion_determinista.png)

**2. La reserva base es insuficiente en todas las trayectorias simuladas.** Con el AR(1) calibrado,
la insuficiencia esperada es del 10,1 % de la reserva base, el VaR al 99,5 % del 17,5 % y el TVaR
del 18,5 %. La medida tipo capital (VaR − media) es del **7,4 %**, unos 192 mil millones de pesos.
Si el diferencial arranca en el +17,9 pp de 2026, la media sube al 16,6 % y el VaR al 25,8 %.

![Distribución de la insuficiencia](reports/figures/insuficiencia_montecarlo.png)

**3. 2026 no cabe en el modelo histórico.** Con 2026 en la muestra, la estimación del AR(1) da una
persistencia mayor que 1 (explosiva). Un solo año cambia la naturaleza del riesgo, así que se trata
como escenario de estrés y no como parte de la calibración.

![Diferencial histórico y simulado](reports/figures/diferencial_trayectorias.png)

**4. La tasa técnica pesa más, pero la indexación es el riesgo que no se puede calzar.** Mover la
tasa ±100 pb cambia la reserva entre −9,0 % y +10,6 %. La longevidad (−20 % en q_x) la sube 5,6 %,
y un punto de diferencial, 3,8 %. La tasa se puede gestionar con los activos; para el diferencial
no hay un instrumento de mercado que lo cubra.

![Sensibilidades](reports/figures/tornado_sensibilidades.png)

Las tablas completas están en [`reports/tables/`](reports/tables/), y un recorrido ejecutable en
[`notebooks/01_resumen.ipynb`](notebooks/01_resumen.ipynb).

## Limitaciones

- **Cartera ilustrativa.** Los resultados en pesos dependen de la mezcla de edades, sexos y mesadas
  supuesta. Con una cartera real, el peso de las pólizas de mínimo es el dato que más cambia la
  conclusión.
- **Tasa técnica ilustrativa (4 % real).** No se verificó la tasa vigente de la Superfinanciera. El
  modelo no reproduce el cálculo regulatorio de la reserva, y la medida de capital, inspirada en
  Solvencia II, no es el requerimiento colombiano.
- **Mortalidad estática.** La RV08 no proyecta mejoras futuras de la mortalidad. El choque de
  longevidad lo aproxima.
- **Beneficiarios simplificados.** Solo se modela el cónyuge, con vida independiente y sustitución
  vitalicia. No se incluyen hijos ni la pensión temporal del cónyuge menor de 30 años.
- **Modelo del diferencial.** Es un AR(1) con 22 observaciones e innovaciones normales, sin
  incertidumbre de parámetros ni cambios de régimen, así que la cola está subestimada. El piso de
  0 pp es una simplificación.
- **Fuentes.** El SMMLV viene de una fuente secundaria (Actualícese), porque el servidor del Banco de
  la República no estaba disponible. El valor de 2026 es transitorio (Decreto 0159 de 2026).
- **Fuera del alcance.** No se modelan los activos, el riesgo de tasa (ALM), los gastos ni los
  mecanismos estatales de cobertura del deslizamiento.

## Cómo reproducirlo

Requiere Python 3.11 o superior.

```bash
make setup     # entorno virtual e instalación (incluye extras de datos y notebook)
make data      # opcional: reconstruye los CSV de data/raw desde los originales archivados
make test      # pytest (más de 200 pruebas)
make run       # crea data/processed/rentas.duckdb e imprime todos los resultados
make report    # regenera reports/figures/*.png y reports/tables/*.csv
make notebook  # ejecuta notebooks/01_resumen.ipynb
```

Toda la corrida tarda unos segundos. El Monte Carlo de 10.000 trayectorias usa una valoración lineal
por tramos (`IndexedValuation`) y no recorre trayectoria por póliza.

> DuckDB está fijado en `<2` porque las ruedas 2.x exigen AVX (ver `docs/decisions.md`).

## Datos y fuentes

| Dato | Estado | Fuente |
|---|---|---|
| Tabla de mortalidad RV08 | **Real** | Superfinanciera, Resolución 1555 de 2010 |
| Inflación IPC dic–dic 2003–2025 | **Real** | DANE, anexos del IPC |
| SMMLV 1990–2026 | **Real**, fuente secundaria | Actualícese (compila los decretos) |
| Cartera de pólizas | **ILUSTRATIVA** | Generada con `rentas.portfolio` |
| Tasa técnica real 4 % | **Ilustrativa** | Supuesto propio |
| Parámetros del AR(1) | Calibrados con los datos reales | `rentas.indexation.calibrate` |

El detalle de URL y fechas de descarga está en [`data/raw/SOURCES.md`](data/raw/SOURCES.md).

## Estructura

```
config/assumptions.yaml   supuestos (valor, unidad, fuente)
data/raw/                 datos de entrada y originales en source/
sql/                      esquema y consultas DuckDB
src/rentas/               mortality, annuities, portfolio, reserves, indexation, risk, db, plots
tests/                    pruebas (fórmulas cerradas, casos a mano, consistencia Python vs SQL)
reports/                  figuras y tablas generadas
docs/                     memo para comité de riesgos y registro de decisiones
```
