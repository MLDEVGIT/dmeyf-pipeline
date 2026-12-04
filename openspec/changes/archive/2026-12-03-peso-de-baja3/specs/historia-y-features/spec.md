# Spec Delta

## MODIFIED Requirements

### Requirement: Clases que maduran
El sistema SHALL calcular la clase ternaria de cada mes con una única regla, usada en el entrenamiento, la evaluación y
el seguimiento: un cliente del mes M es CONTINUA si está en M+2, BAJA+2 si está en M+1 y no en M+2, y BAJA+1 si no
está en ninguno de los dos. Ninguna clase de M SHALL darse por definitiva antes de recibir M+2. El entrenamiento SHALL
poder subdividir CONTINUA solo como lo permite el requisito «Bajas a tres meses solo para entrenar»; la clase ternaria
no cambia por eso.

#### Scenario: Llega el mes M
- **WHEN** se procesa el mes M
- **THEN** quedan definidas las clases del mes M−2 y ningún mes posterior a M−2 figura con clases definitivas

#### Scenario: Cliente que vuelve
- **WHEN** un cliente del mes M falta en M+1 y vuelve en M+2
- **THEN** su clase en M es CONTINUA

#### Scenario: Mes con un solo mes posterior
- **WHEN** de M solo se recibió M+1
- **THEN** los ausentes en M+1 se informan aparte como provisionales y M no tiene clases ni métricas definitivas

## ADDED Requirements

### Requirement: Bajas a tres meses solo para entrenar
El sistema SHALL poder marcar como BAJA+3 a un cliente del mes M que es CONTINUA y que está en M+1 y en M+2 y no en
M+3. BAJA+3 SHALL existir solo en las filas de entrenamiento de un modelo cuyo catálogo la declara; la evaluación, la
ganancia, los cortes, la corrida mensual y el seguimiento SHALL seguir viendo a esos clientes como CONTINUA.

#### Scenario: Cliente que se va al tercer mes
- **WHEN** un cliente del mes M está en M+1 y en M+2 y falta en M+3
- **THEN** su clase ternaria en M es CONTINUA y su etiqueta para entrenar, si el catálogo declara BAJA+3, es BAJA+3

#### Scenario: Cliente que vuelve y se va
- **WHEN** un cliente del mes M falta en M+1, está en M+2 y falta en M+3
- **THEN** su clase en M es CONTINUA y no es BAJA+3

#### Scenario: Evaluación de un modelo entrenado con BAJA+3
- **WHEN** se mide la ganancia o se elige el corte de un modelo entrenado con BAJA+3 en un mes de desarrollo
- **THEN** los clientes de ese mes que se irían al tercer mes cuentan como CONTINUA, igual que para cualquier otro
  modelo

#### Scenario: BAJA+3 madura en M+3
- **WHEN** del mes M se recibieron M+1 y M+2 pero no M+3
- **THEN** M no tiene etiqueta BAJA+3 y no puede usarse como mes con BAJA+3 para entrenar

#### Scenario: Dos cálculos de la etiqueta que coinciden
- **WHEN** se genera la etiqueta BAJA+3 de un mes
- **THEN** dos cálculos independientes de la regla dan las mismas filas, todas son CONTINUA en la clase ternaria, y
  cada BAJA+3 de M es BAJA+2 en M+1 cuando M+1 tiene clase
