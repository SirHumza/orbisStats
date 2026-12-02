#ifndef ORBISSTATS_SAMPLER_H
#define ORBISSTATS_SAMPLER_H

#include <stdbool.h>
#include <stddef.h>
#include "event.h"

/* Hardware binding is deliberately out of scope for this module. Inputs
 * describe observations supplied by an authorized foreground adapter. */
typedef enum { OBS_TITLE, OBS_IDLE, OBS_UNKNOWN, OBS_SUSPENDED, OBS_GUEST } ObsKind;
typedef struct { ObsKind k; uint64_t generation, wall, mono; const char *title; } Observation;
typedef struct {
    uint64_t next_id, id, seq, generation, wall, mono, last_tick;
    char current[NAME], pending[NAME];
    bool paused, idle_pending;
} Sampler;
typedef struct { Event events[2]; uint64_t generations[2]; size_t count; unsigned poll_ms; } SampleBatch;

/* Seed from an allocator which never reuses IDs, even across a reboot. */
Sampler sampler_init(uint64_t first_session_id);
/* Work on a copy. Publish candidate only after its full batch is committed
 * through the sole ledger owner; stop and replay on an ambiguous append. */
bool sampler_step(const Sampler *state, const Observation *obs,
                  Sampler *candidate, SampleBatch *batch);
/* Close a trace after counting only its last witnessed active checkpoint.
 * The end remains unbounded rather than guessing what happened after it. */
bool sampler_finish(const Sampler *state, SampleBatch *batch);
#endif
