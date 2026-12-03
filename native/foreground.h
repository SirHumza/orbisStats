#ifndef ORBISSTATS_FOREGROUND_H
#define ORBISSTATS_FOREGROUND_H

enum foreground_state {
    FOREGROUND_UNKNOWN = -1,
    FOREGROUND_NONE = 0,
    FOREGROUND_TITLE = 1,
    FOREGROUND_SYSTEM = 2
};

/* Only FOREGROUND_TITLE fills the nine-character title ID. */
enum foreground_state orbisstats_foreground(char out[10]);

#endif
