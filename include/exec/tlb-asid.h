/* Per-ASID soft TLBs for the local ARMv7 guest (short descriptors, ASID in CONTEXTIDR). */
#ifndef MHI2_TLB_ASID_H
#define MHI2_TLB_ASID_H
/* Jump cache tag: flush epoch above, owner-selected address space below. */
#define JC_CTX_BITS 24
#define JC_CTX_MASK ((1ull << JC_CTX_BITS) - 1)
/* Owner thread only. modes: the MMU indexes whose entries depend on the ASID.
 * root[] identifies the page tables that are active now. */
void tlb_switch_asid(CPUState *cpu, uint8_t from, uint8_t to, const uint64_t root[2],
                     uint32_t modes);
/* TLBIASID on the owner thread; cur is the ASID that is active. */
void tlb_flush_asid(CPUState *cpu, uint8_t asid, uint8_t cur);
#endif
