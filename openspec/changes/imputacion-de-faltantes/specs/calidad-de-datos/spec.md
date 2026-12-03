# Spec Delta

## ADDED Requirements

### Requirement: Faltantes comunes separados de variables rotas
El sistema SHALL aplicar primero el tratamiento de variables rotas, después la limpieza que declare el catálogo y al
final el relleno de faltantes comunes. El relleno SHALL dejar como están las celdas que reemplazó el tratamiento de
rotas o la limpieza, y SHALL no tomarlas como valor conocido.

#### Scenario: Faltante que deja el tratamiento de rotas
- **WHEN** una variable está rota en M y el tratamiento de rotas la deja faltante (sin valor anterior válido, o por
  cambio de régimen)
- **THEN** el relleno no la completa con un valor más viejo y queda faltante

#### Scenario: Faltante común después de un mes roto
- **WHEN** una variable llega faltante en M sin estar rota, y en M−1 estaba rota
- **THEN** el relleno toma el valor del mes anterior más reciente en que no estaba rota y estaba observada, no el que
  llegó ni el tratado de M−1

#### Scenario: Faltante que deja la limpieza
- **WHEN** el catálogo declara un cambio de definición y la limpieza pone una variable en faltante en los meses
  anteriores al cambio
- **THEN** el relleno no la completa: el faltante significa «todavía no se medía así»

#### Scenario: Calidad del mes con relleno
- **WHEN** se consulta la calidad de datos de un mes procesado con un catálogo con relleno
- **THEN** el registro del mes dice qué relleno se aplicó y cuántas celdas se rellenaron, aparte de las variables
  rotas y su tratamiento
