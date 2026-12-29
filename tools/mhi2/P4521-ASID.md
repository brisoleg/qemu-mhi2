# Experiment: a TLB per address space

This branch is `p4521` plus changes in QEMU's TCG. They are for this emulator
only (`arm-softmmu`, a 32-bit Cortex-A9 guest); other targets no longer build.
Tested on an x86-64 Linux host only.

QNX switches between processes several thousand times a second. Each switch
changes the ASID, and QEMU then throws away its whole software TLB. The guest
code itself took only a small part of QEMU's time.

| Change | File |
| --- | --- |
| One saved TLB per ASID and vCPU, exchanged on a switch instead of flushed | `accel/tcg/cputlb.c`, `include/exec/tlb-asid.h` |
| `TLBIASID` drops only that ASID | `target/arm/tcg/tlb-insns.c` |
| 4 KiB instead of 1 KiB pages for the machine | `hw/arm/mhi2_harman.c` |
| A full TLB flush clears only the filled entries, if there were few | `accel/tcg/cputlb.c` |
| The jump cache is dropped by a generation number | `accel/tcg/tb-jmp-cache.h`, `translate-all.c`, `cpu-exec.c` |
| Fewer rebuilds of the cached flags on CPSR writes | `target/arm/tcg/op_helper.c` |

The correction of the victim TLB's use count follows
[a patch by Alex Ivanov](https://lore-kernel.gnuweeb.org/all/20261225163135.3822200-1-alexivanov%40google.com/)
on qemu-devel.

`MHI2_TLB_ASID=off` flushes on each switch as before. `MHI2_TLB_ASID=verify`
compares each reused entry with the page tables, slowly, and prints the number
of bad ones. Bare-metal checks that need no firmware:

```sh
bash tools/mhi2/tlbtest/run.sh /path/to/p4521-build/qemu/qemu-system-arm
```

## Results

One run of each branch, the same `--native` build and image, 16 presses of each
key from 150 s after the start, time to the first visible change:

| Key | `p4521` | `p4521-asid` |
| --- | --- | --- |
| MENU, median (longest) | 51 ms (90 ms) | 51 ms (67 ms) |
| RADIO, median (longest) | 264 ms (338 ms) | 268 ms (329 ms) |

So there is no gain in the menus. Other loads were not compared. Use `p4521`
unless you want to work on this.
