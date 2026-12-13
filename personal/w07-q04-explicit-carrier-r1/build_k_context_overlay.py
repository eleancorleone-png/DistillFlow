"""Generate a separately named K candidate from the exact archived K body."""
import hashlib
from pathlib import Path
import sys

FROZEN = '87a5d0fb27641495713fffb0e64bb210f2ad36b9'


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError('frozen K anchor mismatch')
    return s.replace(old, new)


def generate(data):
    if hashlib.sha1(f'blob {len(data)}\0'.encode('ascii') + data).hexdigest() != FROZEN:
        raise ValueError('frozen K Git blob mismatch')
    s = data.decode('ascii')
    s = once(s, '#include "q04_k_capture_one_r1.h"',
                '#include "q04_k_context_capture_r1.h"\n#include <stdint.h>')
    s = once(s,
        'enum df_q04_k_result_r1 df_q04_k_capture_one_receipt_r1(\n'
        '    const struct df_q04_k_capture_pin_r1 *pin,struct df_q04_k_private_sample_r1 *out) {',
        '''static BOOL context_disjoint(const void *x,size_t xn,const void *y,size_t yn) {
    const uintptr_t a=(uintptr_t)x,b=(uintptr_t)y;
    return a && b && a<=UINTPTR_MAX-xn && b<=UINTPTR_MAX-yn &&
           (a+xn<=b || b+yn<=a);
}

enum df_q04_k_result_r1 df_q04_k_capture_context_once_r1(
    struct df_q04_k_context_r1 *ctx,const struct df_q04_k_capture_pin_r1 *pin,
    struct df_q04_k_private_sample_r1 *out) {''')
    s = once(s, '    if(!out) return status;\n    SecureZeroMemory(out,sizeof(*out));',
        '''    struct df_q04_k_pr44_holder_r1 *reader=NULL;
    const struct df_q04_ovl_pin_r1 *transport=NULL;

    /* Trusted pointer inputs only. Fail-safe on known overlap; never wipe
     * a carrier, frozen pin or buffer retained by native PR44. */
    if(!out || (pin && !context_disjoint(out,sizeof(*out),pin,sizeof(*pin))) ||
       (ctx && !context_disjoint(out,sizeof(*out),ctx,sizeof(*ctx))) ||
       (ctx && pin && !context_disjoint(ctx,sizeof(*ctx),pin,sizeof(*pin)))) return status;
    if(ctx) {
        reader=ctx->reader;
        if(reader && (!context_disjoint(out,sizeof(*out),reader,sizeof(*reader)) ||
           !context_disjoint(ctx,sizeof(*ctx),reader,sizeof(*reader)) ||
           (pin && !context_disjoint(pin,sizeof(*pin),reader,sizeof(*reader))))) return status;
        if(reader) transport=reader->exact_overlapped_pin;
        if(transport && (!context_disjoint(out,sizeof(*out),transport,sizeof(*transport)) ||
           !context_disjoint(ctx,sizeof(*ctx),transport,sizeof(*transport)) ||
           !context_disjoint(reader,sizeof(*reader),transport,sizeof(*transport)) ||
           (pin && !context_disjoint(pin,sizeof(*pin),transport,sizeof(*transport))))) return status;
        if(ctx->exact_pin && !context_disjoint(out,sizeof(*out),ctx->exact_pin,sizeof(*pin))) return status;
        if(reader && reader->exact_k_pin &&
           !context_disjoint(out,sizeof(*out),reader->exact_k_pin,sizeof(*pin))) return status;
        if(InterlockedCompareExchange(&ctx->entry_spent,1,0)!=0) return DF_Q04_K_HOLD_R1;
    }
    SecureZeroMemory(out,sizeof(*out));
    if(!ctx || !ctx->authority || !reader || !transport || !pin || ctx->exact_pin!=pin ||
       reader->exact_k_pin!=pin || pin->borrowed_stdout_read!=transport->reader ||
       pin->exclusive_deadline!=transport->exclusive_deadline ||
       !exact32(pin->scope_sha256,transport->scope_sha256)) return status;''')
    s = once(s, 'df_q04_k_verify_capture_origin_r1(pin,DF_Q04_K_ENTRY_R1)',
                'df_q04_k_verify_capture_origin_context_r1(ctx,pin,DF_Q04_K_ENTRY_R1)')
    s = once(s, 'df_q04_k_claim_capture_once_r1(pin,&before)',
                'df_q04_k_claim_capture_once_context_r1(ctx,pin,&before)')
    s = once(s, 'df_q04_k_read_raw_eof_once_r1(pin,raw,DF_Q04_K_LIMIT_R1,&n)',
                'df_q04_k_pr44_read_once_r1(reader,pin,raw,DF_Q04_K_LIMIT_R1,&n)')
    s = once(s, 'df_q04_k_verify_capture_origin_r1(pin,DF_Q04_K_AFTER_R1)',
                'df_q04_k_verify_capture_origin_context_r1(ctx,pin,DF_Q04_K_AFTER_R1)')
    return ('/* Dormant exact K source overlay; no production provider. */\n' + s).encode('ascii')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('usage: build_k_context_overlay.py <frozen-k.c> <new-generated.c>')
    result = generate(Path(sys.argv[1]).read_bytes())
    with Path(sys.argv[2]).open('xb') as f:
        f.write(result)
    print('Q04_K_CONTEXT_OVERLAY sha256='+hashlib.sha256(result).hexdigest())

