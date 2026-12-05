#!/usr/bin/env bash
# R02 (PLAN_PRUEBAS.md § 39): la remedición sobre M25. Son las acciones de scripts/r01_vm.sh con otra referencia
# (cf01_m25), la fila 0b (cf01_m25_s2), cf01 como descriptivo, su propio resumen (resultados/r02_pliegues.json) y su
# propia carpeta del bucket (gs://…/r02/pliegues/<mes>/<catálogo>/). De las carpetas de R01 (gs://…/pliegues/) solo se
# lee: las 20 semillas de cf01_m25 que R01 ya fabricó (se copian, comprobadas; acá se entrena solo el pool) y cf01.
# NO CORRER antes de que el código del cambio remedicion-sobre-m25 esté revisado y la rama esté actualizada con main
# (tasks.md, tarea 6.1: hace falta resultados/r01_pliegues.json con los nueve brazos; «nulo» lo comprueba al empezar).
# Este script no borra ni apaga la VM.
#
# Una VM NUEVA por cada «referencia-pliegue» y por cada «brazos» (preparan los datos desde el crudo); «nulo» y
# «evaluar» corren en una que ya preparó. Máximo 4 VMs a la vez.
#
# Etapa 1, cuatro VMs (≈ 35, 45, 50 y 60 min: 60 modelos cada una) y después «nulo» en la de 201909 (≈ 30 min):
#   for d in 201906 201907 201908 201909; do
#     bash scripts/vm.sh crear dmeyf-vm-r02-$d agustina/remedicion-sobre-m25
#     bash scripts/vm.sh entrar dmeyf-vm-r02-$d "nohup bash scripts/r02_vm.sh referencia-pliegue $d > /srv/r02.log 2>&1 &"
#   done
#   bash scripts/vm.sh entrar dmeyf-vm-r02-201909 "nohup bash scripts/r02_vm.sh nulo > /srv/r02_nulo.log 2>&1 &"
#   Deja resultados/r02_pliegues.json en la VM y gs://…/r02/r02_pliegues_etapa1.json. Se trae, se guarda como
#   resultados/r02_pliegues_etapa1.json, se escriben σ y la potencia en el § 39 y el § 40, se commitea y se pushea
#   ANTES de la etapa 2 (las VMs de la etapa 2 clonan la rama: «evaluar» compara contra ese archivo).
#   Si una «referencia-pliegue» se corta, NO relanzarla sobre la misma VM: los modelos reanudados no dejan la huella
#   de sus filas y «nulo» falla (muestras_distintas). Borrar la VM y la carpeta del bucket de ese pliegue, y de nuevo.
# Etapa 2, tres VMs (≈ 1 h 15 min cada una: los dos brazos y la fila 0b) y «evaluar» en una de ellas (≈ 50 min):
#   for b in cf01_m25_p05 cf01_m25_b305 cf01_m25_s2; do
#     bash scripts/vm.sh crear dmeyf-vm-r02-$b agustina/remedicion-sobre-m25
#     bash scripts/vm.sh entrar dmeyf-vm-r02-$b "nohup bash scripts/r02_vm.sh brazos $b > /srv/r02.log 2>&1 &"
#   done
#   bash scripts/vm.sh entrar dmeyf-vm-r02-cf01_m25_s2 \
#     "nohup bash scripts/r02_vm.sh evaluar cf01_m25_p05 cf01_m25_b305 > /srv/r02_evaluar.log 2>&1 &"
#   Se trae resultados/r02_pliegues.json, se escribe el § 40, se commitea y se pushea.
# Etapa 3, SOLO si los dos brazos mejoran (§ 39, punto 5): una VM (≈ 1 h 15 min + ≈ 50 min). «brazos» se niega a
# fabricar el combinado si resultados/r02_pliegues.json (el de la rama) no dice que los dos mejoran:
#   bash scripts/vm.sh crear dmeyf-vm-r02-comb agustina/remedicion-sobre-m25
#   bash scripts/vm.sh entrar dmeyf-vm-r02-comb "nohup bash scripts/r02_vm.sh brazos cf01_m25_p05_b305 > /srv/r02.log 2>&1 &"
#   bash scripts/vm.sh entrar dmeyf-vm-r02-comb "R01_NOMBRE=r02_combinado nohup bash scripts/r02_vm.sh evaluar \
#     cf01_m25_p05 cf01_m25_b305 cf01_m25_p05_b305 > /srv/r02_evaluar.log 2>&1 &"
#
# Avance: bash scripts/vm.sh entrar <vm> "tail -n 4 /srv/r02.log" (última línea «== … fin» o «== … FALLO …»).
set -euo pipefail
export R01_REFERENCIA=cf01_m25
export R01_NOMBRE="${R01_NOMBRE:-r02_pliegues}"
export R01_PROTOCOLO="PLAN_PRUEBAS.md § 39"
export R01_NULO_BRAZOS=cf01_m25_s2
export R01_DESCRIPTIVOS=cf01
export R01_PLIEGUES=r02/pliegues
export R01_REUSAR=pliegues
exec bash "$(dirname "$0")/r01_vm.sh" "$@"
