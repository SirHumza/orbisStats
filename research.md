# orbisStats — research notes

Status: one real dataset observed, no hardware timing measurements. Tags:
`[fact]`, `[evidence]`, `[open]`, `[risk]`.

## 1. Observed baseline on the reference console
- `[evidence]` GoldHEN play stats hold 57 records. Launch leaders: Spider-Man 101,
  Tekken 7 97, Goat Simulator 27.
- `[evidence]` Reported time leaders: GTA: San Andreas DE 55h23, Goat Simulator
  52h51, God of War III 44h34.
- `[evidence]` Time counters have anomalies; treat the numbers as rough.
- `[evidence]` The device's Storage screen showed 861.4 GB usable, 228.7 GB free.
  The app-DB visible-title sum was 584.43 GiB, which does not reconcile with used
  space — a reminder that derived aggregates on this platform are untrustworthy.
- `[fact]` `/data/pkg` was empty on the reference console and `plugins.ini` held
  only `[default]`, so any tool must handle a near-empty install without special
  cases.

Interpretation: launch counts may be plausible while durations drift, or vice
versa. Without per-session raw data, the two cannot be reconciled. That is the gap
orbisStats fills: keep raw sessions so any aggregate can be recomputed.

## 2. Where the counters likely go wrong
- `[open]` Whether GoldHEN increments duration on a timer, on transition, or on
  process exit. Each produces a different failure mode on hard power loss.
- `[open]` Whether suspend/resume contributes wall time to the counter.
- `[risk]` orbisRPC's own notes flag "no suspend/resume notification handling
  (unverified on hardware)". The same blind spot will hit a stats sampler: a
  suspend that is not observed looks like a long active session.
- Mitigation: represent the unwitnessed interval as unknown. Do not infer.

## 3. Clock and time sources
- `[open]` Which monotonic clock is available in daemon world and whether it is
  preserved across suspend.
- `[risk]` No RTC after cold boot means no trustworthy wall clock until network
  time sync. orbisRPC's daemon has a timesync path; reuse the same source rather
  than adding a second one.
- Decision: store both a monotonic delta and a wall-clock anchor when available.
  Aggregate from monotonic deltas; use wall clock only to place sessions on a
  calendar.

## 4. Storage choice
- `[fact]` orbisRPC vendors the sqlite amalgamation and needs a test-only VFS shim
  because stock `xFullPathname` can fail with silent-CANTOPEN on some CI runners.
  That shim is a real cost paid once already.
- `[open]` Whether flat append + periodic snapshot is enough. It probably is:
  records are small, writes are transition-only, and recovery is a replay.
- `[risk]` A per-retry write pattern would wear storage and complicate atomicity.
  Write only on transition, plus a coarse checkpoint whose recovery gap is exposed
  in the UI.

## 5. Identity
- `[fact]` orbisRPC 2.0 defines the console user as a generation in a single-owner
  reactor, and treats an unknown user as a strict guest that records nothing.
- `[risk]` Shared consoles: history belongs to a profile. Exporting one profile's
  history while another is logged in must be blocked, not merely discouraged.
- `[open]` Whether per-user storage should be a separate file per profile or a
  column. Separate files make deletion and permission reasoning simpler.

## 6. Export
- `[risk]` A static HTML dashboard is the most likely place to leak a private
  title, because templates invite accidental field inclusion. Generate from an
  allowlisted view model and diff the rendered output against the allowlist in a
  test.
- `[fact]` Offline HTML with no external assets is achievable with inlined CSS and
  no scripts; charts must be drawn as SVG generated at export time.

## 7. Scope note for PlayStation Wrapped

The evidence above contains aggregate per-title counts and rough lifetime
counters, but no raw per-session dates. This supports a lifetime recap in the
first milestone. Later period/year recaps can use dated local sessions or
verified GoldHEN snapshot deltas with explicit coverage; aggregate lifetime rows
cannot be assigned invented dates. The reference-console leader values are
historical evidence only and must not be presented as another user's recap or
used to synthesize its missing 55 rows. A native adapter requires verification
of GoldHEN’s actual format and units. See the [canonical plan](plan.md).


## 8. Native GoldHEN adapter evidence

The [official GoldHEN repository](https://github.com/GoldHEN/GoldHEN) lists
features but does not publish a play-stats file schema or units in its README.
Its README states that project source code is private. Without raw reference
records or a documented export, a direct adapter cannot be verified; normalized
JSON remains an explicit interchange input. No console was accessed for this
implementation.

## 9. Archived GoldHEN INI evidence

A read-only local archive contains per-title INI files with one
`[GoldHEN Game Stats]` section and `Time_Played` / `Game_Starts` decimal
counters. The adjacent backup README identifies the directory as GoldHEN
per-title playtime stats; an adjacent audit report labels one `Time_Played`
observation in seconds. That is local operator evidence, not an official GoldHEN
unit specification, so orbisStats preserves raw values by default and requires
an explicit operator override before converting them to time. One archived
file has an empty title ID (`.ini`); it is excluded from title totals and noted
as missing coverage. Raw personal rows and totals are intentionally not stored
in this repository.

The native PS4 foreground sampler reuses the direct SystemService API pattern
from orbisRPC. UserService is linked only to read the foreground user and gate
each sample against a local allowlist; it fails closed. No personal profile ID
is rendered or committed.
