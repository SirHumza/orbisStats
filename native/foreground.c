#include "foreground.h"

#include <stdint.h>
#include <string.h>

/* libSceSystemService interfaces used by orbisRPC's foreground detector. */
extern int32_t sceSystemServiceGetAppIdOfBigApp(void);
extern int sceLncUtilGetAppTitleId(uint32_t app_id, char *title_id);

enum foreground_state orbisstats_foreground(char out[10])
{
    char title[16] = {0};
    out[0] = 0;
    int32_t app = sceSystemServiceGetAppIdOfBigApp();
    if (app == -1) return FOREGROUND_NONE;
    if (app == 0) return FOREGROUND_SYSTEM;
    if (app < 0 || sceLncUtilGetAppTitleId((uint32_t)app, title) != 0)
        return FOREGROUND_UNKNOWN;

    for (unsigned i = 0; i < 9; i++) {
        char c = title[i];
        if ((c < 'A' || c > 'Z') && (c < '0' || c > '9'))
            return FOREGROUND_UNKNOWN;
    }
    if (title[9] != 0) return FOREGROUND_UNKNOWN;
    if (memcmp(title, "NPXS", 4) == 0) return FOREGROUND_SYSTEM;
    memcpy(out, title, 10);
    return FOREGROUND_TITLE;
}
