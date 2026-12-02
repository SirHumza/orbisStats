# Prior art and decisions

The precedents below informed product and verification choices only. No upstream
source or binaries were copied.

| Primary source | Architecture and intent | What we adopted as an idea | What does not transfer / licensing |
| --- | --- | --- | --- |
| [orbisRPC daemon at c04c587](https://github.com/SirHumza/orbisRPC/blob/c04c5874631d94a939d92d591a4aa1881c48ea63/orbisrpc/daemon.c#L327-L347) | PS4 daemon writes a rotating completed-session log of title ID, display name and elapsed seconds; its rich presence timer solves a separate live display problem. | Single append owner, title transitions, and isolation from a malformed history file. | That log lacks a stable session/sequence key, privacy namespace, and uncertainty encoding. Keep it as legacy data and do not duplicate authoritative writes. The project [describes its license as undecided](https://github.com/SirHumza/orbisRPC/blob/c04c5874631d94a939d92d591a4aa1881c48ea63/AGENTS.md); ideas only. |
| [GoldHEN PS4](https://github.com/GoldHEN/GoldHEN) and its [release notes](https://github.com/GoldHEN/GoldHEN/releases) | The target homebrew runtime. Its play statistics are a candidate legacy input; the existing repo research reports 57 rows on a reference console. | Add a separate, read-only import namespace once the source format is confirmed. Never call imported counters observed time. | The source is not published by the current maintainers, so the counter algorithm and suspension semantics are not auditable from the public repo. No code reuse or interpretation of unknown columns. |
| [PlayTime PS5](https://github.com/ghost1372/PlayTime) | PS5 ELF serves a playtime web UI from system application database counters; edits existing per-user data after backing up the database. | Stable title IDs and a distinction between profile activities. | No database editing, network listener, or PS5 SDK in orbisStats. MIT repo; no files reused. |
| [Spotless PS5](https://github.com/abhi245y/spotless) | PS5 native Spotify integration, not analytics. The documented workflow verifies artifact versions/hashes, preserves the original state and has a restoration artifact. | Versioned formats and repeatable recovery evidence matter before release. | Its app-cache and platform assumptions do not inform PS4 play sampling. GPL-3.0; ideas only. |

## Ownership

orbisStats owns its versioned observed ledger. orbisRPC's currently shipped
presence timer and legacy rotating log are unchanged. No producer inserts directly
into the orbisStats ledger other than its owner. A future adapter may pass a
versioned foreground observation to that owner, or offer a user-approved read-only
legacy import with origin labels. Neither is implemented or used by the host CLI.
