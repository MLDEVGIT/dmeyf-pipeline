# Spec Delta

## MODIFIED Requirements

### Requirement: Tratamiento de variables rotas
El sistema SHALL aplicar a los valores de una variable rota, en el mes en que está rota y antes de calcular las
variables derivadas, un único tratamiento (reemplazarlos por faltante o por el último valor conocido del cliente),
elegido con meses de 2019, y SHALL aplicar el mismo tratamiento a la historia que usa la fábrica de modelos. Las
variables de ventana (tendencia y evento) SHALL calcularse con ese valor tratado en todos los meses de su ventana.

#### Scenario: Derivadas de una variable rota
- **WHEN** una variable está rota en el mes M
- **THEN** su valor en M y sus variables históricas en M+1 y M+2 que dependen de M se calculan con el valor tratado,
  no con el cero que llegó

#### Scenario: Mismo tratamiento en entrenamiento
- **WHEN** la fábrica de modelos arma el conjunto de entrenamiento con un mes que tiene variables rotas
- **THEN** esas variables figuran tratadas en ese mes, igual que en la corrida mensual

#### Scenario: El mes anterior también está roto
- **WHEN** una variable está rota en M y también lo estaba en M−1
- **THEN** el tratamiento no toma como valor conocido el de un mes roto

#### Scenario: Tratamiento elegido con 2019
- **WHEN** se consulta por qué se aplica ese tratamiento y no otro
- **THEN** hay un experimento versionado que inyecta variables rotas en meses de 2019, compara no tratar, faltante y
  último valor, y tiene la regla de decisión escrita antes de correrlo

#### Scenario: Ventana que incluye un mes roto
- **WHEN** una variable estuvo rota en M y se calculan las variables de ventana de M+3 con un catálogo que declara
  tendencia o evento
- **THEN** el punto de M entra en la ventana con su valor tratado (o no entra, si el tratamiento lo dejó faltante), y
  nunca con el cero que llegó
