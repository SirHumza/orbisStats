#include "foreground.h"

#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

extern int32_t sceUserServiceInitialize(void *params);
extern int32_t sceUserServiceGetForegroundUser(int32_t *user_id);
extern unsigned long long sceKernelGetProcessTime(void);

#define ROOT_DIR "/data/orbisStats"
#define USERS_DIR ROOT_DIR "/users"
#define ALLOWED_USER_PATH ROOT_DIR "/allowed-user-id"
#define CHECKPOINT_US 60000000ULL
#define MAX_POLL_GAP_US 15000000ULL
#define WALL_MIN 1577836800LL
#define WALL_MAX 4102444800LL

#ifndef O_NOFOLLOW
#error "orbisStats requires O_NOFOLLOW for local ledger/config files"
#endif

struct sample {
    int valid;
    int32_t user_id;
    enum foreground_state foreground;
    char title_id[10];
    char context_title[10];
    int64_t wall;
    uint64_t mono_us;
};

struct run {
    int open;
    int32_t user_id;
    char title_id[10];
    int64_t wall_start;
    uint64_t mono_start_us;
};

static int ledger_fd = -1;
static int32_t allowed_user;

static int append_gap(int64_t wall_at);

static int repair_torn_tail(int fd)
{
    struct stat st;
    if (fstat(fd, &st) != 0 || st.st_size < 0) return -1;
    off_t size = st.st_size;
    if (size == 0) return 0;
    char last;
    if (pread(fd, &last, 1, size - 1) != 1) return -1;
    if (last == '\n') return 0;
    off_t cursor = size;
    off_t floor = size > 4096 ? size - 4096 : 0;
    off_t truncate_at = -1;
    char block[256];
    while (cursor > floor && truncate_at < 0) {
        off_t begin = cursor - floor > (off_t)sizeof(block)
                          ? cursor - (off_t)sizeof(block) : floor;
        size_t want = (size_t)(cursor - begin);
        ssize_t got = pread(fd, block, want, begin);
        if (got != (ssize_t)want) return -1;
        for (ssize_t i = got - 1; i >= 0; i--) {
            if (block[i] == '\n') {
                truncate_at = begin + i + 1;
                break;
            }
        }
        cursor = begin;
    }
    if (truncate_at < 0 && floor > 0) return -1;
    if (truncate_at < 0) truncate_at = 0;
    return ftruncate(fd, truncate_at) != 0 || fsync(fd) != 0 ? -1 : 0;
}

static int ensure_directory(const char *path)
{
    struct stat st;
    if (mkdir(path, 0700) != 0 && errno != EEXIST) return -1;
    if (lstat(path, &st) != 0 || !S_ISDIR(st.st_mode) ||
        st.st_uid != geteuid() || (st.st_mode & 077) != 0) return -1;
    return 0;
}

static int parse_allowed_user_id(const char *text, int32_t *out)
{
    char *end = NULL;
    errno = 0;
    long value = strtol(text, &end, 10);
    if (errno || end == text || value < 0 || value > INT32_MAX) return -1;
    while (*end == '\n' || *end == '\r' || *end == ' ' || *end == '\t') end++;
    if (*end) return -1;
    *out = (int32_t)value;
    return 0;
}

static int read_allowed_user(int32_t *out)
{
    int fd = open(ALLOWED_USER_PATH, O_RDONLY | O_NOFOLLOW);
    if (fd < 0) return -1;
    struct stat st;
    if (fstat(fd, &st) != 0 || !S_ISREG(st.st_mode) || st.st_uid != geteuid() ||
        (st.st_mode & 077) != 0) {
        close(fd);
        return -1;
    }
    char text[64];
    ssize_t n = read(fd, text, sizeof(text) - 1);
    char extra;
    ssize_t trailing = read(fd, &extra, 1);
    close(fd);
    if (n <= 0 || trailing != 0) return -1;
    text[n] = 0;
    return parse_allowed_user_id(text, out);
}

static int open_ledger(int32_t user_id)
{
    char user_dir[128];
    char path[192];
    struct stat st;
    if (ensure_directory(ROOT_DIR) || ensure_directory(USERS_DIR)) return -1;
    int n = snprintf(user_dir, sizeof(user_dir), USERS_DIR "/%d", user_id);
    if (n < 0 || (size_t)n >= sizeof(user_dir) || ensure_directory(user_dir)) return -1;
    n = snprintf(path, sizeof(path), "%s/sessions.jsonl", user_dir);
    if (n < 0 || (size_t)n >= sizeof(path)) return -1;
    ledger_fd = open(path, O_RDWR | O_APPEND | O_CREAT | O_NOFOLLOW, 0600);
    if (ledger_fd < 0 || fstat(ledger_fd, &st) != 0 || !S_ISREG(st.st_mode) ||
        st.st_uid != geteuid() || (st.st_mode & 077) != 0 ||
        flock(ledger_fd, LOCK_EX | LOCK_NB) != 0) return -1;
    /* A crash can leave only the final JSONL line torn. Remove that
     * uncommitted tail before appending so records cannot concatenate. */
    if (repair_torn_tail(ledger_fd) != 0 || fstat(ledger_fd, &st) != 0) return -1;
    if (st.st_size > 0) return append_gap((int64_t)time(NULL));
    return 0;
}

static int append_line(const char *line)
{
    size_t left = strlen(line);
    const char *cursor = line;
    while (left) {
        ssize_t written = write(ledger_fd, cursor, left);
        if (written < 0 && errno == EINTR) continue;
        if (written <= 0) return -1;
        cursor += written;
        left -= (size_t)written;
    }
    return fsync(ledger_fd);
}

static int append_gap(int64_t wall_at)
{
    char line[128];
    int n = snprintf(line, sizeof(line), "{\"state\":\"gap\",\"wall_at\":%lld}\n",
                     (long long)wall_at);
    if (n < 0 || (size_t)n >= sizeof(line)) return -1;
    return append_line(line);
}

static int append_interval(const char *state, const char *title_id,
                           const struct sample *start, const struct sample *end)
{
    char line[256];
    uint64_t mono_delta = end->mono_us >= start->mono_us
                              ? end->mono_us - start->mono_us : 0;
    int n;
    if (!title_id || !title_id[0]) return append_gap(end->wall);
    n = snprintf(line, sizeof(line),
                 "{\"state\":\"%s\",\"title_id\":\"%s\",\"wall_start\":%lld,\"wall_end\":%lld,\"mono_delta_us\":%llu}\n",
                 state, title_id, (long long)start->wall, (long long)end->wall,
                 (unsigned long long)mono_delta);
    if (n < 0 || (size_t)n >= sizeof(line)) return -1;
    return append_line(line);
}

static struct sample take_sample(void)
{
    struct sample result;
    int32_t before = -1, after = -1;
    memset(&result, 0, sizeof(result));
    result.wall = (int64_t)time(NULL);
    result.mono_us = sceKernelGetProcessTime();
    if (sceUserServiceGetForegroundUser(&before) != 0) return result;
    result.foreground = orbisstats_foreground(result.title_id);
    if (sceUserServiceGetForegroundUser(&after) != 0 || before != after || before != allowed_user)
        return result;
    result.valid = 1;
    result.user_id = before;
    if (result.foreground == FOREGROUND_TITLE)
        memcpy(result.context_title, result.title_id, sizeof(result.context_title));
    return result;
}

static void start_run(struct run *run, const struct sample *sample)
{
    run->open = 1;
    run->user_id = sample->user_id;
    memcpy(run->title_id, sample->title_id, sizeof(run->title_id));
    run->wall_start = sample->wall;
    run->mono_start_us = sample->mono_us;
}

static int commit_run(struct run *run, const struct sample *end)
{
    if (!run->open) return 0;
    struct sample start;
    memset(&start, 0, sizeof(start));
    start.user_id = run->user_id;
    start.wall = run->wall_start;
    start.mono_us = run->mono_start_us;
    run->open = 0;
    if (end->mono_us == start.mono_us && end->wall == start.wall) return 0;
    if (end->mono_us < start.mono_us) return append_gap(end->wall);
    if (end->mono_us == start.mono_us) return append_interval("unknown", run->title_id, &start, end);
    int64_t wall_delta = end->wall - start.wall;
    int64_t mono_seconds = (int64_t)((end->mono_us - start.mono_us) / 1000000ULL);
    if (start.wall < WALL_MIN || end->wall > WALL_MAX || wall_delta <= 0 ||
        wall_delta > 120 || llabs(wall_delta - mono_seconds) > 2)
        return append_gap(end->wall);
    return append_interval("active", run->title_id, &start, end);
}

static int sample_link_trusted(const struct sample *a, const struct sample *b)
{
    if (b->mono_us <= a->mono_us || b->wall <= a->wall) return 0;
    uint64_t elapsed = b->mono_us - a->mono_us;
    if (elapsed > MAX_POLL_GAP_US) return 0;
    int64_t wall = b->wall - a->wall;
    int64_t mono = (int64_t)(elapsed / 1000000ULL);
    return llabs(wall - mono) <= 2;
}

static int process_sample(struct run *run, struct sample *previous,
                          int *have_previous, const struct sample *current)
{
    if (!current->valid) {
        if (*have_previous && run->open && commit_run(run, previous) != 0) return -1;
        if (*have_previous && append_gap(current->wall) != 0) return -1;
        *have_previous = 0;
        return 0;
    }
    if (!*have_previous || previous->user_id != current->user_id) {
        if (*have_previous && run->open && commit_run(run, previous) != 0) return -1;
        if (*have_previous && append_gap(current->wall) != 0) return -1;
        run->open = 0;
        if (current->foreground == FOREGROUND_TITLE) start_run(run, current);
        *previous = *current;
        *have_previous = 1;
        return 0;
    }

    int same_title = previous->foreground == FOREGROUND_TITLE &&
                     current->foreground == FOREGROUND_TITLE &&
                     strcmp(previous->title_id, current->title_id) == 0;
    if (same_title && sample_link_trusted(previous, current)) {
        if (!run->open) start_run(run, previous);
        if (current->mono_us - run->mono_start_us >= CHECKPOINT_US) {
            if (commit_run(run, current) != 0) return -1;
            start_run(run, current);
        }
        *previous = *current;
        return 0;
    }

    if (run->open && commit_run(run, previous) != 0) return -1;
    const char *context = previous->foreground == FOREGROUND_TITLE
                              ? previous->title_id : previous->context_title;
    if (current->wall != previous->wall || current->mono_us != previous->mono_us) {
        if (context[0]) {
            if (sample_link_trusted(previous, current)) {
                if (append_interval("unknown", context, previous, current) != 0) return -1;
            } else if (append_gap(current->wall) != 0) {
                return -1;
            }
        } else if (append_gap(current->wall) != 0) {
            return -1;
        }
    }
    struct sample next = *current;
    if (current->foreground == FOREGROUND_SYSTEM || current->foreground == FOREGROUND_UNKNOWN)
        memcpy(next.context_title, context, sizeof(next.context_title));
    if (current->foreground == FOREGROUND_NONE) next.context_title[0] = 0;
    if (next.foreground == FOREGROUND_TITLE) start_run(run, &next);
    *previous = next;
    return 0;
}

static void sleep_ms(long milliseconds)
{
    struct timespec delay = {milliseconds / 1000, (milliseconds % 1000) * 1000000L};
    while (nanosleep(&delay, &delay) != 0 && errno == EINTR) {}
}

int main(void)
{
    umask(077);
    if (ensure_directory(ROOT_DIR) != 0 || read_allowed_user(&allowed_user) != 0) {
        fprintf(stderr, "orbisStats: no valid allowed-user-id; recording disabled\n");
        return 1;
    }
    if (sceUserServiceInitialize(NULL) != 0) {
        fprintf(stderr, "orbisStats: UserService unavailable; recording disabled\n");
        return 1;
    }
    if (open_ledger(allowed_user) != 0) {
        fprintf(stderr, "orbisStats: cannot open profile ledger; recording disabled\n");
        return 1;
    }

    struct run run;
    struct sample previous;
    int have_previous = 0;
    memset(&run, 0, sizeof(run));
    memset(&previous, 0, sizeof(previous));
    for (;;) {
        struct sample current = take_sample();
        if (process_sample(&run, &previous, &have_previous, &current) != 0) {
            fprintf(stderr, "orbisStats: ledger write failed; stopping recorder\n");
            close(ledger_fd);
            return 1;
        }
        sleep_ms(current.valid && current.foreground == FOREGROUND_TITLE ? 1000 : 5000);
    }
}
