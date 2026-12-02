#include "sampler.h"
#include <string.h>

enum { FAST_MS=500, ACTIVE_MS=1000, IDLE_MS=2000, TICK_MS=60000 };

Sampler sampler_init(uint64_t first_session_id) {
    return (Sampler){.next_id=first_session_id};
}
static bool valid_title(const char *id) {
    if(!id||!*id||!strcmp(id,"-")) return false;
    for(size_t i=0;id[i];i++) {
        unsigned char c=(unsigned char)id[i];
        if(i>=NAME-1||!((c>='a'&&c<='z')||(c>='A'&&c<='Z')||
           (c>='0'&&c<='9')||c=='.'||c=='_'||c=='-')) return false;
    }
    return true;
}
static bool emit(Sampler *s,SampleBatch *b,Kind k,uint64_t wall,uint64_t mono) {
    if(b->count>=sizeof b->events/sizeof b->events[0]||s->seq==UINT64_MAX||!s->id)
        return false;
    Event e={.k=k,.id=s->id,.seq=++s->seq,.wall=wall,.mono=mono,.title="-"};
    if(k==START) strcpy(e.title,s->current);
    b->generations[b->count]=s->generation; b->events[b->count++]=e;
    if(k==STOP){s->id=s->seq=0;s->current[0]=0;s->paused=false;}
    return true;
}
static bool close_unobserved(Sampler *s,SampleBatch *b) {
    if(!s->id) return true;
    if(!s->paused&&s->mono!=s->last_tick&&!emit(s,b,TICK,s->wall,s->mono)) return false;
    return emit(s,b,STOP,0,0);
}
bool sampler_finish(const Sampler *state,SampleBatch *b) {
    Sampler s=*state;
    *b=(SampleBatch){.poll_ms=IDLE_MS};
    return close_unobserved(&s,b);
}
static bool pause(Sampler *s,SampleBatch *b) {
    if(!s->id||s->paused) return true;
    if(!emit(s,b,SUSPEND,s->wall,s->mono)) return false;
    s->paused=true;return true;
}
static void clear_pending(Sampler *s) {
    s->pending[0]=0;s->idle_pending=false;
}
bool sampler_step(const Sampler *state,const Observation *o,Sampler *next,SampleBatch *b) {
    *next=*state;*b=(SampleBatch){.poll_ms=IDLE_MS};
    if(o->k<OBS_TITLE||o->k>OBS_GUEST) return false;
    bool guest=o->k==OBS_GUEST||!o->generation;
    if(guest||next->generation!=o->generation) {
        /* Boundary timing is not attributable to either user. */
        if(!close_unobserved(next,b)) return false;
        clear_pending(next);
        next->generation=guest?0:o->generation;
        if(guest) return true;
    }
    ObsKind k=o->k;
    if(k==OBS_TITLE&&!valid_title(o->title)) k=OBS_UNKNOWN;
    if(k==OBS_SUSPENDED||k==OBS_UNKNOWN) {
        clear_pending(next);
        b->poll_ms=k==OBS_UNKNOWN?FAST_MS:IDLE_MS;
        return pause(next,b);
    }
    if(k==OBS_IDLE) {
        next->pending[0]=0;
        if(!next->id) {clear_pending(next);return true;}
        if(!next->idle_pending) {
            next->idle_pending=true;b->poll_ms=FAST_MS;return pause(next,b);
        }
        clear_pending(next);return emit(next,b,STOP,o->wall,o->mono);
    }
    b->poll_ms=ACTIVE_MS;
    if(next->id&&!next->paused&&!strcmp(next->current,o->title)) {
        clear_pending(next);
        if(o->mono<next->mono||o->wall<next->wall) {
            if(!emit(next,b,CLOCK_JUMP,o->wall,o->mono)) return false;
            next->last_tick=o->mono;
        } else if(o->mono-next->last_tick>=TICK_MS) {
            if(!emit(next,b,TICK,o->wall,o->mono)) return false;
            next->last_tick=o->mono;
        }
        next->wall=o->wall;next->mono=o->mono;
        return true;
    }
    if(strcmp(next->pending,o->title)) {
        next->idle_pending=false;
        strcpy(next->pending,o->title);
        b->poll_ms=FAST_MS;return pause(next,b);
    }
    clear_pending(next);
    if(next->id&&!strcmp(next->current,o->title)) {
        if(!emit(next,b,RESUME,o->wall,o->mono)) return false;
        next->paused=false;
    } else {
        if(next->id&&!emit(next,b,STOP,o->wall,o->mono)) return false;
        if(!next->next_id||next->next_id==UINT64_MAX) return false;
        next->id=next->next_id++;
        strcpy(next->current,o->title);
        if(!emit(next,b,START,o->wall,o->mono)) return false;
    }
    next->wall=o->wall;next->mono=o->mono;next->last_tick=o->mono;
    return true;
}
