#include "registration_wire_view.h"
#include <assert.h>
#include <stdio.h>

static void cleared(struct nc05_registration_wire_view *v)
{
    assert(!v->profile && !v->schedule && !v->release && !v->host_epoch &&
           !v->attempt && !v->generation && !v->observer && !v->fixture &&
           !v->rights && !v->signature);
}

int main(void)
{
    unsigned char raw[481] = {'N','C','0','5','R','E','G','1',1,0,0,0,1,0,0,0};
    struct nc05_registration_wire_view v;
    assert(nc05_registration_wire_view_r1(raw,480,&v));
    assert(v.profile==raw+128 && v.schedule==raw+160 && v.release==raw+192);
    assert(v.host_epoch==raw+224 && v.attempt==raw+256 && v.generation==raw+288);
    assert(v.observer==raw+320 && v.fixture==raw+352 && v.rights==raw+384 && v.signature==raw+416);
    assert(!nc05_registration_wire_view_r1(raw,479,&v)); cleared(&v);
    assert(!nc05_registration_wire_view_r1(raw,481,&v)); cleared(&v);
    assert(!nc05_registration_wire_view_r1(NULL,480,&v)); cleared(&v);
    assert(!nc05_registration_wire_view_r1(raw,480,NULL));
    for(size_t i=0;i<16;++i) {
        assert(nc05_registration_wire_view_r1(raw,480,&v));
        raw[i]^=1;
        assert(!nc05_registration_wire_view_r1(raw,480,&v)); cleared(&v);
        raw[i]^=1;
    }
    puts("21 standalone contract cases, no authorization");
    return 0;
}
