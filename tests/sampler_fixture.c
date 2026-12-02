#include "sampler.h"
#include <assert.h>
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

static void step(Sampler *s, ObsKind kind, uint64_t generation, uint64_t mono,
                 const char *title, unsigned poll, size_t count, bool print) {
    static const char *const names[]={"START","STOP","SUSPEND","RESUME","CLOCK_JUMP","PRIVATE","TICK"};
    const Observation o={kind,generation,mono+99000,mono,title};
    Sampler next;
    SampleBatch b;
    assert(sampler_step(s,&o,&next,&b));
    assert(b.count==count&&b.poll_ms==poll);
    for(size_t i=0;i<b.count;i++){
        const Event *e=&b.events[i];
        assert(b.generations[i]);
        if(print){
            assert(b.generations[i]==1);
            printf("%s %"PRIu64" %"PRIu64" %"PRIu64" %"PRIu64" %s\n",
                   names[e->k],e->id,e->seq,e->wall,e->mono,e->title);
        }
    }
    *s=next;
}

int main(void) {
    Sampler s=sampler_init(1);
    step(&s,OBS_TITLE,1,1000,"CUSA-SAMPLED",500,0,true);
    step(&s,OBS_TITLE,1,1500,"CUSA-SAMPLED",1000,1,true);
    step(&s,OBS_TITLE,1,2500,"CUSA-SAMPLED",1000,0,true);
    step(&s,OBS_TITLE,1,3500,"CUSA-DEBOUNCED",500,1,true);
    step(&s,OBS_TITLE,1,4000,"CUSA-SAMPLED",500,0,true);
    step(&s,OBS_TITLE,1,4500,"CUSA-SAMPLED",1000,1,true);
    step(&s,OBS_UNKNOWN,1,5000,NULL,500,1,true);
    step(&s,OBS_TITLE,1,5500,"invalid<id>",500,0,true);
    step(&s,OBS_TITLE,1,6000,"CUSA-SAMPLED",500,0,true);
    step(&s,OBS_TITLE,1,6500,"CUSA-SAMPLED",1000,1,true);
    step(&s,OBS_SUSPENDED,1,7000,NULL,2000,1,true);
    step(&s,OBS_TITLE,1,12000,"CUSA-SAMPLED",500,0,true);
    step(&s,OBS_TITLE,1,12500,"CUSA-SAMPLED",1000,1,true);
    step(&s,OBS_TITLE,1,73500,"CUSA-SAMPLED",1000,1,true);
    step(&s,OBS_TITLE,1,74500,"CUSA-SWITCHED",500,1,true);
    step(&s,OBS_TITLE,1,75000,"CUSA-SWITCHED",1000,2,true);
    step(&s,OBS_GUEST,0,76000,"CUSA-GUEST",2000,1,true);
    step(&s,OBS_TITLE,0,78000,"CUSA-GUEST",2000,0,true);
    assert(s.id==0&&s.generation==0);

    s=sampler_init(91);
    step(&s,OBS_TITLE,42,1000,"CUSA-ONE",500,0,false);
    step(&s,OBS_TITLE,42,1500,"CUSA-ONE",1000,1,false);
    const Observation changed={OBS_TITLE,43,102000,3000,"CUSA-TWO"};
    Sampler next;
    SampleBatch b;
    assert(sampler_step(&s,&changed,&next,&b));
    assert(b.count==1&&b.generations[0]==42&&b.events[0].k==STOP);
    assert(b.events[0].wall==0&&b.events[0].mono==0);
    assert(next.generation==43&&next.id==0&&s.id==91);
    s=next;
    step(&s,OBS_TITLE,43,3500,"CUSA-TWO",1000,1,false);
    step(&s,OBS_IDLE,43,4000,NULL,500,1,false);
    step(&s,OBS_IDLE,43,4500,NULL,2000,1,false);
    assert(s.id==0);

    s=sampler_init(99);
    step(&s,OBS_TITLE,42,1000,"CUSA-CLOCK",500,0,false);
    step(&s,OBS_TITLE,42,1500,"CUSA-CLOCK",1000,1,false);
    const Observation jump={OBS_TITLE,42,200,1700,"CUSA-CLOCK"};
    assert(sampler_step(&s,&jump,&next,&b));
    assert(b.count==1&&b.events[0].k==CLOCK_JUMP&&b.events[0].id==99);
    assert(next.last_tick==1700&&next.wall==200);
}
