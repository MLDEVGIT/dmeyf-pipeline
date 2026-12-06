# Spec Delta

## ADDED Requirements

### Requirement: Catálogo predeterminado respaldado
El catálogo que la corrida usa cuando no se le pide otro SHALL ser uno cuya estrategia recomendada cumplió la regla de
mejora con pliegues contra el predeterminado anterior, y SHALL tener escritos, medidos con ese mismo catálogo, el
control de tiempo de su mes más largo y un ensayo completo de 202001–202006. El ensayo MUST NOT usarse para elegir
entre catálogos.

#### Scenario: Carpeta nueva sin pedir catálogo
- **WHEN** se prepara una carpeta de ejecución nueva sin indicar catálogo
- **THEN** la carpeta queda con el catálogo predeterminado vigente y su nombre figura en lo que la corrida registra

#### Scenario: El tiempo o el ensayo no pasan
- **WHEN** el mes más largo supera el límite de la consigna o algún mes del ensayo falla sus verificaciones
- **THEN** el predeterminado no cambia y el motivo queda escrito

### Requirement: Cambio de predeterminado sin efecto hacia atrás
Cambiar el catálogo predeterminado MUST NOT alterar las carpetas de ejecución ya preparadas, y el predeterminado
anterior SHALL seguir disponible pidiéndolo por su nombre.

#### Scenario: Carpeta preparada antes del cambio
- **WHEN** se procesa un mes en una carpeta preparada con el predeterminado anterior
- **THEN** la corrida usa el catálogo con el que se preparó esa carpeta y sus salidas no cambian

#### Scenario: Predeterminado anterior pedido por nombre
- **WHEN** se prepara una carpeta nueva pidiendo `cf01`
- **THEN** la carpeta queda con `cf01` y la corrida produce las mismas salidas que antes del cambio
