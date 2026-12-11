# Fuentes de datos

| Archivo | Contenido | Fuente | URL | Descarga |
|---|---|---|---|---|
| `source/resolucion_superfinanciera_1555_2010.htm` | Original: Resolución 1555 de 2010, Superintendencia Financiera (tablas RV08) | Compilación normativa de Colpensiones | https://normativa.colpensiones.gov.co/compilacion/docs/resolucion_superfinanciera_1555_2010.htm | 2026-12-11 |
| `tabla_mortalidad_rentistas_rv08.csv` | RV08 hombres (`_h`) y mujeres (`_m`), edades 15–110: l(x), d(x), q(x). Experiencia 2005–2008, radix 1.000.000 a los 15 años | Extraído del HTML anterior con `scripts/fetch_data.py` | — | 2026-12-11 |
| `historico_smmlv_ipc.csv` | **Plantilla vacía, pendiente**: incremento anual del SMMLV (%) e inflación IPC dic–dic (%) | Banco de la República / DANE | ver abajo | — |

## Pendiente: salario mínimo e inflación

El 2026-12-11 no fue posible descargarlos automáticamente:

- **Salario mínimo** (Banco de la República, serie histórica 1.1.1.SLR): el servidor `totoro.banrep.gov.co`
  respondió con una página de "Sitio temporalmente fuera de servicio" en lugar del Excel. `make data`
  lo reintenta, detecta la página de mantenimiento y no guarda nada si vuelve a fallar.
  URL: https://totoro.banrep.gov.co/analytics/saw.dll?Download&Format=excel2007&Extension=.xlsx&BypassCache=true&path=%252Fshared%252fSeries%20Estad%25c3%25adsticas_T%252F1.%20Salarios%252F1.1%20Salario%20m%25C3%25ADnimo%20legal%20en%20Colombia%252F1.1.1.SLR_Serie%20historica%20IQY&lang=es&NQUser=publico&NQPassword=publico123&SyncOperation=1
- **Inflación anual (IPC dic–dic)**: https://suameca.banrep.gov.co/estadisticas-economicas/informacionSerie/100001/inflacion_y_meta
  Es una aplicación JavaScript (los datos no vienen en el HTML) y su certificado TLS no se pudo verificar.

Para llenar `historico_smmlv_ipc.csv` a mano: una fila por año, con los porcentajes como números
(p. ej. `5.2`, no `0.052` ni `5,2 %`). `incremento_smmlv_pct` es la variación del SMMLV decretado frente
al del año anterior; `inflacion_ipc_pct` es la variación del IPC de diciembre a diciembre del año
anterior (la que se usa para fijar el incremento).
