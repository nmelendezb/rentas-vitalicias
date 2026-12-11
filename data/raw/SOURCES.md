# Fuentes de datos

| Archivo | Contenido | Fuente | URL | Descarga |
|---|---|---|---|---|
| `source/resolucion_superfinanciera_1555_2010.htm` | Original: Resolución 1555 de 2010, Superintendencia Financiera (tablas RV08) | Compilación normativa de Colpensiones | https://normativa.colpensiones.gov.co/compilacion/docs/resolucion_superfinanciera_1555_2010.htm | 2026-12-11 |
| `tabla_mortalidad_rentistas_rv08.csv` | RV08 hombres (`_h`) y mujeres (`_m`), edades 15–110: l(x), d(x), q(x). Experiencia 2005–2008, radix 1.000.000 a los 15 años | Extraído del HTML anterior con `scripts/fetch_data.py` | — | 2026-12-11 |
| `source/actualicese_historico_salario_minimo.html` | Original: histórico del salario mínimo 1990–2026 (valor en COP, variación, decreto) | Actualícese (fuente secundaria; compila los decretos anuales) | https://actualicese.com/historico-del-salario-minimo-y-el-auxilio-de-transporte/ | 2026-12-11 |
| `source/dane_anex-IPC-Variacion-nov2026.xlsx` | Original: variaciones porcentuales del IPC 2003–2026 (corte noviembre 2026) | DANE | https://www.dane.gov.co/files/operaciones/IPC/nov2026/anex-IPC-Variacion-nov2026.xlsx | 2026-12-11 |
| `source/dane_anex-IPC-Indices-nov2026.xlsx` | Original: índices del IPC, serie de empalme 2003–2026 | DANE | https://www.dane.gov.co/files/operaciones/IPC/nov2026/anex-IPC-Indices-nov2026.xlsx | 2026-12-11 |
| `salario_minimo_historico.csv` | SMMLV en COP por año, variación publicada y decreto, 1990–2026 | Extraído del HTML de Actualícese | — | 2026-12-11 |
| `inflacion_ipc_anual.csv` | Inflación IPC dic–dic (%) 2003–2025, y la misma recalculada con los índices de diciembre (validación) | Extraído de los anexos del DANE | — | 2026-12-11 |
| `historico_smmlv_ipc.csv` | Por año t: incremento del SMMLV en t (%, calculado con los valores en COP) e inflación IPC dic–dic de t−1 (%). 2004–2026 | Construido con `scripts/fetch_data.py` | — | 2026-12-11 |

Todos los CSV se regeneran con `make data` a partir de los originales archivados en `source/`.
La página de Actualícese no se redistribuye en el repositorio (es contenido de un medio privado): solo se
versiona el CSV extraído. `make data` la descarga si no está en `source/`.

## Notas

- **Emparejamiento t / t−1.** El SMMLV de un año se decreta en diciembre del anterior con la inflación de
  ese año a la vista, y las pensiones por encima del mínimo se reajustan en enero con el IPC del año
  anterior (Ley 100 de 1993, art. 14). Por eso la fila t lleva la inflación de t−1, y la diferencia entre
  columnas es la sobre-indexación del mínimo frente al resto de las mesadas en el año t.
- **Inflación 2026.** El anexo del DANE trae datos hasta noviembre de 2026; el "año corrido" de 2026 no es
  todavía la inflación dic–dic y se excluye. Cuando el DANE publique diciembre (comienzos de enero de 2027),
  hay que bajar el anexo nuevo, cambiar `IPC_LAST_YEAR`/`IPC_LAST_MONTH` y el nombre de archivo en
  `scripts/fetch_data.py`, y correr `make data`.
- **SMMLV 2026.** La tabla da $1.750.905 (+23,00 %) con el decreto 1469/25. Ese valor corresponde al
  Decreto 0159 de 2026 (19 de febrero), que fijó el salario *transitoriamente* en cumplimiento de una
  orden judicial; el Decreto 1469 de 2025 había decretado un alza del 23,7 %. Se usa el valor vigente de
  la tabla, pero 2026 debe tratarse como dato atípico y provisional (ver `docs/decisions.md`).
- **Fuente del SMMLV.** Actualícese es una fuente secundaria. Los valores de varios años se contrastaron con
  prensa económica (Portafolio) y todas las variaciones publicadas cuadran con los valores en COP (prueba
  automática). Cuando el servidor del Banco de la República vuelva a funcionar, conviene reemplazarla por
  la serie oficial (serie histórica 1.1.1.SLR):
  https://totoro.banrep.gov.co/analytics/saw.dll?Download&Format=excel2007&Extension=.xlsx&BypassCache=true&path=%252Fshared%252fSeries%20Estad%25c3%25adsticas_T%252F1.%20Salarios%252F1.1%20Salario%20m%25C3%25ADnimo%20legal%20en%20Colombia%252F1.1.1.SLR_Serie%20historica%20IQY&lang=es&NQUser=publico&NQPassword=publico123&SyncOperation=1
  El 2026-12-11 respondía con una página de "Sitio temporalmente fuera de servicio". `make data` lo
  reintenta y lo guarda solo si recibe un Excel de verdad.
- **Inflación antes de 2003.** Los anexos del DANE empiezan en 2003, así que el histórico emparejado
  arranca en 2004.
