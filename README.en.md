<div align="center">

**English** | [简体中文](README.md)

<picture>
<source media="(prefers-color-scheme: dark)" srcset="docs/showcase/banner_dark.png">
<img src="docs/showcase/banner_light.png" width="100%" alt="disc-probe">
</picture>

<h3>disc-probe uses an ordinary optical drive to measure the spiral geometry of a disc, then burns pictures onto the data side of DVDs and CDs. Measuring needs no photos, and calibration photos are read for you, with no points to mark by hand.</h3>

[![Release](https://img.shields.io/github/v/release/Ashley-QwQ/disc-probe?style=flat-square&color=a8693c&label=Release)](https://github.com/Ashley-QwQ/disc-probe/releases/latest)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776ab?style=flat-square)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux-0078d6?style=flat-square)
![Discs](https://img.shields.io/badge/Discs-DVD%C2%B1R%20%7C%20CD--R-7262c6?style=flat-square)
[![License](https://img.shields.io/badge/License-GPL--3.0--or--later-blue?style=flat-square)](LICENSE)
[![Stars](https://img.shields.io/github/stars/Ashley-QwQ/disc-probe?style=flat-square&color=5d5850)](https://github.com/Ashley-QwQ/disc-probe/stargazers)
[![Reports wanted](https://img.shields.io/badge/Reports%20wanted-DIS%20%23107-ba4765?style=flat-square)](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107)

</div>

---

Download and unpack it, double-click the start file, and a graphical interface walks you through measuring the disc, designing the picture, calibrating with photos and burning; see [Graphical interface](#graphical-interface). The [portable packages](https://github.com/Ashley-QwQ/disc-probe/releases/latest) need no installation, and every step also works from the command line.

Measuring uses the drive's read timing alone. A DVD is ready for a picture after that; to check and correct what is left, burn a check disc and take a few phone photos of it. A CD has one value that timing cannot measure, so it needs a target disc to photograph.

The lobby news fax goes online to [GitHub Raw](https://raw.githubusercontent.com/Ashley-QwQ/disc-probe/main/news/news.json) or [jsDelivr](https://cdn.jsdelivr.net/gh/Ashley-QwQ/disc-probe@main/news/news.json), downloading papers and assets only, with no uploads; the CLI also supports `python -m discprobe news`. See [news sources](docs/fax-news.md).

## Preview

<img src="docs/showcase/qingming5um_overview.jpg" width="75%" alt="Where each close-up was taken, on a render of the burned ISO, next to a 550 ml bottle at the same scale">

This Qingming disc was drawn with cells of about 4 to 6 µm. Above is where each close-up below was taken, drawn on a render of the ISO that was burned (light is texture `92`, dark is `A5`), next to a 550 ml bottle at the same scale. We have no microscope, so the close-ups are phone photos through a reversed SLR lens. Their magnification differs from shot to shot: the round field seen through the lens is about 5 to 23 mm across. The scale and position of each were worked out by matching the photo to the design, and each has a scale bar. A single cell is still at or below what the phone resolves. The colours are just the disc's diffraction.

<img src="docs/showcase/qingming5um_1_wide_pair.jpg" width="85%" alt="The bridge and the crowd">

1 · The bridge and the crowd · field about 23 mm

<img src="docs/showcase/qingming5um_2_houses_pair.jpg" width="85%" alt="Ox carts and houses by the ring edge">

2 · Ox carts and houses by the ring edge · field about 12 mm

<img src="docs/showcase/qingming5um_3_roof_pair.jpg" width="85%" alt="A roof and the gap between the rings">

3 · A roof and the gap between the rings · field about 5 mm

<img src="docs/showcase/qingming5um_4_street_pair.jpg" width="85%" alt="A street with a gate">

4 · A street with a gate · field about 6 mm

<img src="docs/showcase/qingming5um_5_figures_pair.jpg" width="85%" alt="People on the street and a tiled roof">

5 · People on the street and a tiled roof · field about 6 mm

<img src="docs/showcase/qingming5um_6_trees_pair.jpg" width="85%" alt="Old willows, every branch drawn">

6 · Old willows, every branch drawn · field about 12 mm

<p>
<img src="docs/showcase/qingming_title.jpg" width="42%" alt="Title and part of Along the River During the Qingming Festival on the data side of a DVD-R">
<img src="docs/showcase/qingming_full.jpg" width="55%" alt="The whole disc, with the painting laid out in two rings">
</p>

Above, an earlier *Along the River During the Qingming Festival* disc, drawn with 20 µm cells, on a Ritek F1 DVD-R, straight from the burner. The geometry came entirely from read timing, and the disc was burned once, with no test burn, photo calibration or scan correction. These are phone photos, cropped to the disc and downsized, with the background blurred.

## How it works

To burn a picture on the data side, you need to know the angle at which sector N lands on the disc. Track pitch and bit length differ very slightly from batch to batch. Over tens of thousands of turns that adds up, and the picture twists into a whirlpool. The usual fix is to burn a calibration pattern, photograph it, mark points and correct over several rounds.

disc-probe has the drive measure this instead. On a disc spinning at constant speed, a sector finishes reading at the moment it passes under the head. Read two sectors in turn, convert the difference in completion time to an angle, and you know how far apart they are on the disc. Each reading only gives the angle modulo 360°, so the tool works outward in steps, using the earlier steps to predict the number of whole turns. 22 steps cover a DVD and 36 cover a CD.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="docs/showcase/how_it_works_en_dark.svg">
<img src="docs/showcase/how_it_works_en_light.svg" width="100%" alt="Sketch: read two sectors in turn, turn the time gap into an angle, then work outward in steps">
</picture>

The measurement only sends read commands. Its result can go straight into a burnable ISO or be exported as a [DiscImageStudio](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio) preset.

<a name="web-page"></a>

## Graphical interface

The interface is a local web page that runs on your own computer, with no commands to remember.

- **Open it**: extract your portable package. On Windows, double-click `Start (Windows).bat`. On Linux, run `bash start-linux.sh` from the extracted folder. Both platforms use the bundled Python and dependencies for the service. The launcher opens a native window when available. See [Linux installation](INSTALL-linux.md) for GTK. From source, run `python -m discprobe app`. The default browser opens if the window runtime is unavailable. To choose the browser directly, run `python -m discprobe webui --open`. The service prints an address with a session token, which you can use on headless Linux. It prefers port 8765 and picks a free port if that one is occupied.
- **Check or stop it**: run `python -m discprobe webui status` to see the service and drive lock holders. Add `--json` for JSON. To stop, use Quit in the lobby or run `python -m discprobe webui stop`. The command reports any active tasks. `stop --force` is allowed only when no optical disc is being written. Desktop jobs continue when the window closes. Reopen it to return. With a foreground `webui` launch, closing its console stops the service.
- **Startup options**: use `--local-only` to keep the service on this computer. For offline design, use `--no-drives` or set `DISC_PROBE_NO_DRIVES=1`. If you start it again with different settings, the command prints the existing address and tells you to run `webui stop` first.
- **Beginner's guide**: in the lobby, click "See how it works". It says what each disc is for and marks the step you are on. A measured DVD goes straight to your picture, with a check disc and photos only if it comes out bent. A CD is calibrated with photos first.
- **Design**: import a picture, place it, use layers, adjust light and dark, and see roughly how it will look once burned. Works are kept in a library on your computer and survive closing the page.
- **Calibrate with photos**: burn a check disc for DVD or a target disc for data CD. Scan the code with a phone on the same local network or add photos from the computer. Rotate the disc between shots. The program points out photos to retake. See the [manual](docs/MANUAL.en.md#photographing-a-check-disc-or-target-disc) for shooting, disc numbers and how readings are adopted.
- **Grating groups**: group two or three picture layers and set their tilt angles in the DVD editor. The finished disc changes pictures as you tilt it. See the [grating card guide](docs/grating-card.md).
- **News fax**: fetch the paper and browse community calibration hints. See the [manual](docs/MANUAL.en.md#news-fax-and-community-hints).
- **Works with DiscImageStudio**: import and export its presets and keep designing and burning there.

The check disc's pattern was chosen on RITEKF1 DVD-R. Check discs from one batch of MCC 03RG20 were also read with a phone; other discs are not confirmed yet. The [release notes](https://github.com/Ashley-QwQ/disc-probe/releases/latest) list which phones, systems and steps were actually tested. Colours and effects in the lamp view are a preview, not the colours you will get on the disc.

The same release has one more package, **Disc Lab**: a practice bench with a virtual drive, so you can walk through the whole process without a drive.

## Quick start

The steps below use the command line.

> If you exported a preset with `--correction` before 2026-11-06, the correction may not be in it. Update and export again; you don't need to measure again.

You need blank discs from the same batch. The minimum, when everything is right first time, is 2 for DVD (measuring, picture) and 3 for CD (measuring, calibration, picture). Have 4 ready. After measuring a DVD you burn the picture straight away, with no photos. If it comes out bent, burn a check disc, photograph it to see how far off it is, and disc 4 is the corrected picture. A CD always needs its calibration photos first; if the error is large, disc 4 is the picture. A bad photo is retaken, not re-burned. The measuring disc can't take a picture afterwards, but keep it: other discs of that batch don't need a new one. You also need Windows or Linux and a drive that can burn. For source, core, or wheel installs, provide Python 3.11 or later. For macOS, see the port listed under the [table of reports](#drives-with-hands-on-reports). The steps below are for DVD. For CD, see the [CD route](#cd-route) further down.

You can also skip git and download a package from [Releases](https://github.com/Ashley-QwQ/disc-probe/releases). Pick the one marked Latest:

- **Portable downloads**. Choose `disc-probe-<version>-win64.zip` (<!-- size:win64 -->about 145 MB<!-- /size -->) for Windows x86_64, `disc-probe-<version>-linux-x86_64.zip` (<!-- size:linux-x86_64 -->about 190 MB<!-- /size -->) for Linux x86_64, or `disc-probe-<version>-full.zip` (<!-- size:full -->about 295 MB<!-- /size -->) if you use both platforms or are unsure. Each platform comes with its own Python 3.13 and dependencies. Linux requires glibc 2.28 or later.
- `core`: disc-probe alone, for a machine that has Python. Unpack it, run `python -m pip install -r requirements.txt` in the folder, then the `selftest` below.

On Windows, open a terminal as administrator, install the dependencies, and check your setup on the simulated drive. If you cannot run as administrator, add `--transport imapi` to the drive commands: it sends the same CDBs through Windows' own IMAPI2 recorder interface (`IDiscRecorder2Ex`), which a standard user may call. The default, `auto`, switches to it when SPTI is refused.

On Linux, commands go straight to `/dev/sr0` through `SG_IO`, with no extra packages; pass `--drive /dev/sr0` (or `sr0`). Your user needs read and write access to the device, usually by joining the `cdrom` group. A disc that was mounted automatically can stay mounted; if another program holds `/dev/sr0` exclusively, the tool falls back to the matching `/dev/sgN`. `timing` and `geo` try real-time scheduling (`SCHED_FIFO`), which needs root or `CAP_SYS_NICE`, and otherwise run at normal priority. `--transport` only applies on Windows.

Our own Linux machines have no optical drive, so we have not tested real discs there or burned from the interface. Users have measured discs and burned pictures on Linux; see the [table of reports](#drives-with-hands-on-reports). If the program falls back to `/dev/sgN`, your user also needs read and write access to that device.

```bash
git clone https://github.com/Ashley-QwQ/disc-probe
```

```bash
cd disc-probe
```

```bash
python -m pip install numpy pillow scipy opencv-python-headless
```

```bash
python -m discprobe selftest
```

If you see `No module named discprobe`, you are probably not in the folder yet: run `cd disc-probe` above first. All the commands here run from inside it.

If you're not sure what to run next, run `guide`. It reads the `results` folder, shows which steps are done and where you are, and prints the next command. It doesn't touch the drive. The first time, it offers a walkthrough; `python -m discprobe tutorial` shows it again whenever you like:

```bash
python -m discprobe guide
```

For a first run, or if you would rather not remember commands, open the guided console:

```bash
python -m discprobe menu
```

Running `python -m discprobe` with no arguments at a terminal opens it too. Use the arrow keys to choose a step, Enter to open it, `r` to run it, `e` to edit the command, `:` to search all commands, and `?` for the keys. The selected step and the footer keys carry a background colour, the current step has a `you are here` badge, and on terminals with link support the results folder and the manual are clickable (Ctrl+click), and both Windows Terminal and cmd.exe let you click a step, a Run/Edit/Copy button or a footer key, so commands do not have to be run in order. Each step says why it exists, about how long it takes and the exact command; the command is printed in full before it runs. It uses only what Python ships with, so there is no new dependency. Pipes and scripts don't open the full-screen view; use `guide` for the text version.

At a terminal, `timing` and `geo` end with a one-line verdict, and each command also ends by printing the next one, ready to copy. Scripts and pipes don't get these. See [Using it by hand](#using-it-by-hand) for the rest.

<img src="docs/showcase/cli_demo_en.gif" width="100%" alt="Terminal recording: the opening disc, next-step hints, the measuring progress line and the games for the wait">

*Recorded on the simulated drive, so this isn't a real measurement. A script presses the games' keys; press `g` while measuring to open one, `n` to change game.*

### Step 1: read the blank disc's available sectors

Put a blank disc (from the same batch you will burn) in the drive and read its available sector count. `disexport --sectors` and the DiscImageStudio preset need this number; `random --sectors` sets the length of the random image itself, chosen separately. A count read back from a burned disc can be too high. After `list` and before the random-data disc, both `guide` and the guided console ask for this step first.

```bash
python -m discprobe info --drive D:      # Linux: --drive /dev/sr0
```

A few seconds. It also reports the disc type (CD/DVD/BD) and write speeds.

### Step 2: burn a random-data disc

The measuring disc must hold plain data, since discs with burned patterns often can't be read. Once the image is ready, on Windows right-click `iso/random.iso` in Explorer and choose Burn disc image (a double-click only mounts it), and check that the burner is your optical drive. On Linux use a command-line burner, e.g. for DVD `growisofs -dvd-compat -Z /dev/sr0=iso/random.iso`.

```bash
python -m discprobe random --output iso/random.iso
```

**A burn can't be undone.** DVD+R, DVD-R and CD-R can't be erased; only RW discs can. Check the image and the inserted disc before starting.

The optional built-in command is `python -m discprobe burn --drive E: --iso iso/random.iso --yes-write` (Linux: `--drive /dev/sr0`). DVD defaults to the supported write speed closest to 8x; equal-distance ties choose the lower speed. CD keeps its previous lowest-speed default. Use `--speed 4` or another supported multiple to override. Slower is not always more reliable: on the reported GH70N/RITEKF1 picture-disc comparison, 4x had unreadable samples while 8x read cleanly. This is a practical default, not a guarantee for every drive or disc.

The command and the web burn page print/report the requested and drive/utility-reported speeds, append them to `<image>.iso.burn.jsonl`, and automatically compare up to 96 evenly spaced, 16-sector-aligned blocks against the ISO after writing. Results count matching, differing and unreadable blocks and identify failed LBAs with approximate nominal radii. This checks a sample, not the entire disc. Reading can fail even when the picture looks fine; the write remains completed. Try another blank disc at another speed. Add `--no-verify` to skip the read-back sample. Windows CD burning remains unsupported by this command; Linux CD uses cdrdao.

### Step 3: check the drive

This takes 1 to 3 minutes. The tray may have opened after the burn, so push it back in and wait a few seconds first. You want to see `CAV` and as little jitter as possible. With only one drive, you can leave out `--drive` at a terminal.

```bash
python -m discprobe timing --drive H:      # Linux: --drive /dev/sr0
```

### Step 4: measure the geometry

This takes about 5 to 30 minutes; a disc whose track pitch varies needs extra points, which takes longer. A DVD gets 22 steps, and the progress line at a terminal shows which one it's on.

```bash
python -m discprobe geo --drive H:
```

Read speed affects read delays, and at a single speed the fit can absorb delays that vary with radius without leaving a trace in the residuals. DVD geo requests 4x (5540 kB/s) by default because a grid disc burned using that geometry from a GH70N (NYA2) showed 0.106° peak-to-peak deviation along its radial lines. To check another drive or speed before burning a picture, measure with those settings, burn a grid disc, and scan it to check that the radial lines are straight.

The pitch on some discs drifts slowly. RITEKF1 is fine with a constant pitch, while `CMC MAG. AM3` and one RITEK DVD+RW needed a quadratic correction (residuals fell from 0.38° and 0.61° to about 0.08°).

When the residuals show that pitch varies, `geo` takes extra readings by default, saves an angle correction and checks it at other radii. Once it passes, image generation and preset export use it automatically. If the checks fail and `geo` prints a `--resume` command, continue with the same disc and drive. If there is no automatic correction and the residual is high, `geo` compares constant and quadratic pitch or prints a command to run the comparison. If quadratic pitch gives a clearly better fit, write a separate correction file like this.

```bash
python tools/geo_polyfit.py results/geo-H-... --write-correction correction.json --order quadratic
```

### Step 5: build a picture ISO and burn it to a blank disc from the same batch

`--geo latest` uses your newest real measurement that can be relied on and prints which one it chose; `results --pick` lets you choose by disc and drive, then by precision or date; a result folder or a `summary.json` path works too. Add `--correction correction.json` if you wrote a separate quadratic correction. The picture's longer side spans 116 mm (`--diameter-mm` changes it) and it keeps its shape, with the rest left blank. Put the picture in the current folder, or give its full path, in quotes if it has spaces. The tool then samples sectors and compares them byte by byte with the design.

To place the picture first, run `python -m discprobe edit my_picture.png`: arrow keys move it at the terminal, and after saving you replace `--picture my_picture.png` below with `--design my_picture.design.json`.

```bash
python -m discprobe image --geo latest --picture my_picture.png --output iso/picture.iso
```

At a terminal it ends by drawing the disc small and pointing out things like an almost black or white picture, content outside the drawable area or in the middle of the disc, or a low resolution. These are only notes and never stop the image, and their limits aren't yet calibrated on real discs. Check the preview before burning. After the burn, run `guide`: it explains how to look at the disc and what to do about what you see.

To keep working in DiscImageStudio, export a preset. Set `--sectors` to your disc's sector count (`info` on a blank disc prints it, and DiscImageStudio takes the same number; too high a count can make the close fail) and the radius range to what `geo` measured, and add `--correction correction.json` if you wrote a separate quadratic correction. The command `geo` prints at the end has these filled in. It prints the conversion error against the measurement, so check that before burning. Add `--install` to write the preset straight into DiscImageStudio's user preset file (`%LOCALAPPDATA%\DiscImageStudio\disc-presets.json`) and pick it from the preset list after restarting DiscImageStudio: the file is backed up first as `disc-presets.json.<date>-<time>.bak`, a new name each time, so the first backup is always the file as it was before any install. Comments and trailing commas in that file are read but not written back, and a simulated run, a run that stopped, or one too noisy to rely on is refused. A field it does not write is kept, but one whose value no longer fits (a `usableSectors` above this disc's sector count, say) is dropped and named in the output, because DiscImageStudio would refuse the whole file over it. The preset's id and display name default to `discprobe-cd`, `discprobe-dvd-r` and `CD (drive-timing calibration)`, `DVD-R (drive-timing calibration)`; `--id` and `--name` give it your own; an id already in the file needs `--replace` once its values differ, and an id that matches a built-in preset overrides that built-in. Without `--install` you only get the JSON to enter by hand: create a project and fill in the inner and outer radius, sector count and the three pitch terms:

```bash
python -m discprobe disexport --geo latest --sectors YOUR_SECTOR_COUNT --r-min 25.8 --r-max 54.5 --output dis_preset.json
# or write it into DiscImageStudio's preset list (takes effect after a restart):
python -m discprobe disexport --geo latest --sectors YOUR_SECTOR_COUNT --r-min 25.8 --r-max 54.5 --install
```

### Step 6: look at the disc and photograph it

The data side works like a mirror, so your eye or a photo mostly sees what it reflects. Straight on, that's only you, and room lights and bright walls can cover the picture, so a burned image may not show at first glance. The rainbow "pizza slices" are diffraction from the factory groove and aren't part of what you burned. The whole image shows up with a small, bright light right next to your eye or camera.

<img src="docs/showcase/lighting_setup.png" width="80%" alt="Two lighting setups seen from above: a light to one side gives rainbow bands, a small light beside a far camera shows the picture">

1. Turn off the room lights and keep one small light. A phone torch works, or a small white square on a black monitor.
2. Put the light beside the phone, both away from the disc. About 1 m is best, or as far as you can.
3. Tilt the disc slightly so it reflects something dark, not the light. Turn it slowly while watching the screen, and the picture appears when the disc goes dark.
4. After focusing, pull the phone's exposure down a little.
5. Keep what's behind the disc and the phone dark, and keep your hands away from the disc.

We've tried this on DVD. A flatbed scanner also works, since a scan isn't affected by reflections in the room.

### CD route

A data CD needs a target disc to find the along-track constant that timing cannot measure. The web page can [calibrate with photos](docs/MANUAL.en.md#photographing-a-check-disc-or-target-disc). The steps below show another route. Measure, export a preset, then run fine calibration in [DiscImageStudio](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio). See the [manual](docs/MANUAL.en.md#cd-r-textures-timing-and-burning-pictures) for grid discs and texture rings.

1. Burn the measuring disc on your first blank. At 8x this took about 11 minutes on a GH70N. The tray opens when the burn ends, and `-Reload` only pulls it back in, without opening it first; on a slim drive, push it in yourself.

   ```bash
   python -m discprobe random --media cd --output iso/cd-random.iso
   ```

   ```bash
   powershell -ExecutionPolicy Bypass -File tools/burn_imapi.ps1 -Drive H: -Iso iso/cd-random.iso -Speed 8 -Burn -Reload
   ```

   On Linux, `random`, `image`, `tiles` and `rings` with `--media cd` also write a cdrdao toc next to the ISO (`iso/cd-random.toc`); burn with `cdrdao write --device /dev/sr0 iso/cd-random.toc`. The toc writes the sector layout the ISO was made for: by default Mode 2 Form 1, like IMAPI2. Burn the measuring disc and the pictures the same way. `xorriso` and plain `cdrecord` write Mode 1, which turns the picture textures into noise (`xorriso` cannot write Mode 2 Form 1 at all). cdrdao with a Mode 2 Form 1 toc has been checked on real discs by FanJZSS on Windows and by nikolavel04 on Linux (Lite-On iHAS122, measuring disc and picture). Blank a used CD-RW first with `wodim blank=fast`, or cdrdao stops with `Cannot set write parameters mode page`; the desktop auto-mounts a written disc, so run `udisksctl unmount -b /dev/sr0` before blanking or writing.

2. Measure. `timing` takes 1 to 3 minutes and `geo` about 5 to 30 minutes for the usual 36 steps, longer when the track pitch varies. If `timing` says the rotation isn't CAV, change speed as it suggests and use the same speed for `geo`. The `geo` command `timing` prints is shorter and uses the default range, which also works; it's written out here to reach a larger radius.

   ```bash
   python -m discprobe timing --media cd --drive H: --speed 1411
   ```

   ```bash
   python -m discprobe geo --media cd --drive H: --speed 1411 --host-delay-ms 35 --ranges 2000-356000
   ```

3. Export the preset. The `disexport` command `geo` prints at the end has the values filled in, so copy it. Its `--sectors` may only be how much the measuring disc holds, so run `info` on a blank disc and change it if `info` differs. Enter the same number in DiscImageStudio. One user [reported](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19442161) that its read-from-disc gave too high a count and closing the disc failed, so don't use that number. Add `--install` to write it into DiscImageStudio's user preset file (backed up first as `disc-presets.json.<date>-<time>.bak`, a new name each time; a simulated run, one that stopped, or one too noisy is refused), then pick it from the preset list after a restart. Use `--id` and `--name` to give the preset your own id and list name; the defaults are `discprobe-cd` / `discprobe-dvd-r` and `CD (drive-timing calibration)` / `DVD-R (drive-timing calibration)`.
4. Run fine calibration on your second blank. In DiscImageStudio, choose the preset you just imported (or enter it by hand), choose fine calibration on the assisted calibration page, create a target, burn it, rectify a photo, trace points, solve and apply, then save it as a preset. Its [calibration guide](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/blob/main/docs/CALIBRATION.md) has the steps.
5. Burn your picture with those parameters in DiscImageStudio, on your third blank.

<a name="drive-compatibility"></a>

## Results

### Geometric accuracy

<img src="docs/showcase/grid_lines_zoom.jpg" width="60%" alt="Part of a grid disc scan with straight lines">

This is part of a test grid disc, from a 600 dpi flatbed scan with a high-pass filter, about 38 mm across. This disc also used timing alone and was burned once (HL-DT-ST GH70N, Ritek F1 DVD-R). Eight scans put the rotation error over 25 to 54 mm at 0.11° peak to peak and 0.03° rms. At a 50 mm radius, 0.03° is about 0.03 mm.

<img src="evidence/figures/bending_before_after.png" width="75%" alt="Rotation against radius for three grid discs">

The green line in this plot is that disc. The measurement plan was [registered before the burn](docs/PREREG_remeasure.md) (in Chinese).

### Fine detail

<img src="docs/showcase/dense_motifs.jpg" width="75%" alt="Macro photo of impossible triangles, small figures and line groups along the top">

A macro photo of the dense tiling disc, also burned once. The impossible triangles are 4.2 mm wide and the small figures are 6.8 mm tall. Along the top are groups of three lines for testing line width. The smallest triangle, 1 mm wide with edges of about 0.15 mm, is clearly visible to the naked eye. A 600 dpi scan separates 0.12 mm lines and barely resolves 0.08 mm, which is the scanner's limit.

<img src="docs/showcase/ltva1_microscope_1px.jpg" width="32%" alt="Microscope photo of the 1 px (5 µm) checkerboard"> <img src="docs/showcase/ltva1_microscope_2px.jpg" width="32%" alt="Microscope photo of the 2 px (10 µm) checkerboard"> <img src="docs/showcase/ltva1_microscope_3px.jpg" width="32%" alt="Microscope photo of the 3 px (15 µm) checkerboard">

How fine can it go? LTVA1 burned a test pattern at 23,200 × 23,200 px, 5 µm per pixel, on a Ritek DVD+R in an LG GU70N and looked at it under a microscope (10× objective, 16× eyepiece, 2× Barlow). The digit beside each patch is its pixel size; the "2" in the middle photo is upside down and mirrored. Checkerboards at 2 px (10 µm) and 3 px (15 µm) separate cleanly. At 1 px (5 µm), lines still separate but look grainy, and the checkerboard is borderline. For comparison, DiscImageStudio's 8192 px canvas is about 14 µm per pixel. This used a one-off patched build (5 µm cells, one byte per sample); cells that fine are not an option in a release yet. Photos by LTVA1, from [DiscImageStudio #108](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/108#discussioncomment-19463898) ([details](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/108#discussioncomment-19464147)), used at their request.

### Colour (experimental)

Put your own photograph or illustration on the data side of a DVD. Repeating the same data makes a diffraction grating. For each cell the software picks a texture for the chosen camera and flash position. Move the phone or disc and the colours change. Physical colour has only been verified on RITEKF1 DVD-R with a GH70N.

<img src="docs/showcase/colour4_photo_dark.jpg" width="62%" alt="Real colour test disc showing red and green patches and a bright blue streak">

This is a photograph of an earlier colour test disc. To use your own picture, see [Make a colour DVD](docs/colour.md) for the web screenshots, the command-line workflow, phone setup and troubleshooting.

Start with a PNG or JPEG with clear shapes and large colour areas. Leave the ICC profile embedded when exporting Display P3, Adobe RGB or Rec.2020 artwork. The colour-picture import names the source profile it used to convert to sRGB and warns when it has to assume sRGB for an unreadable profile. Untagged images are treated as sRGB.

### Other drives and discs

- On RITEKF1 discs, our timing result is within about ±0.05° of bczhc's independent photo calibration ([DiscImageStudio #53](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/53)).
- A laptop drive about 15 years old (PLDS DS8A8SH, through a SATA-to-USB adapter) measured a geometry about 0.05° rms from our GH70N.
- CMC CD-R takes an extra step, because timing can't tell where the data sits along the track in absolute terms. A burned grid disc sets this constant. On the GH70N it is about 206 frames, and a second disc checked it to within +0.6 frames. The pitch on this batch also has a wave, which left 0.16° rms on the second disc.

## Drives with hands-on reports

This lists drives someone has tested so far, and a drive that isn't listed may still work. Run `timing` to find out. Most of the data comes from `timing`. You can add yours in [DiscImageStudio discussion #107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107).

### Pictures burned

Most of these are user reports judged from the finished disc, usually with no measured image error.

| Drive | Disc | Result | Source |
|---|---|---|---|
| HL-DT-ST GH70N (NYA2) | Ritek F1 DVD-R | Measuring and burning both verified, about 0.1° on the first burn | this repo |
| HL-DT-ST GH70N (NYA2) | CMC CD-R | Use `--speed 1411`. Along-track constant checked on two grid discs | this repo |
| HL-DT-ST DVDRAM GH24NSD1 | Verbatim DVD+R AZO | The measurement disc hung at the default write speed and burned fine at 4x. Calibrated with disc-probe, and the picture came out almost perfectly aligned (user report, no measured image error) | SLJ, DIS Discord |
| HL-DT-ST GU70N (LS20) | Relabelled Ritek DVD+R (`RITEK/F16/1`, inner code `VR5F16-01294`) | Calibrated on one disc, entered the numbers in DIS, and the second disc came out with its picture (reported by the user, 4x, no measured image error) | LTVA1, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19461627) |
| MATSHITA BD-MLT UJ260AF (macOS) | RITEKF1 DVD-R | `geo` and `disexport` work, and someone has burned a picture with them | NaiveTomcat, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| MATSHITA BD-MLT UJ272 | RITEKF1 DVD-R | Preset went straight into DIS. Cross lines straight and perpendicular by eye, and a finished picture burned | domerawind, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19421274) |
| HL-DT-ST GP90NB70 | `CMC MAG. AM3` DVD-R | Clear picture from the constant-pitch preset, even at the maximum 8x (photo to come) | li-yifei, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19410771) |
| HL-DT-ST GP57EB40 | `CMC MAG. AM3` DVD-R | Burned through DIS with the preset, same outline as the design. The lowest jitter reported so far | MasterMT9, [disc-probe #1](https://github.com/Ashley-QwQ/disc-probe/issues/1) |
| HL-DT-ST GP65NB60 | Ritek DVD+RW (`RITEK/004/48`) | Use `--speed 3324` with a quadratic correction. `--ranges 10000-2290000 --chi2-abort 100` measured 24 to 58 mm, and the corrected result burned a picture, with the outermost radial lines curling slightly (user report, no measured image error) | FanJZSS, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19445201) |
| PIONEER DVR-S21 (PA01) | DVD-R (`MCC 03RG20`, authenticity unknown) | Use `--speed 22160`. The same picture burned once from an `image` ISO and once with DIS (16x CAV, using the disc-probe preset as is), neither with visible error; the DIS one may be slightly scaled. DIS fine calibration had shown no lines before | Lakida0, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19434982) |
| HL-DT-ST SP80NB80 (RC00) | DVD-R, Verbatim AZO (`MCC 03RG20`) | Use `--speed 3324` (about 1432 rpm). `geo` finished, then DIS fine calibration; the picture lined up after 5 discs in all (user report, no measured image error). Not suitable on `CMC MAG. AM3`, see below | Sliicy, [DIS #171](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/171) |
| HL-DT-ST GHB0N (JE01) | Banana DVD-R (`MCC 03RG20`) | Use `--speed 5540`. `geo` finished, and hand-tuned values burned clean rings and radial lines (user report, no measured image error). About 0.05° rms from a disc with the same inner code measured on a Pioneer DVR-S21 | dhao2001, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19438546) |
| HL-DT-ST GHB0N (1.00) | CD-R (ATIP 97:15:17) | Use `--speed 8467` (706 is CLV and can't be measured). This disc bends a lot: the correction spans 528° peak to peak, with 0.47° rms at independent checks. A picture made directly in disc-probe came out undistorted (user report, no measured image error). A DIS preset can't follow it and misses by up to 22° | HoneyDragon1016, [disc-probe #68](https://github.com/Ashley-QwQ/disc-probe/issues/68) |
| Lenovo PLDS DS8A8SH (KL31) | Off-brand DVD+R (羽毛/旭宇达) | Photo analysis had been stuck; a picture burned with the preset worked | anyezhixie, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19426856) |
| Slimtype DS8A3S (HA28, SATA to USB) | Newsmy DVD+R (`AML/003/1`, inner code `6P164`) | Use `--speed 2770`. `geo` gave 0.18° rms at independent checks with the correction; radial lines on the grid disc were straight overall, slightly wavy near the rim. It differs by 0.168° rms from a DIS photo fine calibration done on the same drive (user measurement). Read speeds of 3x and up do not work | SydneyOwl, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-20799844) |
| PLDS DU8A6SH (macOS) | UGREEN DVD+R (`MCC 004`) | Exported ISO burned by the system at 3x came out right. DIS streaming burn at 2x went wrong, cause not investigated | ShiroiTree, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| ASUS SDRW-08D2S-U | Verbatim CD-R | Use `--speed 4234`. Preset with no fine calibration, burned at the lowest speed, same outline as the original | moodyos, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19424471) |
| Lenovo Ultraslim DVD (MD00, USB) | Ritek blue CD-R (ATIP 97:24:01, inner code `80 PG8A10`) | Use `--speed 1411`. `geo` ran directly on a crosshair disc that DIS had burned as an audio track; a picture burned with the exported preset no longer showed the spiral twist (user report, no measured image error) | lh321325, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-20791605) |
| ASUS SDRW-08D2S-U (B911, Linux) | Verbatim DVD+R | `geo` plus a grid-scan correction, exported as a preset, and pictures burned with it | NO-ob, [disc-probe #6](https://github.com/Ashley-QwQ/disc-probe/issues/6) |
| Sony Optiarc AD-7201S | Memorex CD-R | Clean images only after `geo` plus fine calibration in DIS (about 15 failed discs before) | pugod124, [disc-probe #2](https://github.com/Ashley-QwQ/disc-probe/issues/2) |
| HL-DT-ST BD-RE BU40N (1.05, Linux) | Verbatim DVD+R (`MCC/004/0`) | Use `--speed 5540` with the quadratic pitch correction. Preset used in DIS as is, no fine calibration: the crosshair came out right on the first burn, with arm bends of −1.9° to +0.5° on a 600 dpi scan, and a photo burned right too | AmmarkoV, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19864687) |
| LG BH10LS30 | Ritek BD-R 12x; Ritek DVD+R 16x | Measured at 4x CAV. Burn the DIS fine-calibration target at 4x (DIS failed at 8x); the calibration line matched a straight line (user report, no measured image error). RayInk images burn fine at 8x, so the 8x limit is most likely DIS keeping up | LTVA1, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-20157099) |
| hp DVDWBD TS-LB23L (0600, USB) | RITEKF1 DVD-R | `geo` at `--speed 5540`, 0.084° rms residual. A grid disc and a finished picture burned with the preset; radial lines look straight (user report, no measured image error) | Baizinico, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-20264365) |
| Lite-On iHAS122 (ZL0C, Linux) | Maxell DVD-R (`CMC MAG. AM3`); Verbatim DVD+RW (`MKM/A02/0`); Maxell CD-RW | DVD at `--speed 11080`, CD at `--speed 2822` (8x is CLV on this drive). AM3 lined up with no fine calibration; DVD+RW lines were slightly wavy near the rim until a photo-based angle correction; CD-RW burned with cdrdao (user report, no measured image error) | nikolavel04, [disc-probe #67](https://github.com/Ashley-QwQ/disc-probe/issues/67) |

<details>
<summary>Show drives that measure but have partial or no burn reports, and combinations not recommended for now</summary>

### Measures, with burning partly shown or not yet reported

| Drive | Disc | Result | Source |
|---|---|---|---|
| Slimtype DS8A9SH | CD-R (ATIP 97:15:17) | High jitter (2.9 to 3.4°). `geo` finishes, and it calibrated with two discs (user report) | kasumikira, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19415813) |
| PLDS DS8A8SH | RITEK ARITA DVD-R | `geo` works on Windows and Linux. About 0.05° rms from the GH70N on Windows | bczhc, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| ASUS DRW-24D5MT | DVD+R (`MCC/004/0`) | `geo` finishes, rms 0.29° at constant pitch | Disappear9, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| ASUS SDRW-08U9M-U (TF01) | DVD+R (`YUDEN000/T03/0`, inner code `PSP686F`) | Use `--speed 5540`. `geo` finished, 0.32° rms at independent checks with the correction. A DIS image made with the preset burned fine on macOS with drutil (user report, no measured image error). Two grid discs failed part way on Windows (`0xC0AA0301`), cause not checked | Fachep, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-20549977) |
| HP BD-RE BU20N | Lenovo Thinkplus CD-R | Measured with WindowsNoEditor's own probe using the same method, not this tool | WindowsNoEditor, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| PLDS DU-8A5LH | POSO CD-R | Also with that probe. Fine for whole-disc calibration, not for local detail | WindowsNoEditor, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| TSSTcorp SN-208FB (CH00) | DVD-R (`RITEKF1`) | Measures very well, about 0.05° rms from our GH70N. Ordinary data discs burn fine (up to 8x), but picture discs failed repeatedly (`0xC0AA0301`, from about 0.3 MB to about 284 MiB) on three kinds of disc. Use another drive to burn pictures | Lakida0, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19435910) |

### Not recommended for now

This is the result for the reported disc and speed, and other conditions may differ.

| Drive | Disc | Result | Source |
|---|---|---|---|
| ASUS BW-16D1H-U | RITEK ARITA DVD-R; BD-R | `geo` finishes, but don't burn with its result: about 9.5° peak to peak over 27 to 54 mm | bczhc, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| PIONEER BDR-209M (8.50, BUFFALO USB enclosure) | CD-R (ATIP 97:26:66) | Can't be used to measure. Always about 9704 rpm whatever speed is asked for; jitter about 0.3 ms at the inner zone and 0.8 ms in the middle, no period found at the outer zone. The random disc itself read back correctly in every sample | KingJorjai, [disc-probe #1](https://github.com/Ashley-QwQ/disc-probe/issues/1) |
| HL-DT-ST SP80NB80 | DVD-R (`CMC MAG. AM3`) | Too noisy. `geo` stops at its second step, and asking for a lower speed doesn't slow it. This is the drive: the same disc type measures cleanly on the GP90NB70, GP57EB40 and iHAS122 | Sliicy, [disc-probe #1](https://github.com/Ashley-QwQ/disc-probe/issues/1) |
| HL-DT-ST BD-RE WH14NS40 (1.02) | DVD-R (Verbatim AZO 95101 2201-203) | CAV at about 9280 rpm after reloading the disc, and `timing` looks fine. Setting `--speed` puts it in CLV until the disc is reloaded, so `geo` needs `--speed keep`. That gave all 22 points across 25.7–54.2 mm, rms 0.29°, 0.14° with a pitch correction. Those numbers haven't been burned yet. A picture burned with someone else's numbers came out well (one disc, reported by the user) | sanitysama, [#171](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/171#issuecomment-6711804614) |
| MATSHITA UJ8B1 (user calls it ThinkPlus GP90NS60) | Ritek DVD+RW (`RITEK/004/48`) | `--speed 3324 --sectors 16` cuts jitter from about 307 µs (`--speed 5540`) to about 82 µs, but 29 to 33 mm jumped 5 to 10° locally on both runs and `geo` stopped there. Skipping that leaves 34 to 54 mm, rms 1.54°. Later the same settings ran the whole 25.6 to 54.4 mm: rms 0.54°, chi2/dof 4.2, about 1.5 with a quadratic correction ([#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19454690)) | Doctor-shengru, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19444762) |
| HP HLDS GUD0N | DVD-R (`CMC MAG. AM3`) | `geo` finishes, but rms 3.7° and single steps off by up to about 8°, so the result is not reliable | Sliicy, [disc-probe #1](https://github.com/Ashley-QwQ/disc-probe/issues/1) |

<details>
<summary>Full data: interface, cache, rotation, jitter and details</summary>

| Drive | Interface / OS | Disc | Cache | Rotation | Per-read jitter | Notes | Source |
|---|---|---|---|---|---|---|---|
| HL-DT-ST GH70N (NYA2) | SATA / Windows | Ritek F1 DVD-R | `fua` | CAV, about 2830 rpm at 4x | 0.43 to 0.55° | Ladder and burning both verified (about 0.1° on the first burn). Changes speed at about 53 mm | this repo |
| HL-DT-ST GH70N (NYA2) | SATA / Windows | CMC CD-R | `fua` | CAV. Use `--speed 1411` (about 2080 rpm). `--speed 2822` (3226 rpm) completes about 0.2 ms late past 49.8 mm and can't be used | 0.5 to 0.76° | CD ladder works. On this path (IMAPI burn, READ(12)) the along-track constant is about 206 frames, checked on two grid discs (+0.6 frames left on the second). This batch has a pitch wave of about 0.45° peak to peak | this repo |
| MATSHITA BD-MLT UJ260AF (1.01) | USB 3.0 / macOS ([discprobe-macos](https://github.com/NaiveTomcat/discprobe-macos)) | RITEK RiDATA printable DVD-R (MID `RITEKF1`) | `fua` | CAV, 2364 rpm | 0.65 to 0.87° | `geo` and `disexport` work, parameters in [#87](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/87), and someone has burned a picture with them. 0.13° rms from our GH70N Ritek F1 result over 25 to 58 mm (within ±0.2° past 30 mm). FUA re-reads always take two turns. SET CD SPEED to 4x doesn't change speed. `--sectors 16` recommended | NaiveTomcat, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| MATSHITA DVD+-RW UJ8B1 (D.03, user calls it ThinkPlus GP90NS60) | Windows, interface not reported | Ritek ExcellentX DVD+RW 4X (`RITEK/004/48`), random data | `fua` | CAV: about 4691 rpm with no `--speed`, about 2354 rpm with both `--speed 3324` and `--speed 5540` | 2.79 to 9.81° at 4691 rpm; 1.50 to 6.06° at 2354 rpm (106 to 429 µs), 0.79 to 4.84° with `--sectors 16` (56 to 342 µs) | Not recommended for measuring. Jitter when `geo` starts: 307 µs with `--speed 5540`, 82 µs with `--speed 3324 --sectors 16`, 192 µs with `--speed 5540 --sectors 16`, all at the same rpm, so 3324 is better on this drive. `--speed 5540 --reps 32` finishes, but with rms 2.68° and about 1.7° uncertainty, and 28.9 to 32.7 mm jumps from +5° to −8°. `--speed 3324 --sectors 16` stopped after a 10° miss at LBA 358368 (about 31.8 mm). The same stretch failing twice doesn't look like random noise; the cause wasn't found and there was no reburn to compare. Skipping it with `--ranges 450000-1950000` [finishes](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19444762), covering 34.22 to 54.39 mm with 0.59° uncertainty, rms 1.54° and chi2/dof 4.9, and LBA 1949984 is still 3° off. In 34 to 54 mm that is about 0.2° rms from FanJZSS's GP65NB60 result on the same kind of disc, within the uncertainty.. Later `--speed 3324 --sectors 16` ran the whole 25.6 to 54.4 mm: rms 0.54 to 0.63°, chi2/dof 4.2 to 5.0, about 1.4 to 1.5 with a quadratic correction, and a book under the drive made no difference beyond noise ([#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19454690)) | Doctor-shengru, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19444762) |
| MATSHITA BD-MLT UJ272 (1.02) | USB 2.0 adapter / Windows | RiDATA silver DVD-R (`RITEKF1`, PW104), random data | `fua` | CAV, 2364 rpm (`--speed 5540`) | 0.61 to 0.80° | `geo` finishes, rms 0.28° at constant pitch, about 0.15° rms from the GH70N here. The preset went straight into DIS with no further calibration; cross lines came out straight and perpendicular (by eye, no measured error), and a finished picture was burned too. Photo calibration had never worked before With calibration data from Lakida0 (2295104 sectors) [the disc closed normally](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19440415); 4x was set but it burned at 2x throughout, and the grid and text came out clear (user report). On BD-R (MID `RITEK (000)`, reported as BD-ROM) it reads at constant linear velocity, so [`timing` finds no CAV](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19440933): about 1.6x by default or at 3324, about 2.1x at 8990 and 26974, and `--cav` has no effect. Ritek mini DVD-R (`RITEKG04`): a 700000-sector measuring disc, `geo` covering 24.44 to 36.02 mm, and a 713936-sector preset in DIS [burned a picture](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19442161) at 2x, with the vertical line and F slightly bent and very small text readable (user report). The same drive on Ritek e-series DVD-R (`RITEKF1`): `geo` 22 steps, rms 0.219°, chi2/dof 1.34, [about 0.1° rms from the RiDATA preset](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19442592) (about 0.35° peak to peak) and about 0.07° rms from the GH70N here, all within the uncertainty. A preset refitted with `disexport --sectors 2297888` on RiDATA (`RITEKF1`) [closed normally](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/183#issuecomment-6690200194), at an actual 4x with a normal picture (user report, one disc, drive not stated). The 608 sectors fewer than 2298496 are overhead for closing the disc (TBO 592 plus BSGA 16), as [the DIS author explains](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/183#issuecomment-6691519009). | domerawind, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19421274) |
| HL-DT-ST GP65NB60 (PF00) | USB / Windows | Ritek ExcellentX DVD+RW (`RITEK/004/48`), random data | `fua` | CAV: 2355 rpm with no `--speed`, 1432 rpm with `--speed 3324`, 3596 rpm with `--speed 11080` | 0.23 to 0.29° at 1432 rpm (26 to 34 µs), 0.53 to 0.65° at 2355 rpm, 1.07 to 1.12° at 3596 rpm | Very low jitter in degrees, so `--speed 3324` is recommended. Phases at 1432 and 2355 rpm agree within 0.17°. At 3596 rpm they differ by up to +0.97° near 52 mm. A disc with a burned calibration pattern couldn't be read, so use random data. `geo` finished 22 steps (`--speed 3324`) with rms 0.61° and chi2/dof 10.8 at constant pitch, and 0.078° and 0.20 at quadratic pitch, so the pitch on this disc drifts slowly and needs a correction. A calibration pattern burned at 2.4x with the corrected preset shows radial lines only slightly off by eye, after a dozen manual attempts before just to see them With a CD-RW (AnyBurn 10x): `disexport --along-track-frames -100` is about 2 frames from DIS fine calibration, and the radial lines look straight (user report). Both show a step of about 0.2 mm near 33 to 34 mm (rough, from photos). Later, `--speed 3324 --ranges 10000-2290000` stopped in the inner area (fit error ratio 27). With `--chi2-abort 100` it finished 22 steps covering 24.20 to 58.09 mm, with rms 0.951° and chi2/dof 26.2 at constant pitch, and 0.092° and 0.27 at quadratic. [A picture burned with the quadratic correction](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19445201), with the outermost radial lines curling slightly (user report). | FanJZSS, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19445201) |
| HL-DT-ST GP90NB70 (1.00, IO-DATA external) | USB / Windows | VHR12JP53SV4 DVD-R (MID `CMC MAG. AM3`), random data | `fua` | CAV, 2355 rpm (`--speed 5540`) | 0.25 to 0.28° (18 to 20 µs) | Very low jitter. `geo` (22 steps) and `disexport` work. Constant pitch gives rms 0.38° and quadratic pitch 0.087°, so the pitch on this disc drifts slowly. The user's [follow-up](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19410771) reports a clear picture from the constant-pitch preset, even at the drive's maximum 8x write speed (photo to come, no quantitative image-error measurement yet). FUA re-reads take three turns | li-yifei, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| ASUS BW-16D1H-U (E116) | USB / Windows, Linux | RITEK ARITA DVD-R, random data; BD-R | `fua` | DVD: CAV, 9204 rpm (requests for 2770 and 5540 don't slow it). BD-R: about 9705 rpm at inner and middle zones, about 1655 rpm at the outer zone, unstable on the first run, judged mixed | about 200 µs at every speed (DVD 10 to 14°, BD-R 2 to 15°) | `geo` finishes, but **don't burn with its result**. Against the geometry of the same batch as [#53](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/53), it is off by about 9.5° peak to peak over 27 to 54 mm (+7.7° at 54 mm), which fits a completion-time jump of about 0.2 ms past 50 mm bczhc's [report](https://gist.github.com/bczhc/0323c1762b0d47a46b59159a83353703): `SET CD SPEED` is accepted but the speed doesn't change, and `SET STREAMING` is rejected (5/24/00). DVD-RW stays at about 4840 rpm with 4.8–7.0° jitter. Teardown posts say it's a Pioneer BDR-209 (not readable over SCSI, not measured). Use another drive to measure; it can still burn. On BD-R, asking for 5540 gives [constant linear velocity](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19441086), about 2x. | bczhc, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| PLDS DVD-RW DS8A8SH | SATA-to-USB / Windows, Linux ([bczhc/disc-probe](https://github.com/bczhc/disc-probe)) | RITEK ARITA DVD-R, random data | `fua` | CAV, 2388 rpm | Windows 0.52 to 0.88° (36 to 61 µs), Linux 1.37 to 1.62° (96 to 113 µs) | Laptop drive about 15 years old. `geo` works on Windows (22 points, rms 0.21°), about 0.05° rms from our GH70N and 0.02 to 0.23° from bczhc's photo calibration ([#53](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/53)) at 5 points. `geo` also works on Linux, 0.33° rms from the GH70N (about −0.85° at 27 mm) | bczhc, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| Lenovo PLDS DVD-RW DS8A8SH (KL31) | USB 3.0 / Windows | Off-brand DVD+R (羽毛/旭宇达), random data | `fua` | CAV, 2389 rpm (`--speed 5540`) | 1.18 to 2.53° (56 to 120 µs) at the default speed | `geo` finished all 22 steps, with a constant-pitch rms of 0.178° and chi2/dof 0.82, so no higher-order correction is needed. Max preset conversion error 0.001°. Photo analysis had been stuck, and a picture burned with this preset worked (user report, no measured image error) | anyezhixie, [DiscImageStudio [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107)](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19426856) |
| Slimtype DVD A DS8A3S (HA28) | SATA to USB / Windows | Newsmy DVD+R (`AML/003/1`), random data | `fua` (2 turns, 66.6 ms) | CAV throughout: about 1798 rpm at 1x, 2x and 2.4x, 2315 rpm at 3x and 4x, 3458 rpm at 6x and 8x | 0.30 to 0.74° at 2x | Use `--speed 2770` (2x). Mean phases from two `timing` runs differ by at most 0.262°. `geo` took about 46 minutes: constant-pitch rms 0.451°, then 0.180° at 17 held-out points with the correction, 0.446° at worst (at 55 mm). From 3x up the fixed-spot jitter stays under 0.8°, but the phase scatters by 19 to 103° when the reads alternate between two places, so those speeds do not work. The drive vibrates a lot; hold it down first | SydneyOwl, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-20799844) |
| ASUS SDRW-08U9M-U | USB / Windows | RITEK ARITA DVD-R, random data | `fua` | CAV, 2355 rpm | 0.79 to 1.08° (56 to 76 µs) | Its 5 phases differ from the same disc on the DS8A8SH by −0.23, +0.25, −0.67, −0.05 and −0.04°. For `geo`, see Fachep's DVD+R in the table above. On DVD-RW, `--speed 2770` gives about 1432 rpm with 0.69° jitter, so it does respond (bczhc's report). | bczhc, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| HP BD-RE BU20N (LG OEM, 0403) | USB / Windows, with WindowsNoEditor's own probe | Lenovo Thinkplus CD-R 80 min | reads far away first, READ CD single sector | CAV, 1241 rpm (`0x0583`), 2482 rpm (`0x0B06`) | about 0.45° at 1241 rpm (about 60 µs), about 1.3 to 3.0° at 2482 rpm | Measured with a different tool using the same method. Found a seam of about +0.2 mm along the track near sector 65,600 | WindowsNoEditor, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| Sony Optiarc AD-7201S (1H9K) | Windows | Memorex CD-R (ATIP 97:15:17), random data | `fua` | CAV, 2168 rpm (`--speed 2822`) | 0.61 to 0.68° (47 to 53 µs) | `geo` finished 36 steps, rms 0.51° with constant pitch and 0.35° with quadratic. A few points are far off, cause unknown. Along-track constant not yet measured. After `geo`, fine calibration in DIS gave clean images, after about 15 failed discs before. On DVD-R (`CMC MAG. AM3`) it runs at about 7514 rpm even when asked for 4x or 2x, with 1.7 to 2.1° jitter and a worse inner zone, and rms 0.51° at constant pitch, 0.41° at quadratic | pugod124, [disc-probe #2](https://github.com/Ashley-QwQ/disc-probe/issues/2) |
| Slimtype DVD A DS8A9SH (EA16) | Windows | CD-R (ATIP 97:15:17) | `fua` | CAV, about 2033 rpm | 2.9 to 3.4° (238 to 275 µs) | `geo` finished 36 steps, chi2/dof 2.75, with some later points 1 to 2° off. Either constant pitch isn't enough or it's the jitter; not separated. Calibrated with two discs (user report, no measured image error) | kasumikira, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19415813) |
| HL-DT-ST SP80NB80 (RC00) | USB / Windows | DVD-R (MID `CMC MAG. AM3` as read on the HP) | `fua` (about 200 ms, 8 turns) | CAV, 2355 rpm | about 236 to 1714 µs (3 to 24°) | Too noisy, and `geo` stops at its second step. `--speed 3324` doesn't slow it down and the noise is worse (723 to 3368 µs), so it isn't suitable | Sliicy, [disc-probe #1](https://github.com/Ashley-QwQ/disc-probe/issues/1) |
| HP HLDS GUD0N (SD03) | internal / Windows | DVD-R (MID `CMC MAG. AM3`) | `flush` | Unstable at the default speed (mixed, CLV); CAV, 2401 rpm with `--speed 3324` | 3.0 to 3.3° (206 to 228 µs) at 2401 rpm | The latest `geo` finished all 22 steps, but with rms 3.7°, chi2/dof 9.4 and single steps off by up to about 8°, so the result is not reliable | Sliicy, [disc-probe #1](https://github.com/Ashley-QwQ/disc-probe/issues/1) |
| HL-DT-ST GP57EB40 | Windows | DVD-R (MID `CMC MAG. AM3`), random data | `fua` | CAV, 2355 rpm | 0.11 to 0.16° (7.5 to 11 µs) | The lowest jitter reported so far. `geo` finished all 22 steps, with a constant-pitch rms of 0.78° and quadratic 0.53°; three steps are noisier than the rest. u and v almost match li-yifei's result on the same disc type from a GP90NB70 (179792.143 against 179792.142, 5.5374125 against 5.5374129). Preset conversion error is at most 0.366°, rms 0.086°. A picture burned through DIS with the preset came out clean, with the same outline as the design ([photo](https://github.com/Ashley-QwQ/disc-probe/issues/1#issuecomment-6672481372), user report, no measured image error) | MasterMT9, [disc-probe #1](https://github.com/Ashley-QwQ/disc-probe/issues/1) |
| PLDS DVD±RW DU-8A5LH | Windows, with WindowsNoEditor's own probe | POSO CD-R 80 min (ATIP 97:27:18) | reads far away first, READ CD | CAV, 2032 rpm (`0x06E4`); not constant at `0x0583` | median per-step σ 0.47° | Ladder residual rms 0.73°. Against the BU20N on the same disc, the geometry matches apart from an along-track constant of about 25 frames. When this drive reads, some sectors complete a fixed 0.5° or so early or late. The same disc doesn't show it on the HP, so it comes from this drive's reading, not the disc: fine for whole-disc calibration, not for local detail. | WindowsNoEditor, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| ASUS DRW-24D5MT (1.00) | Windows | DVD+R (MID `MCC/004/0`), random data | `fua` | CAV: 2353 rpm with `--speed 5540`, 4747 rpm by default and with `--speed 11080` | 0.49 to 0.55° at 2353 rpm (35 to 39 µs), 0.78 to 0.98° at 4747 rpm | Phases agree within 0.4° across the two speeds. `geo` finished 22 steps, rms 0.29° at constant pitch and chi2/dof 2.35 | Disappear9, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| ASUS SDRW-08D2S-U | USB / Windows | Verbatim CD-R | `fua` (2 turns, 57.4 ms) | CLV at about 4x with `--speed 1411`; CAV, 2090 rpm with `--speed 4234` | 0.19 to 0.28° (15 to 23 µs) at 2090 rpm | `geo` finished all 36 steps (`--media cd --speed 4234`), with a constant-pitch rms of 0.485°. The `disexport` preset was imported into DIS through `disc-presets.json` and used with no fine calibration. A picture burned on the same drive at its lowest speed came out with the same outline as the original ([photo](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19424471), user report, no measured image error). The disc is thin and nearly transparent, so it shows best lit away from the mirror reflection | moodyos, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| Lenovo Ultraslim DVD (MD00) | USB / Windows | Ritek blue CD-R (ATIP 97:24:01) | `fua` on data tracks, a far read first on audio | CAV, about 2090 rpm (`--speed 1411`) | 0.56 / 0.47 / 0.35° at the inner / middle / outer zone of a data track | `geo` rms was 0.14 to 0.15° on the data track and 0.096° on the audio track, 36 steps each. The first data run failed the start/end check (`changed`); repeating it on the same disc passed. The DIS parameters from the two methods differ by an along-track shift of about 109 frames, which matches the roughly 22° twist in the crosshair photo. The READ CD offset was not measured separately | lh321325, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-20791605) |
| ASUS SDRW-08D2S-U (B911) | USB / Linux (bczhc's port) | Verbatim DVD+R (hub code `ZE0460-DVR-T47D`) | not reported | not reported | not reported | `geo` plus a grid-scan correction, exported as a preset with a max conversion error of 0.118°, and pictures burned with it (user report, no measured image error); another Verbatim preset did not work on this disc. Preset and photos in [DiscImageStudio #140](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/140) | NO-ob, [disc-probe #6](https://github.com/Ashley-QwQ/disc-probe/issues/6) |
| PLDS DVD-RW DU8A6SH | macOS ([discprobe-macos](https://github.com/NaiveTomcat/discprobe-macos)) | UGREEN DVD+R (MID `MCC 004`, ring `PR25014-P16`), random data | `fua` | CAV, 1796 rpm (`--speed 4155`; 2x and 3x are the same step, `geo` stops at 4x) | about 0.68 to 0.83° | `geo` finishes 22 steps, rms 1.45°; a noisy band at 51.4 to 52.8 mm, not fully repeatable, and 0.21° without it, with u and v almost unchanged. About 0.15° rms from zhajial's DIS photo calibration of the same disc ([DiscImageStudio #132](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/132)). An exported ISO burned by the system at 3x came out right; DIS streaming burn at 2x went wrong, cause not investigated | ShiroiTree, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| PIONEER DVD-RW DVR-S21 (PA01) | Windows, interface not reported | DVD-R labelled Verbatim, outer packaging SOKCK, which the user thinks may be counterfeit; authenticity unknown (MID `MCC 03RG20`, ring `111102-S1`), random data | `fua` | CAV, about 4747 rpm (`--speed 22160`, 16x) | 0.54 to 0.70° (19 to 25 µs) | `geo` finished all 22 steps, constant-pitch rms 0.188°, chi2/dof 0.97. The same picture burned once from an `image` ISO and once with DIS (16x CAV, using the disc-probe preset as is), neither with visible error; the DIS one may be slightly scaled (user report, no measured image error). Before this, three rounds each of DIS coarse and edge calibration, and fine calibration showed no lines A RiDATA disc from the same box as the UJ272 row, using domerawind's preset directly at 16x, gave straight, perpendicular reference lines (user report). DIS 1.4.1 and 1.4.2 report a failed close on both this drive and the UJ272, though the picture is complete. The preset had 2298496 sectors, more than a blank can take (a blank RITEKF1 reports 2297888 in `info` on the GH70N). The UJ272 closes normally with 2295104; there is no reburn result from this drive yet. [DIS #183](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/183#issuecomment-6691519009) found that the extra 608 sectors are overhead for closing the disc (TBO 592 plus BSGA 16), and on `RITEKF1` a preset refitted to 2297888 [closed normally](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/183#issuecomment-6690200194) (the report in the UJ272 row). `--speed 5540` does slow it to about 2354 rpm. | Lakida0, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19434982) |
| HL-DT-ST SP80NB80 (RC00) | Windows | Verbatim DVD-R AZO 95101 2201-203 (MID `MCC 03RG20`), random data | `fua` | about 1432 rpm (`--speed 3324`) | not reported | `geo` finished, constant pitch rms 0.43°, chi2/dof 4.79, quadratic pitch 0.33°, 2.95. Then DIS fine calibration; the picture lined up after 5 discs in all (user report, no measured image error). On `CMC MAG. AM3` the same drive was too noisy, see the earlier entry | Sliicy, [DIS #171](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/171) |
| HL-DT-ST BD-RE WH14NS40 (1.02) | SATA / Windows | Verbatim DVD-R AZO 95101 2201-203, random data | `fua` | CAV at about 9280 rpm after reloading the disc. `--speed 1411`, `3324` and `5540` all gave CLV, which stayed even with no `--speed` until the disc was reloaded | 0.22–0.49° (3.9–8.9 µs) | `geo --speed keep` finished all 22 points across 25.7–54.2 mm in 2:35, rms 0.29°, chi2/dof 2.41, uncertainty 0.20°; rms 0.14° with a quadratic pitch correction. The drive dropped to about 5913 rpm at point 4 and stayed there, with no failed reads and no visible shift in the result. Not burned yet. At the default 5540 kB/s the drive went into CLV (about 3178 rpm) and `geo` got only 6 unusable points | sanitysama, [#171](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/171#issuecomment-6711804614) |
| HL-DT-ST GHB0N (JE01) | SATA / Linux (bczhc's port) | Banana blue DVD-R GSD-B-401 (MID `MCC 03RG20`, inner code `111102-S1`), random data | `fua` | CAV, 2361 rpm (`--speed 5540`) | 0.54–0.56° (38–39 µs) | `geo` finished, constant pitch rms 0.176°, chi2/dof 0.90. About 0.05° rms (0.17° peak to peak) from Lakida0's disc with the same MID and inner code, measured on a Pioneer DVR-S21. The user saw slight wiggles and hand-tuned the values, and the radial lines came out straighter by eye; the tuned values are about 0.08° rms from `geo`, within the measurement uncertainty | dhao2001, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19438546) |
| HL-DT-ST GU70N (LS20) | USB to SATA with extra 12V power / Windows 11 | Relabelled Ritek DVD+R (MID `RITEK/F16/1`, inner code `VR5F16-01294`), random data | `fua` | CAV, about 2293 rpm (the same with no `--speed` and in default `geo`) | 0.58 to 0.85° (42 to 62 µs) | `geo` finished 22 rungs over 25.7 to 54.3 mm: rms 0.22°, chi2/dof 1.15, uncertainty 0.16°. A picture burned from the preset in DIS came out, at 4x | LTVA1, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19461627) |
| TSSTcorp CDDVDW SN-208FB (CH00) | Windows, interface not reported | Ritek e-series DVD-R (MID `RITEKF1`, PW104), random data written on another drive | `fua` | CAV, about 2351 rpm (`--speed 5540`) | 0.48–0.58° | `geo` finished all 22 steps, rms 0.097°, chi2/dof 0.27; 0.129°, 0.49 when requesting 8x, about 0.03° rms between the two. About 0.05° rms from our GH70N on Ritek F1 (0.17° peak to peak). The same kinds of disc burned fine with ordinary data, up to 8x (user report), but failed with pictures: four RITEKF1 discs with DIS streaming and an ISO stopped near 0.3 MB; RiDATA at 4x near 284 MiB and another DVD at 4x near 270 MB (`0xC0AA0301`). The RiDATA and that other DVD burn fine on the Pioneer | Lakida0, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19435910) |
| HL-DT-ST BD-RE BU40N (1.05) | Linux, SG_IO (no root) | Verbatim 4.7 GB 16x DVD+R (MID `MCC/004/0`, 2295104 sectors) | not reported | CAV, 2380 rpm (`--speed 5540`); the default speed was noisy | about 0.12° (5.5 µs) | `geo` readable range 25.64 to 54.255 mm, constant-pitch rms 0.329°, chi2/dof 3.14, check points drifted at most −0.175°. `tools/geo_polyfit.py` quadratic correction (1.32° peak to peak), then `disexport`: within 0.004° of the measured map over the measured range, up to 1.24° off when extrapolated to 24 to 58 mm. Preset used as is with the DIS 1.6.0 Linux CLI, burned with growisofs at the default speed (about 5 to 8x): crosshair arm bends −0.9°, +0.4°, +0.5° and −1.9° on the scan, no sign of the roughly 116° one-ECC-block twist; a photo came out right too. An earlier burn with textbook values (24 / 58 mm, constant pitch) showed no picture | AmmarkoV, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19864687) |
| LG BH10LS30 | Windows, interface not reported | Ritek BD-R 12x; Ritek DVD+R 16x | not reported | CAV (4x) | not reported | `geo` and `disexport` worked on BD-R. The DIS fine-calibration target failed to burn at 8x (nothing was written) and burned at 4x on the same disc; the calibration line matched a straight line (user report, no measured image error). The `--split` measuring image and RayInk images burn fine at 8x. DVD+R calibrates at 4x CAV with the same precision | LTVA1, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-20157099) |
| hp DVDWBD TS-LB23L (0600) | USB / Windows 11 | RITEKF1 DVD-R, random data burned at 4x with IMAPI (2295104 sectors) | `plain` (plain and FUA reads both take about two turns; FUA gains nothing) | CAV: about 3600 rpm by default, about 2380 rpm at `--speed 5540`. The drive reports `pure_cav=false`, but the measured inner/outer period ratio is 1.00002 to 1.0049 | phase 0.12 to 0.41° (8 to 23 µs); interval period 3.8 to 8.9°, raised by occasional 144 to 185 ms slow reads | `geo` 25 steps, 24.49 to 57.71 mm, cubic-pitch rms 0.084°, chi2/dof 0.20, uncertainty 0.121°, pitch nearly constant; check-point rereads drifted at most 0.047°. A grid disc and a finished picture burned with the preset (2297888 sectors); radial lines look straight. The interval-period jitter is high but phase and `geo` are fine, so don't rule a drive out on that number alone | Baizinico, [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-20264365) |
| Lite-On iHAS122 (ZL0C) | Linux Lite 7.6 (kernel 6.8) | Verbatim DVD+RW (`MKM/A02/0`); Maxell DVD-R (`CMC MAG. AM3`); Maxell CD-RW (ATIP 97:10:00) | not reported | DVD: CAV at `--speed 11080` (about 4750 rpm) and 22160, CLV at lower speeds. CD-RW: CLV at 1411 (8x), CAV at 2822 (3438 rpm) and 4234 | DVD+RW 0.6 to 0.7°; AM3 0.35 to 0.8°; CD-RW 0.25 to 0.76° | `geo` at the CAV speeds: DVD+RW 24.49 to 57.56 mm, rms 0.47°, chi2/dof 5.8, 0.10° after the pitch correction; AM3 24.49 to 57.47 mm, rms 0.53°, chi2/dof 6.6, 0.19° corrected; CD-RW 25.68 to 57.61 mm, rms 0.45°, 0.18° corrected, but 38.98 to 39.57 and 49.38 to 49.85 mm were never measured (two discs, every speed, fresh random data), and the picture showed nothing there after interpolating across them. DVD burned with growisofs, CD with cdrdao (Mode 2 Form 1 toc) | nikolavel04, [disc-probe #67](https://github.com/Ashley-QwQ/disc-probe/issues/67) |

</details>

Linux support was first ported by bczhc ([bczhc/disc-probe](https://github.com/bczhc/disc-probe)) and is now part of this repository. NaiveTomcat ported it to macOS: [NaiveTomcat/discprobe-macos](https://github.com/NaiveTomcat/discprobe-macos) (GPL-3.0-or-later). The release includes a signed, notarized universal helper, so you don't need to compile anything.

</details>

## Using it by hand

<details>
<summary>Walkthrough, next-step hints, drive letters, result paths, common options, Tab completion, language, games and local files</summary>

The hints, progress and animation below only appear when stdout is a terminal. Pipes, redirects and scripts get essentially the same output as before, and result files keep their format. To turn them off in a terminal, set `DISCPROBE_PLAIN=1`.

- Walkthrough: The first `guide` offers one: Enter or `y` shows it, `n` skips it, and it only asks once. Someone with real results already isn't asked. `python -m discprobe tutorial` shows it any time.
- Guided console: `python -m discprobe menu` opens a full-screen steps view; running `python -m discprobe` with no arguments opens it too. It plays the same opening disc animation as `guide`, and progress animations and the wait-time games are unchanged. Use the arrow keys to choose a step, Enter to open it, `r` to run, `e` to edit the command, `c` to copy, `:` to search all commands and `?` for the keys. The picture step is a form: drop a picture into the window, and Tab completes paths. It uses only what Python ships with, so there is no new dependency. A terminal without keys falls back to a numbered menu; pipes and `DISCPROBE_PLAIN=1` print the text steps instead.
- What to run next: `guide` shows which steps are done and prints the next command, without touching the drive. Running `python -m discprobe` with no arguments opens the guided console (`menu`); in a pipe or a script it still prints the old hint output. Once there's a picture ISO, it also explains how to look at the disc and what to do about what you see. `info`, `timing`, `geo`, `random`, `image` and `disexport` also end with the next command, and `timing`, `geo`, `random` and `image` list your progress before it. `timing` adds a verdict: try another speed if it isn't CAV or above about 2° of jitter, and above about 5° the drive is probably not suitable. These limits come from the reports table and aren't exact. A `geo` that stops gets advice based on why it stopped. Without an automatic correction, a completed run with chi²/dof above 2 also compares constant and quadratic pitch when the comparison tool is available.
- Drive letter: `list` shows the drives. At a terminal you can leave out `--drive`: with one drive it's used, with several you're asked.
- Result paths: `--geo` also takes a result folder, `pick` to choose, or `latest`, which skips simulated runs and runs that stopped early. If a newer measurement has an incomplete or unvalidated angle correction, `--geo latest` stops and asks you to measure again or name a run. Results now say when they stopped early; older ones can only be judged by under 8 rungs or chi²/dof above 25, so one that stopped after 8 rungs can't be told apart. `results geo` lists past runs, and `results geo --latest` prints one folder for scripts.
- `--sectors` means three things: In `timing` and `geo` it's sectors per read; `16` reads a whole DVD ECC block. In `random` it's how much to burn. In `disexport` it's the disc's capacity, and DiscImageStudio takes the same number. `info` prints a value and where it came from; go by the one from a blank disc.
- `--speed` takes kB/s or a multiple like `4x`, counted from the 1x of `--media`. DVD: `2.4x` = 3324, `4x` = 5540 (the `geo` default), `8x` = 11080. CD: `8x` = 1411 (the default), `16x` = 2822, `24x` = 4234. Lower is usually quieter, but not every drive changes speed, so check the rpm that `timing` prints.
- `--ranges` takes LBA ranges `a-b,c-d`. The default, 1–98 % of the recorded area, suits most discs. Leave out an area where `geo` keeps stopping or where the speed jumps. Widen it for more radius if the drive reads that far cleanly; on a GP65NB60 that removed the outer error. `info` shows the last LBA.
- CD and DVD: The steps are the same, with `--media cd` on each command. At a terminal, a CD with DVD settings gets a question first, and an empty tray is reported straight away. `disexport` follows the `--geo` result, so its `--media` is only a check.
- When something goes wrong part way: If the tray opens or the disc is taken out or changed during a measurement, `timing` and `geo` stop at once, say why and exit with code 1. What was measured is kept and marked as stopped early, and `--geo latest` won't use it. If an ISO write is interrupted, the unfinished file is removed; where nothing could clean up, such as a closed window, `guide` still won't take it for finished.
- Tab completion: `python -m discprobe completion install` sets it up for PowerShell, bash or zsh: it writes a script to your home folder and adds one line to your shell's startup file, and `completion uninstall` takes both out. The current window doesn't have it until you open a new one or run the line it prints. In PowerShell, Tab on a `discprobe` line opens a list with what each option takes; elsewhere Tab is unchanged. Pressing Tab never starts Python, because the commands and options are written into the script, so install again after an update. Other `python` commands still complete paths, but in bash and zsh it replaces any completion those shells had for `python`.
- Language: At a terminal it follows the system, so a Chinese system gets Chinese help, hints and measuring output. Choose with `--lang zh` or `--lang en` anywhere on the command, or `DISCPROBE_LANG=zh`. Pipes, redirects and `DISCPROBE_PLAIN=1` stay English and ignore `DISCPROBE_LANG`; only `--lang` on the command itself changes them. Result files are never translated.
- Progress: `timing` and `geo` show a bar, the current stage, the time spent and the time left. A narrow window drops parts instead of wrapping. ISO writers use the same line, following the file's real size. Ctrl+C keeps what was measured and says where it is. In Windows Terminal and other terminals that support it, the tab and the taskbar button show the progress too. In a wide window the `timing` and `geo` line also has a small graph of the last 12 read times.
- Measured lines: At a terminal, the Zone and Target lines of `timing` are aligned in columns. Pipes and scripts get the same bytes as before.
- Games: While measuring, press `g` to open one under the progress line, `n` for the next and `q` to close it. Snake: arrows or WASD steer, `r` plays again. Fill the Disc: blocks fly in from the right and stack on the left, up and down move them, right spins, left drops, and a full column clears. Merge Sectors: arrows slide, equal blocks merge and double (`2K`, `4K` and so on), and the board carries over to your next wait. Sudoku: arrows move, digits fill in, `0` or space clears. With 30 s to 2 minutes left when it first comes up it's 4×4, with more it's 6×6 (2×3 boxes), and under 30 s there's none. Measuring output keeps printing above them. They don't exist until you press `g`, and never appear in pipes, with `DISCPROBE_PLAIN=1` or with `--no-animation`.
- Local files: Besides `results` and the images you make, the tool writes two small files in `%LOCALAPPDATA%\disc-probe\` (`~/.local/state/disc-probe/` elsewhere): `games.json` holds the Merge Sectors board, written only when the progress line closes, and `tutorial_offered` remembers that the walkthrough was offered. Tab completion's own files are described above. All of these are safe to delete.

The progress line and the games have no background thread, because one could delay the completion timestamps. They're drawn on the main thread during the random pause before each timed read, and the drawing time comes off that pause. On the simulated drive, the same seed gives identical summaries and events with or without them. The games work the same way: keys, moves and drawing all happen in that pause, only changed cells are drawn, and each has its own random generator. On the simulated drive, playing all four also leaves summaries and events identical. The animation still draws at most 8 frames a second, like the earlier progress line, though a colour frame writes more bytes. `timing` was compared with that earlier line on a real drive: the difference with and without it (0.01–0.20°) matched the difference between repeats (0.02–0.23°). The new animation, the games and `geo` haven't been compared yet, so add `--no-animation` or use a pipe if you want to rule them out, and don't play during a measurement that matters.

`timing` and `geo` raise the process to high priority while measuring. Before 2026-11-06 this always failed on 64-bit Python, so earlier real measurements on 64-bit Python ran at normal priority, including the comparison above. Reports made with this tool on Windows probably did too; ports and other probes may differ. The effect of high priority on jitter hasn't been compared yet. On Linux it uses `SCHED_FIFO` real-time scheduling pinned to one CPU, falling back to `nice -20`.

The opening screen of `guide` is a disc catching the light. Windows Terminal, Ghostty, WezTerm, kitty and the Claude desktop app's terminal draw block characters themselves, so there it's a disc of half-block pixels, dyed further out as the steps get done, with a line-style progress bar (UTF-8 needed). It falls back from that to true colour to 16 colours to plain text, and a small window gets the title alone. The turning disc on the progress line is decoration, not the real speed. Other terminals, such as Windows' old console window, get 7-bit ASCII by default, so no code page or font can break it; `DISCPROBE_UNICODE=1` asks for finer glyphs by hand. `NO_COLOR` turns off colour only; `--no-animation`, `DISCPROBE_NO_ANIMATION=1` and `CI` turn off animation. Details are in the [manual](docs/MANUAL.en.md#using-it-by-hand).

</details>

## Another way to use it: timing plus fine calibration

If the timing result isn't perfect, you can use it just to get close, then finish with the image method in DiscImageStudio. pugod124 had failed on about 15 CDs and got clean images this way. See [disc-probe #2](https://github.com/Ashley-QwQ/disc-probe/issues/2#issuecomment-6650565706).

<img src="docs/showcase/pugod124_cd.jpg" width="60%" alt="pugod124's CD-R, burned after geo and then fine calibration in DiscImageStudio">

*A Memorex CD-R burned this way by pugod124, cropped to the disc.*

## Limitations

Discs with the same MID can still differ: two `CMC MAG. AM3` discs differ by about 0.7% in track pitch. Someone else's preset may not fit, so measure your own batch.

Drives vary a lot. A drive that isn't CAV, or has a lot of jitter (200 µs, for example), may give a geometry you can't use, so run `timing` first.

Fast reads near the outer edge can mislead. At 3226 rpm the GH70N finishes CD reads about 0.2 ms late past 49.8 mm, which looks like a change in geometry. The effect is gone at lower speed.

So far we have only burned pictures ourselves on the GH70N. Results for other drives come from timing comparisons and burns by a few users.

On a data CD, measure the along-track offset with photos of a target disc or with a grid disc. The 206-frame value applies only to the GH70N with an IMAPI burn and READ(12) reads. CMC CD-R also drops about 0.4° near 33 mm, possibly a seam from burning, which we are still checking.

`geo` measures DVD and CD with the angle ladder; a Blu-ray drive often reads at a constant linear speed (CLV), so `geo --media bd --bd-zones 25` times one rotation per zone instead. That gives the radii only; the angle can be 100 or more turns off, so do not burn a picture from it. Try `--speed 17980` (4x) first: once the disc reads at a constant rpm (CAV), `disexport` turns the result into a DiscImageStudio Blu-ray preset.

**The Blu-ray route is experimental: it gives the shape of the spiral, not its scale.** The timing pins the curvature, the capacity and the speed, but the track pitch is still the 0.3200 um prior and the inner radius rides on a timing offset the fit cannot see (1.43 um per microsecond of read overhead), so the final scale has to come from the disc itself, off a calibration disc. **Do not burn a picture from a preset made by timing alone.** On one real BD-R, the timing preset and a burn-verified preset for the same media agreed to 4 um at the rim and differed by 106 turns of angle -- a spiral of a dozen arms. The limits, the three edge shapes and the measurements are in the [manual](docs/MANUAL.md) and [`docs/research/BD_CLV_GEOMETRY_SOLVER.md`](docs/research/BD_CLV_GEOMETRY_SOLVER.md).

## Safety

The measurement path allows only the commands on the [SCSI allowlist](discprobe/scsi.py), including read-speed adjustment. Burning and erasing use separate write paths. `burn` requires explicit `--yes-write` confirmation, and the web flow asks for confirmation before burning. See the [installation guide](INSTALL-linux.md) for the Linux burning tools.

## Documentation

The manual, notes and CD model are in Chinese for now.

| Document | Contents |
|---|---|
| [Two-stage calibration](docs/algorithm/en/overview.md) | How read timing maps the spiral, how photos measure the offset and which corrections reach the finished picture |
| [Manual](docs/MANUAL.en.md) | How each command works, its options, outputs and self-test results, including the spoke disc, texture ring disc, multi-hypothesis calibration disc and CD |
| [Notes](docs/KNOWLEDGE.md) | Method, hardware measurements, pitfalls and conclusions |
| [CD physical model](docs/CD_PHYSICAL_MODEL.md) | CD implementation and timing assumptions |
| [Showcase](docs/showcase/README.md) | Which disc each photo shows and how it was burned (in English) |
| [`evidence/`](evidence/README.md) | Raw measurements and figures, reproducible |
| [dis-cd-timing](https://github.com/WindowsNoEditor/disc-probe/tree/dis-cd-timing/contrib/dis-cd-timing) | WindowsNoEditor's C# probe, fitting scripts and raw data (in their fork) |

See [Make a colour DVD](docs/colour.md) for the workflow. The guide ends with a short checklist for agents.

## Prior work and thanks

Measuring sector angles from read timing didn't start here:

- Data Position Measurement (DPM) in disc copy protection, used by SecuROM 4 and later.
- A 2025 discussion on the redump forum about timing a full turn by re-reading one sector with FUA.
- Philips patent US7538787B2 on writing labels on optical discs (priority 2002, lapsed 2017), which describes the same idea for burning visible labels in the data area: timestamps at the end of ECC blocks, repeated reads for the rotation period, and jump distances doubling each round.

This repository adds an open source implementation that can be reproduced on ordinary consumer drives and handles the problems real drives have. It uses covariance-driven stepwise measurement with uncertainty estimates, checks results on burned grid discs, carries corrections across discs, and exports DiscImageStudio presets.

Parts of the experimental BD/CD geometry algorithms and implementation, and the `--install` setup, were made by domerawind and DeepSeek-v41F in the corresponding pull requests, so the code's origin stays traceable.

Thanks to WindowsNoEditor for contributing median clipping and the offline replay tool for `geo` in PR #29.

The data-side encoding follows [DiscImageStudio](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio), and `discprobe/efmplus.py` is ported from it. Thanks to NaiveTomcat and bczhc for the ports, and to anyezhixie, bczhc, Disappear9, domerawind, FanJZSS, kasumikira, Lakida0, li-yifei, MasterMT9, moodyos, NaiveTomcat, NO-ob, pugod124, ShiroiTree, Sliicy, WindowsNoEditor and zhajial for their reports.

## License

Copyright (C) 2026 Ashley-QwQ

The optional DVD lamp stages adapt the disc renderer from Discratcher, Copyright (C) 2026 Yigu Wang, under GPL-3.0-or-later. Source and adaptation details are in [NOTICE](NOTICE).

This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version. It is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY, without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See [LICENSE](LICENSE). SPDX: `GPL-3.0-or-later`.

Use `python -m discprobe simulate --picture my_picture.png --sheet sheet.png` for a CPU prediction of the disc, not a photo.
