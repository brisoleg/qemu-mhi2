#!/usr/bin/env bash
# Bare-metal checks of the TLB changes, without firmware: run.sh /path/to/qemu-system-arm
set -eu
qemu=$1; here=$(cd "$(dirname "$0")" && pwd); out=$(mktemp -d); trap 'rm -rf "$out"' EXIT
cc="arm-none-eabi-gcc -mcpu=cortex-a9 -marm -O1 -ffreestanding -nostdlib -Wl,-Ttext=0x60010000 -Wl,-e,_start"
boot() { timeout 50 "$qemu" -M vexpress-a9 -cpu cortex-a9 -nographic -monitor none -serial null -audio none -kernel "$1" -semihosting-config enable=on,target=native; }
$cc -o "$out/smoke.elf" "$here/smoke.S" 2>/dev/null
$cc -o "$out/remap.elf" "$here/remap.S" 2>/dev/null
$cc -DROUNDS=400000 -o "$out/asid.elf" "$here/asidtest.c" -lgcc 2>/dev/null
$cc -DROUNDS=400000 -DNOINV -o "$out/noinv.elf" "$here/asidtest.c" -lgcc 2>/dev/null
boot "$out/smoke.elf" & boot "$out/remap.elf" & MHI2_TLB_VERIFY=1 boot "$out/asid.elf" & MHI2_TLB_ASID=verify boot "$out/asid.elf" &
for job in $(jobs -p); do wait "$job"; done
# Without the TLB maintenance the same test has to find stale entries.
! boot "$out/noinv.elf"
echo "TLB checks passed"
