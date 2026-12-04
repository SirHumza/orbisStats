#define main orbisstats_payload_main
#include "../native/sampler.c"
#undef main

#include <assert.h>

static int32_t mock_users[2];
static unsigned mock_user_read;
static int32_t mock_app_id;
static const char *mock_title;

int32_t sceUserServiceInitialize(void *params) { (void)params; return 0; }
int32_t sceUserServiceGetForegroundUser(int32_t *user_id)
{
    *user_id = mock_users[mock_user_read < 2 ? mock_user_read++ : 1];
    return 0;
}
unsigned long long sceKernelGetProcessTime(void) { return 0; }
int32_t sceSystemServiceGetAppIdOfBigApp(void) { return mock_app_id; }
int sceLncUtilGetAppTitleId(uint32_t app_id, char *out)
{
    assert(app_id == (uint32_t)mock_app_id);
    memcpy(out, mock_title, strlen(mock_title));
    return 0;
}

static struct sample observation(int valid, int32_t user, enum foreground_state foreground,
                                const char *title, int64_t wall, uint64_t mono)
{
    struct sample result;
    memset(&result, 0, sizeof(result));
    result.valid = valid;
    result.user_id = user;
    result.foreground = foreground;
    if (title) {
        memcpy(result.title_id, title, strlen(title) + 1);
        if (foreground == FOREGROUND_TITLE)
            memcpy(result.context_title, title, strlen(title) + 1);
    }
    result.wall = wall;
    result.mono_us = mono;
    return result;
}

static void feed(struct run *run, struct sample *previous, int *have_previous,
                 struct sample current)
{
    assert(process_sample(run, previous, have_previous, &current) == 0);
}

static void test_tail_repair(void)
{
    char path[] = "/tmp/orbisstats-tail-XXXXXX";
    int fd = mkstemp(path);
    assert(fd >= 0);
    const char contents[] = "{\"state\":\"active\"}\n{\"state\":\"unknown\"";
    assert(write(fd, contents, sizeof(contents) - 1) == (ssize_t)(sizeof(contents) - 1));
    assert(repair_torn_tail(fd) == 0);
    char result[64] = {0};
    assert(pread(fd, result, sizeof(result) - 1, 0) == (ssize_t)strlen("{\"state\":\"active\"}\n"));
    assert(strcmp(result, "{\"state\":\"active\"}\n") == 0);
    assert(repair_torn_tail(fd) == 0); /* Reopening must not discard committed history. */
    struct stat st;
    assert(fstat(fd, &st) == 0 && st.st_size == (off_t)strlen("{\"state\":\"active\"}\n"));
    close(fd);
    unlink(path);

    strcpy(path, "/tmp/orbisstats-tail-XXXXXX");
    fd = mkstemp(path);
    assert(fd >= 0);
    char overlong[4100];
    memset(overlong, 'x', sizeof(overlong));
    assert(write(fd, overlong, sizeof(overlong)) == (ssize_t)sizeof(overlong));
    assert(repair_torn_tail(fd) == -1); /* bounded scan fails closed */
    close(fd);
    unlink(path);
}

static void test_stable_approved_user_sampling(void)
{
    allowed_user = 7;
    mock_app_id = 42;
    mock_title = "CUSA00007";
    mock_users[0] = 7;
    mock_users[1] = 7;
    mock_user_read = 0;
    struct sample result = take_sample();
    assert(result.valid && result.user_id == 7);
    assert(result.foreground == FOREGROUND_TITLE);
    assert(strcmp(result.title_id, mock_title) == 0);

    mock_users[0] = 7;
    mock_users[1] = 9;
    mock_user_read = 0;
    result = take_sample();
    assert(!result.valid); /* A profile switch during the sample fails closed. */

    mock_users[0] = 9;
    mock_users[1] = 9;
    mock_user_read = 0;
    result = take_sample();
    assert(!result.valid); /* A different foreground user is never recorded. */
}

static void test_allowlist_profile_id_validation(void)
{
    int32_t user_id = -1;
    assert(parse_allowed_user_id("7\n", &user_id) == 0 && user_id == 7);
    assert(parse_allowed_user_id("0", &user_id) == 0 && user_id == 0);
    assert(parse_allowed_user_id("-1", &user_id) == -1);
    assert(parse_allowed_user_id("2147483648", &user_id) == -1);
    assert(parse_allowed_user_id("7 trailing", &user_id) == -1);
}

int main(int argc, char **argv)
{
    assert(argc == 2);
    test_stable_approved_user_sampling();
    test_allowlist_profile_id_validation();
    test_tail_repair();
    ledger_fd = open(argv[1], O_WRONLY | O_CREAT | O_TRUNC, 0600);
    assert(ledger_fd >= 0);
    struct run run = {0};
    struct sample previous = {0};
    int have_previous = 0;
    const int64_t base = 1767225600;
    const uint64_t mono = 1000000;

    /* Checkpoint emits once; rest/system time stays unknown; invalid profile
       observation closes the old profile and cannot attribute the new one. */
    feed(&run, &previous, &have_previous, observation(1, 7, FOREGROUND_TITLE, "CUSA00001", base, mono));
    for (int step = 1; step <= 12; ++step)
        feed(&run, &previous, &have_previous, observation(1, 7, FOREGROUND_TITLE, "CUSA00001",
             base + step * 5, mono + (uint64_t)step * 5000000));
    feed(&run, &previous, &have_previous, observation(1, 7, FOREGROUND_TITLE, "CUSA00001", base + 65, mono + 65000000));
    feed(&run, &previous, &have_previous, observation(1, 7, FOREGROUND_SYSTEM, "", base + 70, mono + 70000000));
    feed(&run, &previous, &have_previous, observation(1, 7, FOREGROUND_TITLE, "CUSA00001", base + 75, mono + 75000000));
    feed(&run, &previous, &have_previous, observation(0, 9, FOREGROUND_TITLE, "CUSA00002", base + 80, mono + 80000000));
    feed(&run, &previous, &have_previous, observation(1, 7, FOREGROUND_TITLE, "CUSA00002", base + 85, mono + 85000000));
    feed(&run, &previous, &have_previous, observation(1, 7, FOREGROUND_TITLE, "CUSA00002", base + 90, mono + 90000000));
    feed(&run, &previous, &have_previous, observation(0, 9, FOREGROUND_TITLE, "CUSA00002", base + 95, mono + 95000000));

    /* Simulate a process restart: no interval crosses the unobserved gap. */
    assert(append_gap(base + 100) == 0);
    memset(&run, 0, sizeof(run));
    have_previous = 0;
    feed(&run, &previous, &have_previous, observation(1, 7, FOREGROUND_TITLE, "CUSA00003", base + 100, mono + 100000000));
    feed(&run, &previous, &have_previous, observation(1, 7, FOREGROUND_TITLE, "CUSA00003", base + 110, mono + 110000000));
    feed(&run, &previous, &have_previous, observation(1, 7, FOREGROUND_TITLE, "CUSA00003", base + 105, mono + 115000000));
    feed(&run, &previous, &have_previous, observation(0, 7, FOREGROUND_NONE, "", base + 110, mono + 120000000));

    /* A long monotonic gap suspends trust; resumed sampling starts a new run. */
    feed(&run, &previous, &have_previous, observation(1, 7, FOREGROUND_TITLE, "CUSA00004", base + 130, mono + 130000000));
    feed(&run, &previous, &have_previous, observation(1, 7, FOREGROUND_TITLE, "CUSA00004", base + 150, mono + 150000000));
    feed(&run, &previous, &have_previous, observation(1, 7, FOREGROUND_TITLE, "CUSA00004", base + 155, mono + 155000000));
    feed(&run, &previous, &have_previous, observation(0, 7, FOREGROUND_NONE, "", base + 160, mono + 160000000));
    assert(close(ledger_fd) == 0);

    FILE *stream = fopen(argv[1], "rb");
    assert(stream);
    char line[512];
    unsigned active = 0, unknown = 0, gaps = 0;
    unsigned long long active_us = 0;
    while (fgets(line, sizeof(line), stream)) {
        if (strstr(line, "\"state\":\"active\"")) {
            active++;
            char *field = strstr(line, "\"mono_delta_us\":");
            assert(field);
            active_us += strtoull(field + strlen("\"mono_delta_us\":"), NULL, 10);
        } else if (strstr(line, "\"state\":\"unknown\"")) unknown++;
        else if (strstr(line, "\"state\":\"gap\"")) gaps++;
        assert(!strstr(line, "\"user_id\""));
    }
    fclose(stream);
    assert(active == 5 && active_us == 85000000ULL);
    assert(unknown == 2 && gaps >= 3);
    printf("sampler transitions passed: active=%u (%lluus), unknown=%u, gaps=%u\n",
           active, active_us, unknown, gaps);
    return 0;
}
