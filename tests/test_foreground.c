#include "../native/foreground.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

/* Exercise the native classifier with controlled SystemService responses. */
static int32_t app_id;
static int title_result;
static const char *returned_title;
static int lookups;

int32_t sceSystemServiceGetAppIdOfBigApp(void) { return app_id; }

int sceLncUtilGetAppTitleId(uint32_t app, char *out)
{
    assert(app_id > 0 && app == (uint32_t)app_id);
    lookups++;
    if (returned_title) memcpy(out, returned_title, strlen(returned_title));
    return title_result;
}

int main(void)
{
    const struct {
        int32_t app;
        int result;
        const char *title;
        enum foreground_state expected;
    } cases[] = {
        {12, 0, "CUSA00001", FOREGROUND_TITLE},
        {0, 0, NULL, FOREGROUND_SYSTEM},
        {-1, 0, NULL, FOREGROUND_NONE},
        {-42, 0, NULL, FOREGROUND_UNKNOWN},
        {23, 0, "NPXS20001", FOREGROUND_SYSTEM},
        {23, -1, "CUSA00001", FOREGROUND_UNKNOWN},
        {23, 0, "CUSA001", FOREGROUND_UNKNOWN},
        {23, 0, "CUSA000010", FOREGROUND_UNKNOWN},
        {23, 0, "CUSA0000!", FOREGROUND_UNKNOWN}
    };
    char out[10] = "";
    for (size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); ++i) {
        app_id = cases[i].app;
        title_result = cases[i].result;
        returned_title = cases[i].title;
        lookups = 0;
        strcpy(out, "STALE0001");
        assert(orbisstats_foreground(out) == cases[i].expected);
        assert(lookups == (app_id > 0));
        assert(strcmp(out, cases[i].expected == FOREGROUND_TITLE ? returned_title : "") == 0);
    }
    puts("9 foreground classifier cases passed");
    return 0;
}
