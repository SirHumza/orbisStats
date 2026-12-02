/*
 * Compile-only: type-check a small subset of public OpenOrbis declarations.
 * This is not a sampler or a runnable PS4 payload. The functions below have
 * no userland harness: neither the return values nor availability were tested.
 */
#include <orbis/SystemService.h>
#include <orbis/UserService.h>

typedef int32_t (*foreground_user_fn)(int32_t *);
typedef int32_t (*big_app_id_fn)(void);

_Static_assert(_Generic(&sceUserServiceGetForegroundUser,
                        foreground_user_fn: 1, default: 0),
               "unexpected foreground user declaration");
_Static_assert(_Generic(&sceSystemServiceGetAppIdOfBigApp,
                        big_app_id_fn: 1, default: 0),
               "unexpected big app ID declaration");

/* Keep strongly typed references so llvm-nm can verify the exact dependency
 * boundary without linking or invoking platform code. */
foreground_user_fn const orbisstats_foreground_user_ref = sceUserServiceGetForegroundUser;
big_app_id_fn const orbisstats_big_app_id_ref = sceSystemServiceGetAppIdOfBigApp;
