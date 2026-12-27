# Core and GUI versions

The GUI is a translator for the CLI. A GUI pack has its own name and version;
its version need not match the core release. The bundled GUI remains the default
for 1.0.0 alpha. `webui --gui PATH` selects a different pack.

`discprobe/version.py` owns the core release string (currently unchanged).
At release `tools/release.py --version` writes the four-part public version into the frozen copy,
e.g. `1.0.0.0-alpha`; pip normalizes that to `1.0.0.0a0`. API_VERSION below is a separate number.
`discprobe/api.py` owns API_VERSION, capabilities and supported older majors.
`GET /api/version` and `disc-probe version --json` return the same payload.
No git checkout is needed.

API 1.2 adds the optional `geo-coverage` capability. The `geo_point` job event carries
`rung` (one-based), `lba`, `radius_mm`, `residual_deg`, and `sigma_deg`. A calibration
job accepts `args.resume` with a local geometry result path to read missing radii.
Geometry job measurements can include `missing_mm` and `can_resume`. Catalogue
rows can include `measured_intervals_mm`. Older readers can still use `measured_mm`.

An additive change raises MINOR. Give new feature groups a capability name.
Old GUIs ignore unknown capabilities. GUIs hide entry points whose optional
capabilities are absent. A missing required capability stops GUI startup.

A breaking change raises MAJOR. Removing or renaming a route, request field,
capability or response field, making an optional input required, changing field
types, units, meaning, event order guarantees or authentication is breaking.
An added optional field or route is additive. Fixing behavior to its documented
contract is normally a patch; change the major if a GUI must change to work.

API 1.2 adds `burn-preflight`. `POST /api/burn-check` accepts a burn or
calibrate-with-ISO request and reports the current disc, available speeds and a
bilingual `gate` when something needs attention. It performs read-only checks.
To accept an `other_batch` warning, echo the actual MID as `args.confirmed_mid`
in both `/api/burn-token` and `/api/run`. The token binds the resulting request
to the checked disc and ISO. Refusals can carry the same object as `burn_gate`
in error responses and job events.

API 1.3 adds optional `measurement-retry` metadata. Timing and geometry
measurements can include `retry_kind` and `failed_rung` (one-based). Timing's
`speed_advice` and geometry's optional `retry_speed_advice` can list
`lower_speeds` in kB/s. `can_resume` still means the core can attempt
a continuation on the original disc, drive and read settings. A completed
measurement job snapshot may include `diagnostics.argv` and a workspace-relative
`diagnostics.log_path`. These describe the job that ran.

API 1.4 adds optional `library-management`. `POST /api/library` takes
`{operation:"preview", id}` to return the batch's files, shared files,
dependent works and a revision. Delete uses `{operation:"delete", id, revision,
with_works}` and returns a `trash_id`. Restore uses `{operation:"restore",
id:trash_id}`. The web route uses the reversible operation. Measured catalogue
rows can also include `drive_id`, `capacity_sectors`, `capacity_source` and
`calibration_issue`. The old `sectors` field on measured rows still describes
the recorded area. An incomplete result uses `s:"incomplete"`.

API 1.5 adds optional `library-batch-details`. Usable CD geometry catalogue
rows report `along_track.known` from photo evidence accepted for that run.
Measured rows may include `media_kind` from a saved disc report.
`/api/presets` with `operation:"export"` accepts optional `name` and `sectors`
when exporting a geometry summary directly to a DIS preset.

API 1.5 also adds optional `grid-templates`. `POST /api/template` accepts a `grid`
of 5, 10 or 20 µm for a disc-centred, 120 mm RGBA canvas and a separate guide
PNG, returned in one ZIP. The legacy request still produces the original
template bundle. `POST /api/template-preview` accepts a full-size PNG as
`image/png` and returns a small preview plus its artwork bounds in millimetres
in `X-Discprobe-Artwork-Bounds` (JSON array or null). This is a read-only
operation. For native-pixel composition an image layer can include an optional
`gridPng` PNG data URL alongside its existing preview raster.

API 1.6 adds optional `colour-input-icc`. `POST /api/colour-input` accepts a
PNG, JPEG, WebP or BMP body up to 24 MiB and 36 million pixels. It returns
204 for an untagged image, or 200 with an sRGB PNG and an ASCII JSON
`X-Discprobe-ICC` header containing `{"profile":"…"}` or `{"fallback":true}`.
`POST /api/template-preview?icc=1` opts into the same conversion and header
for a native-grid template preview. Requests without that option keep the
previous response. These operations are read-only.

For a check disc burned from a starter preset, `GET /api/photo-burns?run=starter-ID`
lists the verified receipts saved beside `starter.json` and adds `starter`
(`path`, `mid`, `capacity_sectors`, `checked_mm`). Its photos are listed, sent and read
without `burn_record`: the receipt named by `disc_id` fixes the burn. A burned check disc
whose photos are missing or do not agree stays in the DVD catalogue with `s: "incomplete"` and
the reason in `starter_photo` (`no_photo` before any was read); it cannot be used for pictures.

API 1.6 also adds optional `photo-burn-recovery`. `GET /api/photo-burns?run=ID`
lists eligible completed DVD check-disc burns for a geo run, newest first.
Each row contains `id`, `time` (Unix seconds), `burner`, `path`, `mode`,
`disc_id` (string or null), `log_path` and `source`. The reply also lists
`unavailable` reason codes. A photo job can supply `args.burn_record` with
the selected ID instead of the three explicit burn fields. If supplied,
`args.disc_id` takes precedence over the saved number. Photo uploads,
listings, phone links and device lists accept an optional `burn_record`
query parameter for photos taken under the selected burn.

API 1.6 also adds optional `starter-preset`. The DVD-only `/api/run` action `starter`
lists sources for the blank in the specified drive. Supply `args.source` to
select one explicitly and receive the workspace-relative starter path. A DVD
`info` result can include `starter_candidates` for the blank it read. A starter
check-disc burn emits `starter_burn` with its disc number. Analyzed
starter photos return `starter.written` and `starter.reason`. A confirmed
starter appears in the DVD catalogue with `starter`, `starter_source`, and
`checked_mm`. The normal `geo` and `photo` job formats remain valid.

API 1.7 adds optional `running-measurement`. An occupied catalogue batch
has `s:"measuring"` and `measurement_progress` with a `phase` (`timing` or
`geo`) and optional `fraction` (0–1) and `rung` (one-based). Deleting or
changing an occupied batch returns HTTP 409 with code `measurement_running`.

API 1.7 also adds optional `job-event-cursor`. A job snapshot requested with
`?after=0` or a previously returned `cursor` returns the next page of events,
the next `cursor`, and `more` if events are already available past that cursor.
The snapshot without a cursor still returns the full history. Request
`/api/events?summary=1` for service activity, state changes and job completion
without the individual job events.

API 1.8 adds optional `colour-flash-offset`. For a custom phone, a colour
design document can carry `scene.rig.flash_offset_mm` as `[right, up]` in
millimetres from the 1× lens to the flash, facing the back of the upright phone.
The colour tables use its rounded length. Documents with only
`scene.rig.flash_mm` still use that distance.

API 1.9 adds optional `geo-skip-bands`. A read-only `calibrate` job can set
`args.skip_unreadable` with `args.avoid_mm` to start a new measurement of the
same recorded disc. It cannot combine this option with `iso`, `erase` or
`resume`. Catalogue `calibration_issue` may include `span_mm` to distinguish
interior gaps from unmeasured ends. Geometry measurements and catalogue rows
may report `skipped_mm` as radius pairs in the fitted geometry. Geometry still records the actual measured
intervals. Only gaps bracketed by measured points near both edges of an
explicit exclusion can count as usable interpolation. Catalogue rows with
skips can include `drawable_intervals_mm` for the editor, with those gaps joined.

API 1.10 adds optional `photo-reject-stage`. Photo job results and
`GET /api/photos` may include per-photo `geometry_locked` (boolean) and
`reject_stage` (`geometry`, `visibility`, `votes`, `consistency`, or null
for a successful read). Saved reads from earlier versions can omit both.

API 1.11 adds optional `data-import` for portable workspaces. Local
`GET /api/import-data` reports whether the workspace is empty and lists nearby
candidates with path, version, modification time (Unix seconds) and bytes.
`POST /api/import-data` accepts `{operation:"preview", source}` for a
file-by-file plan, or `{operation:"import", source, revision}` to apply the
same plan and return verified file and byte counts. A changed plan returns
409. `{operation:"dismiss"}` suppresses the first-run prompt for the workspace.
The web route excludes the ISO folder.

API 1.11 also adds optional `job-io-errors`. File and process errors on POST
can include a stable `code` and system `detail` beside the bilingual `error`.
Space preflight refusals use HTTP 507. Failed jobs can include the same
fields in their result and an `error` event with a displayable `message`.
Image progress can include named milestones before the first sector write
and during final verification.

API 1.11 also adds optional `cd-photo-target`. `POST /api/run` accepts
`action:"checkdisc", media:"cd"` with the existing `geo`, `output` and `sectors`
options. It makes a Mode 2 Form 1 target for the existing CD photo job.
Requests without a media type still generate the DVD check disc.

API 1.13 adds optional `dvd-photo-completion`. A DVD photo result or listing can
include signed `completion_blocks` relative to the measured run's read-completion
setting (positive means later). A picture-eligible photo L can also include
`suggested_completion_sectors`, the absolute setting for future measurements.
Pictures continue to use the measured `L_mm` with the geometry of the original run.

API 1.14 adds optional `holo-text` for experimental DVD 3D text.
`GET /api/holo-text/coverage` returns the fixed rig angles, default fades, and a
row-major grid of available-view counts in data-side millimetres. Zero also marks
the reserved alignment and number areas. `POST /api/holo-text/solve` takes 16
base64-encoded RGBA PNGs in `frames`, plus `centre_mm` (right and up), `size_mm`,
`rotation_cw_deg`, `mode` (`white` or `free`), and `fade_views`. It returns the
usual job ID. The job result contains a brightness and error report, and the
16 PNGs are available at `/api/holo-text/JOB/prediction/0` through `/15`.
A view is flagged below target when its median predicted-to-target luminance
ratio in the model falls below 0.65 on pixels with requested luminance ≥ 0.05.
`/api/run` action `holo-text-export` takes completed solve job IDs in `args.layers`
in painting order, `args.geo`, `args.output` under `iso/`, an optional `work` ID,
and `args.background: "flat"` to opt into a dark mixed background. The image is
published after sector readback and an independent sample that finds grating
frames with baseline frame-end absolute DSV at most 100. The result also reports
the cross-encoder waveform comparisons and the period 7–15 amplitude check.
The normal job cancel and image recovery routes apply.

API 1.15 adds optional `grating-preview`. POST JSON to `/api/grating-preview`
with a client-generated 32-character lowercase hexadecimal `session` and
a strictly increasing integer `request` for that session.

- `operation:"prepare"` takes a `document` in grating-compose format. It
  returns `model_estimate:true`, target PNG data URLs, the viewing pose, and
  metrics and thresholds. The metrics describe each target angle, including
  intended luminance contrast and leakage from each other frame. The contrast
  and leakage fractions are in 0–1. Frame numbers start at 1 in layer-list order.
- `operation:"frame"` takes an `angle` in degrees (−15 to +15) and a
  `quality` of `quick` or `fine`. It reuses the prepared weights and returns
  `angle_deg`, `quality`, and a `png` data URL. The longest image edge is
  at most 80 px or 320 px, respectively.
- A newer request supersedes an older one in the same session. Send
  `operation:"cancel"` to release the solution. HTTP 409 with
  `grating_preview_replaced` means a newer request superseded the work.
  HTTP 409 with `grating_preview_expired` means the client must prepare again.

Verified grating image results from `GET /api/iso` and image-job recovery
may include `grating_view`, with `axis`, `camera_mm`, `flash_mm`, and the
ordered `views` entries (`angle_deg` and `picture`). The vectors use the data
side of the flat disc, with +X right, +Y towards 12 o’clock, and +Z above.

API 1.16 adds optional `mixed-grating`. `POST /api/mixed-compose` takes a
portable `document` and `synth` (boolean). It uses the normal artwork
composer and can overlay a two- or three-frame optical grating group. It
returns `design_npy`, `textures`, and an optional `grating_view`. For
`synth:true`, pass `design_npy` as `args.base_design` to `holo-text-export`.
Slot zero leaves the synthesized background uncovered. Other slots pass the
synthesis texture drift limit of 80. For `synth:false`, pass `design_npy` to
`image`. The core supplies the saved texture table and preserves the viewing
guide. Both mixed paths preserve the 12 o’clock arrow and disallow disc files.

The optional `motion` object on `/api/holo-text/solve` makes `frames` carry
the main image followed by keyframes. `motion.spans` supplies one
`[first, last, transition]` entry per state, with inclusive zero-based view
indices and `blend` or `cut` for the transition to the next state. Ranges
must be ordered and disjoint. Each spans at least the `min_state_views`
reported by coverage. A gap blends between states or holds the preceding
state until the next range. `motion.rect` can restrict changes to normalized
left, top, right and bottom coordinates. The main image fills the rest.
The worker solves all 16 expanded targets and publishes predictions at the
same job URLs as 3D text. Motion requires usable coverage at all rig angles.

Grating preview preparation also returns `visibility` with a `box_mm`
(`left`, `top`, `width`, `height` in editor coordinates) and frame-sized PNG
masks in layer order. The masks mark low modeled response and overlapping
frames with poor predicted separation. `thresholds.tilt_separation_deg`
gives the spacing at which the target-angle optimization windows meet.

Optional `job-cores`: `POST /api/run` takes `cores`, a whole number from 1 to the
computer's logical cores, for jobs that do not write a disc. Photos are then read that
many at once, as far as free memory allows, and images are made by that many processes.
`/api/version` returns `job_cores` with `max` and what each kind of job uses when `cores`
is left out (`photo`, `image`).

API 1.17 adds optional `iso-recipes`. A successful web image job can include
`result.iso_recipe` with its `job` and original `sha256`, and
`result.iso_cleanup` with the number of removed files (`count`) and freed
`bytes`. The core keeps the small files beside an ISO. An image-job recovery
response with `phase:"unverified"` can include `cleaned` with `path`,
`bytes`, `sha256`, `time` (UTC ISO 8601), and `job`. A cleaned image must be rebuilt
before it can be burned or used to check a recording again.

On the computer running the core, POST `{work, record}` or `{job}` to
`/api/iso-regenerate`. `record` is a zero-based index into the work's
`discs` list. Read the returned job through the existing jobs API.
A completed comparison has `result.status:"match"` or `"mismatch"`,
`sha256`, `expected_sha256`, `path`, `core_version`, and
`original_core_version`. The core publishes an ISO at the original path
only on a match and requires a separate burn confirmation as usual.
A mismatch exits with code 2 and leaves the original path as it was.
The corresponding CLI is `disc-probe iso-regenerate --work ID --record N`
or `disc-probe iso-regenerate --job ID`, with optional `--json`.
The retention pass runs on Windows, where the core can exclude other
programs while deleting. Disc Lab keeps its ISO files as data for virtual
discs. Set `DISCPROBE_KEEP_ISOS=1` before starting the service to keep every
ISO in other workspaces. The setting still allows saving recipes.

API 1.17 adds optional `photo-stop-after`. `POST /api/run` action `photo` accepts
`args.stop_after`, an integer from 0 to 100. The default, 0, reads the entire
batch. A positive value stops starting new photos after that many new readings
fail and no photo has passed. Duplicate and undecodable images do not count.
Previously saved readings do not count toward the limit, and any saved `ok`
reading for this batch allows the job to finish. Work in progress is saved.
Skipped photos have `status:"not_read"`, `reason` (English), `reason_zh`
(Chinese), `geometry_locked:false`, and `reject_stage:null` in the result and
`GET /api/photos`. They are omitted from the listing's `read_photos`. A stopped
job returns `stopped_early` with `read` (new failed readings), `left` (photos
skipped), and `statuses` (counts by failure status). Run again with the same
photo IDs and `stop_after` omitted or 0 to read the remaining photos.

API 1.18 adds optional `checkdisc-dsv-safe`. `POST /api/run` action `checkdisc`
accepts the flag `args.dsv_safe` for a DVD. It breaks up the uniform rings of the
check disc, as an experiment for drives that stop partway through them. Left out,
the image is the same as before. The same flag on a CD target is refused.

A catalogue entry's `calibration_issue` also carries `completion_status` and
`correction_validation` when the newest measurement's angle correction did not
pass, so a GUI can name that reason beside the measurement still in use.

After a write, a burn, calibrate or reread job may now send `tray` events (added in API 1.19)
with `state` `open`, `empty`, `loading`, `ready` or `unknown` while it waits for
the disc to come back into the drive; it then goes on to `verify_progress`. A
`verification` that never got the disc back has status `unavailable` (or
`cancelled`), every spot under `untested` and `not_ready` `open` or `empty`.

Proposed policy: retain working adapters for the previous MAJOR for at least
six months after the new major's first stable release. Publish its retirement
date with that release. List only majors with actual working adapters in
`supported_older_api_majors`. It is empty for API 1.0 because no prior public
major exists. Listing a major alone does not make an incompatible API compatible:
future adapters must expose that major's complete contract and version endpoint.

Test every supported core release with its current GUI and the previous released
GUI. Archive released GUI packs as immutable fixtures. For API 1.0's first release,
there is no previously released manifest-bearing GUI; this row is not applicable
until the next release. Also test rejected majors, missing required capabilities
and hidden optional entry points. A future major must test its old-major adapter
against the archived previous GUI before claiming support.

## Pack contract

A GUI folder contains `gui.json` and `home/index.html`. Static paths are relative
to that folder, including `fonts/` and `phone/index.html` if used. The manifest has
`name`, `gui_version`, `required_api`, `required_capabilities` and
`optional_capabilities`. Capability lists contain unique lowercase names and do
not overlap. API versions are MAJOR.MINOR. The range grammar is space-separated
AND comparisons: `>=`, `>`, `<=`, `<`, `=` followed by a major or major.minor;
an omitted minor means zero. Example: `>=1.0 <2`. OR, wildcards and prerelease
API versions are not supported.

The core validates the manifest before listening. Each served GUI must fetch
`/gui.json` and `/api/version` before starting its workflow, and show one translated
update sheet on incompatibility. A core below the range or missing a required
capability needs updating; a core above the range needs a newer GUI. Optional
entries carry `data-capability`, so hiding also applies to dynamically mounted UI.
File-based developer previews may run without a core. External GUI packs are
local code chosen by the person; manifest validation is a compatibility check.

## Source installation

`pipx install disc-probe` will be the public installation once that name is
published. A checkout supports `python -m pip install .`; the command is
`disc-probe`, with the same arguments as `python -m discprobe`.
NumPy and Pillow support timing/drawing; SciPy and OpenCV are needed by the photo
reader, which imports them directly. All four are included in the default pip
dependencies so the bundled GUI's photo capability is available.

The PEP 517 backend uses only the standard library (no build downloads). It builds
wheels and source archives with the GUI, fonts, presets, LUTs and helper scripts.
Offline installation also needs locally available dependency wheels.
