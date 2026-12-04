"""Etapas de la corrida mensual (diseño, decisión 1). Cada una es un módulo con `correr(ctx)`, que recibe el contexto
del ejecutor (ejecutor.Contexto) y devuelve su resultado; el ejecutor lo deja en `ctx.resultados[<etapa>]` para las
siguientes. En `ctx.datos` está lo que arma mensual.py para la corrida: la carpeta (env), el reporte del mes (rep), la
política de incidentes (pol), los tiempos, el área de trabajo (trabajo, diag), la conexión de DuckDB (con) y el estado
del mes (est, reg).

  recepcion -> validacion -> perfil -> features -> verificar_features -> reajuste -> inferencia -> estrategias
  -> escritura -> publicacion
"""
