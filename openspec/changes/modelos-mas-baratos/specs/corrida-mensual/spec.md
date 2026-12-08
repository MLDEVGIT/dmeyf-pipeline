## MODIFIED Requirements

### Requirement: Catálogo predeterminado respaldado
El catálogo predeterminado SHALL ser uno cuya recomendada (o la receta del reajuste recomendado) cumplió la regla
de pliegues contra el anterior; uno que solo cambia la ventana o el reentrenamiento en la corrida por una decisión
escrita con su porqué; o uno que solo cambia el muestreo y cumplió, a igual tiempo, la regla de no pierde. SHALL tener
escritos, con ese mismo catálogo, el control de tiempo de su mes más largo y un ensayo completo de 202001–202006. El
ensayo MUST NOT elegir catálogos.

#### Scenario: Carpeta nueva sin pedir catálogo
- **WHEN** se prepara una carpeta de ejecución nueva sin indicar catálogo
- **THEN** la carpeta queda con el catálogo predeterminado vigente y su nombre figura en lo que la corrida registra

#### Scenario: El tiempo o el ensayo no pasan
- **WHEN** el mes más largo supera el límite de la consigna o algún mes del ensayo falla sus verificaciones
- **THEN** el predeterminado no cambia y el motivo queda escrito

#### Scenario: Cambio por la ventana de entrenamiento
- **WHEN** el predeterminado pasa a un catálogo con la misma receta entrenada con más meses, o con reentrenamiento en
  la corrida
- **THEN** la decisión del equipo, la receta medida de la que sale y su control de tiempo y ensayo están escritos, y el
  ensayo se informa sin comparar para elegir

#### Scenario: Cambio por una receta más barata
- **WHEN** el predeterminado pasa a un catálogo cuya receta solo cambia el muestreo de CONTINUA
- **THEN** están escritos la cantidad de modelos fijada por el tiempo, el resultado de la regla de no pierde con su
  control del corte, las equivalencias del reentrenamiento con su sustituta, el control de tiempo y el ensayo, y el
  catálogo dice que no es una mejora medida
