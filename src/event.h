#ifndef ORBISSTATS_EVENT_H
#define ORBISSTATS_EVENT_H
#include <stdint.h>
enum { NAME=64 };
typedef enum { START, STOP, SUSPEND, RESUME, CLOCK_JUMP, PRIVATE, TICK, INVALID } Kind;
typedef struct { Kind k; uint64_t id, seq, wall, mono; char title[NAME]; } Event;
#endif
