# Changelog

All notable changes. Newest versions first, in the Keep a Changelog format.

## [Unreleased]

## [1.6.3] - 2026-12-16

### Fixed

- Installed/experimental/not-installed status pills in the Programs and models tables share one
  width and stack evenly, so their edges line up instead of differing per label.

## [1.6.2] - 2026-12-16

### Fixed

- Simple's loading label and progress bar sit together compactly in the sticky header, and the
  Status trend placeholders are framed collecting-measurement panels instead of bare text in empty
  boxes.
- The Mac memory card no longer stretches when the assistant is stopped, long values wrap inside
  narrow Settings/Status cards (the description list stacks in a narrow card), and the phone header
  keeps the running-mode label on one ellipsized line instead of wrapping three lines.

## [1.6.1] - 2026-12-16

### Fixed

- Simple's folded step summaries sit on their own line instead of squeezing the title and
  Change action into an ellipsis; the two columns and cards use regular gaps and padding.

## [1.6.0] - 2026-12-16

### Changed

- Simple is reflowed into two columns on a wide screen: install/model/start steps on the left and
  the question/composer/answer card on the right, with shorter copy and medium-padded cards so the
  whole flow fits without wasted vertical space.
- Each section's title is a slim sticky header that stays visible while the page scrolls; Settings
  keeps its tabs in that header.

### Fixed

- Tab focus outlines are drawn inset inside the tab instead of being clipped by the tab strip into
  two stray side bars.

## [1.5.0] - 2026-12-16

### Added

- **Status** is its own section in the sidebar with the assistant state, program, model, process,
  conversation length, last answer and the program memory trend beside Mac memory, swap and
  **Free memory**, instead of living inside Settings.

### Changed

- Settings now has three tabs - Launch, General and Diagnostics - and the menu bar status item's
  menu adds **Status…** next to Open, Settings and Quit.

## [1.4.0] - 2026-12-16

### Added

- The macOS window has a menu bar status icon: click it to see whether the assistant is stopped,
  loading or running, the active model, program, conversation length, uptime and last answer, and
  to stop the assistant, reopen the window, open Settings or quit. Closing the window with the red
  button hides it and keeps the panel running in the menu bar.

### Changed

- The in-app top-bar running control was removed; running status remains on the Status tab and in
  the sidebar, and the page uses the full height again.

## [1.3.2] - 2026-12-16

### Fixed

- Simple only offers Chat/Coding modes that the selected model can actually start with, so a
  fixed-profile Strata model no longer shows a misleading mode select. Changing the mode of a
  running model applies it without a separate Stop, and the main button becomes Switch or Apply
  changes when another model or configuration is running.

## [1.3.1] - 2026-12-16

### Fixed

- Built interface text assets end with a newline, so the repository house-style check passes.

## [1.3.0] - 2026-12-16

### Added

- A top-bar running control shows the current assistant state and model, with a popover to stop it,
  inspect program/context/uptime, switch to another downloaded model or jump to Programs and models
  or Settings.
- Strata Terminal is an engine in the registry: the panel runs a prepared Strata launch profile in
  the foreground on its own port, and the Qwen 4 Compact v3 Strata model is listed beside the oMLX
  build so the two can be switched from the top bar.
- The bundled monos-ui vendor copy is updated to 3.8.4 (commit 39d5888).
- The application-specific component wrappers are gone: confirmation prompts use the kit's
  `AlertDialog`, and the top-bar running control is composed directly from `Popover`, `Button`,
  `Badge`, `Icon` and `DescriptionList` with utility classes instead of custom CSS classes.

### Changed

- Settings is rebuilt as four focused tabs - Launch, Status, General and Diagnostics - with a
  model/runtime pair and a single Run card, clear status and memory cards, grouped general settings
  with one save bar, and diagnostics whose answer check and history stay beside the bounded log.
  The conversation length list also follows the model profile when the engine manages context itself,
  so Qwen 4 on oMLX shows and starts with the chosen 32k-1M context.
- Model lists put downloaded models first and mark every entry as downloaded or not downloaded;
  the initial selection prefers a downloaded model instead of an unloaded default.

### Fixed

- Qwen 4 starts in the panel's oMLX profile: required per-model settings such as `trust_remote_code`,
  SSD N-gram offload, MTP and the selected context length are written to the isolated oMLX
  `model_settings.json` before launch, instead of relying on settings from `~/.omlx` that the panel's
  oMLX process never reads.
- oMLX wheel installs include the grammar extra (`xgrammar` and `apache-tvm-ffi`, with `--no-deps`),
  so Qwen 4's custom tokenizer can load without `ImportError: xgrammar`.
- The Simple view's ask step is a compact composer with Send beside the question and an answer
  block whose heading pairs with the Copy answer action, instead of a floating button under a
  large empty answer box.
- The Settings program log scrolls inside a card matched to the diagnostics row instead of
  stretching the page downward as new lines arrive.
- Long selected-model lines in Simple and the top-bar status keep the Change action and status pill
  on one line, the top-bar control uses normal letter case, and Launch cards align at the top.

## [1.2.0] - 2026-12-09

### Added

- Qwen 4 35B-A3B oQ4e + MTP is available as an oMLX model, with measured memory metadata for SSD N-gram offload.
- The Programs and models screen has a memory calculator for the current Mac and common 16–128 GB Apple Silicon configurations. It accounts for resident weights, KV pages on SSD and the measured prefill peak.

### Fixed

- oMLX installation now uses the official release wheel in an isolated venv, so the Install button no longer
  depends on a Homebrew tap or the system Command Line Tools version.
- An installed data-folder registry now learns newly shipped models instead of keeping only the models it had before.
- The landing page switches to a wider two-column hero earlier, keeps the install command readable, centers the
  product proof and prevents mobile navigation labels from wrapping.

## [1.1.0] - 2026-12-08

### Added

- A bilingual English/Russian landing page is published on GitHub Pages with installation as the main action.

- oMLX is available as a Homebrew engine for MLX models, with continuous batching, tiered SSD caching and a
  macOS 15+ requirement. The panel uses oMLX's discovered model ids and its own cache folder.
- The Electron window shows a local, theme-aware splash while the Python panel starts.

### Fixed

- A custom engine port now survives registry and user-model reloads. Adding a model or rescanning folders no
  longer points the panel back at the registry's default port.
- The localhost check compares effective ports, so a page on the default web port cannot press the panel's buttons.
- Install and download jobs are persisted and reconciled after a restart; a recorded process group is stopped only
  when its process identity still matches.
- GGUF shards are offered as one model, using the first shard as the entry point.
- opencode accepts JSONC, preserves comments outside `provider.local-hub`, makes a unique backup and writes atomically.
- Settings responses mask the Hugging Face token, and the settings file is created with private permissions from
  the first write.
- Electron recognises a backend that ended by signal instead of waiting for an exit code that never arrives.

### Changed

- Engine recipes are pinned: PyPI packages use exact versions and source builds fetch a full commit hash.
- The interface toolchain is Svelte 5 with Vite 8; the production build and dependency audit are clean.

## [1.0.4] - 2026-11-30

### Changed

- A folded step names its model the way the list does: "Groot 19B-A3B, OptiQ 4-bit on disk, 13 GiB" instead of
"groot-19b-a3b-optiq4 on disk". The key was the one line a newcomer reads first, and it named nothing they had seen.

### Fixed

- "Warn when swap usage exceeds, GB" now decides when the disk-as-memory sentence appears. The estimate used a number
of its own (8 GB) and spoke even when the field was set to 12, so the setting changed nothing a person could see.
`estimate()` takes the threshold, the panel passes the saved one, and `tests/test_swap_warning.py` pins both sides.

## [1.0.3] - 2026-11-30

Four people used the panel in this release and said where it got in their way: someone who has never run a model,
someone who runs several engines, someone judging the design, and someone checking the keyboard.

### Changed

- A finished step folds into one line: the number turns into a tick, the line says what the step did - "Installed -
MLX (mlx_vlm.server)", "ornith-4bit on disk, about 18 GiB" - and a Change button opens the step again. Before this, two
finished steps took the whole first screen, and Start, the one thing a newcomer needs, sat below the fold.
- The bar that shows a download or an install no longer keeps its place while nothing is happening: it appears when
there is something to show. A blank strip of 64 px used to sit above the first sentence of the Simple view.
- The memory advice on the Simple view is the panel's own sentence, numbers included, with one next step that is
actually open: Chat is offered only when Chat is not already the chosen mode. It used to say "Choose the Chat mode"
while Chat was chosen, without a single figure.
- The Program log is a tail. It is read every two seconds while the Settings view is on screen, the line under it says
how old the last read is, and an empty log says that nothing has run yet instead of showing an empty frame. Long tokens
wrap instead of running under the right edge.
- A hint is read in one movement of the eye: 68 characters to the line instead of 116. A status chip never splits into
two lines at a narrow width.
- "On disk. Nothing to download" is a sentence, not a disabled button that says "Model on disk" or "Downloaded" and
leaves a person wondering whether it is a state or an action.
- The last column of every table has a name, Actions, so a screen reader announces it and the heading stops looking
like an empty box.

- The warning about memory speaks the interface's own words: "It will not all fit in memory, so the program may be
very slow or fail to start. Shorten the conversation or close other apps." Nothing there says swap or context length
while the field is called Conversation length, and a start under that warning is the second action, named Start anyway.
- The Program log says how old its last read is and the line keeps counting ("Updated 4 s ago"), so a person can tell
a quiet program from a stopped poll.
- A program without a prefix cache says so where the choice is made: the four fields it does not have are named instead
of vanishing without a word.
- Clear cache and Update opencode describe what they do a line under themselves, not in a tooltip: one deletes the saved
conversation starts and leaves the models, the other writes the provider block and leaves the rest of the config alone.
- The folder field says "One folder per line" and shows its examples as a hint under it, so three paths in the box no
longer look like three folders already added.
- The recommendation on the Simple view says whether the chosen model is the recommended one, and what the button will
do when it is not.

- The port the program listens on is a setting, not a constant. 8000 is the port everything else grabs first, and
until now a taken 8000 was a dead end: the field is in General settings, it refuses a port another program holds with a
sentence that says so, refuses to change while the program runs, and the status card and the opencode block follow it.
- Each program keeps its own settings. Switching MLX to llama.cpp used to throw the conversation length away and hide
four fields without a word; now every program remembers its model, conversation length and prefix-cache choices, and
switching back restores them.
- The Status card of a stopped program is one line - "Not running" - instead of nine rows of dashes; the rows appear when
there is something to measure, and the empty chart about the program is not drawn at all.
- A question names its answers: "Download / Not now", "Install / Not now", "Remove / Keep it", "Start anyway / Cancel".
- Every hint is part of the field above it for a screen reader (`aria-describedby`), through one small action in
`frontend/src/lib/linkHint.js`, so the sentence that explains a decision is read with the control.
- Settings and Programs and models have a heading of their own, like the Simple view.

### Fixed

- The confirmation dialog takes the keyboard: focus moves to Cancel when it opens, Tab goes round its two buttons
instead of walking into the page behind the scrim, and the question is announced through a heading. Escape still
closes it.
- Every field has a name: the repository to add, the folders to search and the question on the Simple view had only a
placeholder. The two "Add" buttons are now "Add repository" and "Add folder".
- The Simple view has a heading again - a hidden h1 for the page and h2 for its steps, which were h3 under a page that
had no h1 at all.

## [1.0.2] - 2026-11-30

### Fixed

- The window remembers which Python runs the panel. A copy in Applications has nothing above it to walk up to, so it
found no interpreter and closed without a word: the path it used once is now written into `window/interpreter.txt` of
its data folder and used again. A copy in Applications therefore works from the second launch - or from the first, when
`LLM_HUB_PYTHON` says where to look - and a path that has gone only costs a search.

## [1.0.1] - 2026-11-29

### Fixed

- The window is packaged by the workflow again. The job asked for `macos-14`, an image that is gone, and a job asking
for a retired label is cancelled before it reaches a machine: no step ran, in three attempts. `macos-latest` is the arm64
image the bundle is built for. The tests the job runs before packaging were named as a directory, which the Node 22 the
workflow pins reads as a module, so the step died before the first test; they are named as the five files they are.

## [1.0.0] - 2026-11-29

### Added

- A macOS window on Electron, the same stack as the Monos application the interface kit comes from: `electron/main.cjs` starts the panel, waits until it answers, shows the page and stops the panel when the window closes. `npm start` runs it; `npm run dist:mac` packages it with electron-builder into a dmg. The page, the interface and the API are untouched: the window has no interface of its own.
- An application icon for the window, drawn in code (`scripts/generate-app-icons.mjs`) in the Gruvbox palette: the panel's status line, a dot beside its word, on the same paper. Written by `npm run icons` into `build/icon.icns` at every size from 16 to 1024 px.
- `scripts/adhoc-sign.cjs` signs a packaged build ad hoc when no Developer ID is present, so `codesign --verify` passes and macOS reports an unidentified developer instead of a damaged application.
- `LLM_HUB_HOME` moves everything the panel writes - settings, logs, cache, installed programs - out of the folder that holds the code, which an application bundle needs. A clone is unchanged: without the variable the two folders are the same.
- `LLM_HUB_UI_PORT` sets the panel port, so the window can take a free one and run beside an installed panel.
- The window behaves the way a Mac application does. The system's title bar is hidden and the strip above the sidebar belongs to the window: the traffic lights sit in it, dragging it moves the window, and nothing under it loses a click. The menu bar carries About, Settings (⌘,), Services, Hide and Quit, Edit, View, Window, and a Help menu with the documentation, the issue list, the folder the panel writes and the log (⌘L); the Dock menu opens the same folder and log, and the About panel shows the icon and the version.
- The window opens where it was left: size and place are saved beside the Chromium profile, and a place that no screen holds any more is dropped instead of leaving the window out of reach.
- The window follows the page's appearance. Choosing system, dark or light in the panel also sets the appearance of the window's own dialogs and of the colour behind the first paint, so opening it does not flash white in the dark.
- The window survives a sleep and a stopped panel: after a wake it asks the panel whether it still answers, starts it again with a new port when it does not, and points the page at it. A panel that stops on its own is started again once without a word; a second stop shows the log. A page that dies is reloaded once.
- `electron/entitlements.mac.plist` holds the two entitlements the hardened runtime needs, ready for the day the build is signed with a Developer ID.
- Every form field is the kit's own: `Select`, `TextField` and `TextArea` carry the label and the hint themselves, 22 fields across the two views, and the hint that explains a field now sits under it rather than above. The panel no longer contains a hand-written `<label>`.
- Free memory, in the Memory block of the Settings view: one button hands back the RAM the system keeps
as a cache of files and closed programs. `src/llm_hub/maintenance.py` runs `/usr/sbin/purge` through
macOS's own password dialog instead of holding a password of its own, so the command is visible in the
dialog and nothing is stored. Swap is a different thing and the block says so: no supported command
empties it, it shrinks when the programs that own it exit and only a restart clears it - the panel does
not pretend to do it.
- The Status card says how long the program has been running and what the last answer was: `Running
for` counts up from the start, `Last answer` keeps the speed, the number of tokens, the seconds and the
time of the last test chat, so a program that answers slowly looks slow without opening the log.
- Several model folders at once, and one model folder on its own: the path field takes one path per line
and adds them all in one request, and a folder that is a single model adds exactly that model, because
the search stops at the first model it meets. A path that is missing or already in the list is named in
a sentence while the other paths are still added.

### Changed

- The interface kit moves from monos-ui 2.1.0 to 3.3.1: 144 components instead of 53, motion curves, control edges at 3:1 contrast, logical sides for right-to-left text, and a `data-font` switch. The panel keeps its own look at first - one filled action per block, frames for the rest - and the ranks are settled further down.
- The interface kit moves on to monos-ui 3.4.0: buttons and icon buttons can be links, `Link` is a text link outside prose, and `Sparkline` and `ScatterChart` join the charts. Nothing the panel uses changed its look; the screens were compared pixel by pixel before and after and only the live figures differed.
- The panel is a hub of the MLX servers that are around now, not only of the one it shipped with: `mlx-lm` (Apple's own) and
`rapid-mlx` (tool calling for coding agents) join MLX and llama.cpp, each installed and removed with the same two buttons and
each with the same log, state and ready check. A new kind of recipe, `brew`, installs a Homebrew program, which is how the
engines that do not ship on PyPI arrive. `docs/adding-an-engine.md` names all three kinds.
- A model says which engines can run it. A folder of MLX 4-bit weights runs on MLX, on mlx-lm and on Rapid-MLX, so the list
offers it under each of them and the start request carries the chosen engine: one download serves three servers. A model that
names no engines keeps running on its own, as before.
- The MLX engine comes from upstream `mlx-vlm` on PyPI, not from a fork pinned to a tag. The fork brought `torch` and
`torchvision` into the panel's own Python and removed them again on the way out, which is a package the panel never
asked for in an environment that is not its own to empty. A `pip` record now names a package, a source that exists
only as a repository is pinned to a full commit, and `scripts/bootstrap.sh` installs the same thing the button does.
- An engine is a record in `config/registry.json` instead of a branch in the Python: how it installs (`pip` or a
`source` build), how it is removed, the command that starts it, the address that says it is ready, and the line the
list shows. MLX and llama.cpp moved into records without changing what they install, so a third engine - one of the
OpenAI-compatible MLX servers, or g13 - is an entry, not code. `docs/adding-an-engine.md` is the recipe.
- A model does not say its engine twice: the line already ends with it - `Qwen 3.6 35B-A3B, OptiQ 4-bit (MLX)` -
so the note under it names only where the model came from, `repository mlx-community/...` or `in a model folder`.
The choice between the engines that can run the model belongs to the start dialog, not to a note that repeated the
same word three times.
- A running build no longer writes into its own bundle. The panel's bytecode went beside its code, inside
`Contents/Resources`, and the first launch of a signed application therefore changed a sealed file. The cache moves
to the data folder (`PYTHONPYCACHEPREFIX`) and the build copies no `__pycache__` at all, so `codesign --verify` passes
before and after the application runs.
- A packaged build finds the registry it carries. Inside the bundle the package sits in
`Contents/Resources/llm_hub`, so the code folder is `Contents` and the file copied beside the package was never
looked at: a fresh install had no engines and the panel stopped with a missing-file error. The search checks the
folder above the package, and a data folder is filled from there.
- The panel answers only pages of its own: a request whose `Host` is not this Mac, or whose `Origin` is another site,
gets a refusal that says to open the panel instead. The API has no password and sits on a loopback port, and the new
buttons ask macOS for a password and open Terminal, so a page in another tab must not be able to press them.
- An older data folder learns newer recipes, not only missing fields: a command, an address or an install step is the
version's knowledge, so an updated formula reaches an installed application. The path and the offered context lengths
stay as the machine has them, and a file handed in by a caller - a test, a script - is read as it is.
- The memory check trims the context of the engine that will really run, not of the model's own engine: a model whose
weights run on MLX can be started on a server that ignores the context, and it no longer receives a warning about a
limit that is not in play. A preset carries the engine of its model, not the engine of the last start.
- A button label is never cut. An action in a row is a flex item, and a flex item shrinks by default: a column a
few pixels too narrow squeezed the button and hid part of its word. Actions now keep their own width and a row that
runs out of room puts the next action on a new line, so a narrow window loses nothing. Checked from 900 to 1280 px:
no clipping at any width, and the pair under `Cache and opencode` stays on one line down to a 341 px column.
- The two actions under `Cache and opencode` sit at opposite edges of the block instead of one after another on
the right: `Clear cache` on the left, `Update opencode` on the right, with the width of the column between them. The
second one loses the word `config` - the heading and the sentence under the pair say what it writes - because two
labels of that length left no space between them at all.
- Refresh in the program log is the kit's own `secondary` button and sits in the right corner of its card, on the line
of the title and aligned with the right edge of the log below it. It used to be a frameless word beside the heading,
where a hand looked for it in the same place as every other action in the panel.
- The MLX server now listens on this Mac only. `mlx_vlm.server` binds `0.0.0.0` unless it is told
otherwise, so the default engine was publishing an API without a password to the whole local network; the launch
command names `127.0.0.1`, as every other engine here already did.
- A panel that was killed no longer leaves a loaded model behind. The engine's pid is written beside its log, and a
panel that starts, or a Start that finds the port taken, stops that process first - only after checking that the pid
still belongs to the engine, so a stranger is never touched.
- The window owns the login item. "Start the panel at login" used to write a launchd agent from inside the window,
which started a second panel with its own data folder and its own model at the next login; the window now registers the
application through macOS (`setLoginItemSettings`), the page asks it, and the panel writes no agent when it runs in a
window. The sentence under the checkbox says which of the two happens.
- The appearance survives a restart of the panel. The window starts the panel on a new port each time, and a theme kept
in `localStorage` belongs to the address, so every restart put the page back to "system"; the choice is now kept in
`config/settings.json` and read back when this address has none.
- One restart at a time in the window, and a healed crash is forgotten: a crash and a wake could both restart the panel
in the same second, and the second stopped the one the first was waiting for. The check after a sleep waits 15 s instead
of 3 s, because the status handler asks the engine, the Mac's memory and the cache before it answers - a busy engine used
to look dead.
- Cancel means cancel. A download cancelled while the repository size was being read started anyway, and a job cancelled
between two commands ran the next one; both now check the state before they go on. The Cancel button of a download
follows the download that is running, not the model that has been selected since.
- The login checkbox tells the truth in a window built in the repository: macOS starts an installed application, and a
development window is not one, so the box is disabled and the line under it says to install the application instead of
promising a start at login that never happens.
- The Mode select no longer shows the first ready-made set while the fields under it hold something else: until a set is
chosen, or one matches what is running, it says "Own settings".
- Two layout rules left the views for named classes: `row-actions end` for a button on a textarea's bottom edge and
`hint fill` for the sentence that carries a row. A view holds no layout of its own.
- The Launch card ends with the cache it sets: how much of the conversation starts is on disk, and the button that
empties it, with the agent that reads the program beside it. Those controls used to sit at the bottom of the Status
card, which made that card a third longer than Launch and left the launch card with an empty half at its end; the two
panels are now about the same length, and the screen reads from the mode down to the agent.
- Settings opens on its two cards instead of on a label that repeated them. "Launch and status" sat above a card
called Launch and a card called Status: a third name for the same two things, and it looked like it belonged to
nothing. The two labels further down stay, because General settings and Diagnostics gather cards that say other words.
- The local API refuses a request from any other program on this Mac as well. The check compared the name but not the
port, so a dev server or a notebook on `localhost` could call the buttons that ask macOS for a password; the port must
now be the panel's own.
- The program list no longer walks the whole Hugging Face cache every six seconds: sizes are read from a scan kept for
half a minute. An engine installed by `pip` is looked for beside the interpreter that runs the panel, so an install in
a build with its own Python is reported as done instead of "did not appear".
- The page recovers from a panel that was restarted: a job that no longer exists closes its log instead of polling a
404 for ever, a download poll stops after five failed answers and says so, and a preset that names an engine this build
does not have is ignored instead of throwing.
- A model that names an engine this build does not know is skipped with the rest of the registry still read, instead of
stopping the panel or answering 500 after a reload. A chat answer without usage counters is an answer with an unknown
speed, not a failed request. The opencode config no longer fails on a context that is not a number, and it writes the id
of the engine that actually runs the model.
- Vertical space follows one rhythm instead of a different number per element. Inside a card every block is 16 px from
the next one - a title and its content, a field and the next field, a block and its action row, a chart under its figures -
24 px opens a group (a sub-heading, a section caption, the next section of the page), and 4 px belongs to a hint under the
line it explains. The panel used 8, 12 and 16 px for the same kind of gap depending on the block, which is why a column of
fields looked uneven; nothing in a view sets a vertical margin of its own now, and `.block` is the name for a field that
follows a block. The four cards of the Simple view are the same card as everywhere else - the kit's large padding and no
shadow - instead of a smaller one with a shadow.
- A chart keeps its place while it has nothing to draw: the two trends in the Status card, the swap bar and the
lines under the Memory buttons hold their height, so nothing moves when a program starts or the first measurement
arrives.
- The window no longer mistakes a replaced panel for a crash: a panel that has just been replaced exits after its
replacement started, and that exit used to kill the new panel and report a failure for something that never failed.
The window also gives the panel twenty-five seconds to stop its engine before insisting, because a cut-off shutdown
leaves a loaded model behind in a session of its own.
- A release is packaged from the Electron already in `node_modules` (`"electronDist"` in the build settings) instead of
  downloading the same 110 MB on every `npm run dist:mac`. A build now takes a minute and works without a network; the
  Electron inside the dmg is the one the app runs in development, and `codesign --verify --deep --strict` still passes.
- A recipe that needs Homebrew says so before a person presses Install, and the panel helps put it there: the row
reads `needs Homebrew`, and while a program in the list asks for it and the Mac has none, the Programs card carries
an `Install Homebrew` button. The button opens Terminal on Homebrew's own installer (`brew.sh`'s own command, in a
file the panel writes into its cache folder), so the password prompt and the progress belong to Homebrew and nothing
is hidden. The note disappears by itself once Homebrew is there. An installed Homebrew is also found without a
terminal's `PATH`: `/opt/homebrew/bin` and `/usr/local/bin` are looked in first, which is what an application opened
from Finder needed.
- The section that adds folders is called `Where models live` instead of `Model folders`, and its hint says what the
three cases are: a folder of models, a whole drive, or one model folder itself.
- A new version of the panel teaches an existing data folder the engine fields it has never seen, so an installed
application gains a new engine without losing the settings and folder list a person already has.
- An engine that is new and unproven can say so in its record (`experimental`), and its row says `experimental`
next to the state.
- The program log runs to the bottom of the Diagnostics section: its card takes the height of the row and the text
fills what is left, so the log is one tall block instead of a box the height of a single line. Answer check and history
share the other column.
- Diagnostics are the last section of the Settings view and are open: answer check, program log and history used to
sit in the middle of the page behind a disclosure, so the one place a person looks when something is wrong was the one
they had to find and open.
- A trend is drawn with a scale: both charts keep their value axis and start at zero, instead of a sparkline that
said only that something had moved.
- The status shows the trend, not only the figure it reads now. The panel keeps five minutes of samples from its own
poll, and the Status card draws the memory the program uses as a kit `LineChart` while the Memory block draws free memory
and swap the same way: hover a moment, or move through it with the arrow keys, to read the time and both figures.
A figure that is missing is a gap in the line, never a zero, so a stopped engine does not look like an engine using
nothing.
- The whole panel is on the kit's two scales. Type has four steps and no others: a title at 20 px, body at 14 px, a note at 12 px, and metadata at 11 px upper case and tracked. Before this the panel carried five sizes of its own (14, 15, 16, 18, 20 px) and a paragraph could be any of three. Spacing is the kit's tokens only - 2, 4, 6, 8, 10, 12, 16, 24, 32 px - so a 44 px target is `--ui-control-touch`, not a number in the stylesheet, and every stray 8, 10, 60, 96 and 14.5rem is gone.
- One layout system: the page column is the kit's `Container`, a column of blocks is `Stack`, and a pair of panels is `Grid min="22rem"`, which stacks them when the window runs out of room. The panel's own `.steps`, `.launch-grid` and `.view-*` rules are deleted, so there is no breakpoint to keep in step with a second grid; `.diag-grid` stays as one class on the Diagnostics grid, where the two columns must stretch to the same height.
- The root font size is left alone again: writing the body size on `html` had made every `rem` in the kit - its type, its spaces, its control heights - 12 percent smaller than the kit draws them. Body text is set on `body`.
- Every size the panel writes is in `rem` instead of pixels, so its type, spaces and block heights follow one number - the kit's own 16 px base - rather than standing beside it. Nothing on screen changed size: 14, 15, 16, 18 and 20 px became 0.875, 0.9375, 1, 1.125 and 1.25 rem.
- Buttons are one size smaller than they looked: the step buttons and Start and Stop drop from `lg` to the kit's `md`, and an action inside a list row is `sm` (28 px), so a row is as tall as its two lines of text and not as its button. `lg` is no longer used anywhere in the panel. The card of a finished step also stops holding a row for a button that is not there: step 1 is its title, its badge and its sentence once the program is installed.
- Wide rows keep their figures on one line: the size column of a table no longer breaks "18.19 GiB" in two, and the figures of the Settings list keep their own column.
- The panel paints on the kit's Gruvbox palette instead of Catppuccin: the warm paper, the ink and the aqua accent the panel already had before the kit, and the palette the Monos application uses. The application icon, the colour behind the window's first paint and the dmg background follow it.
- The appearance is one mode - `system`, `dark` or `light` - written to `data-mode`, and a copy starts on `system`. The kit resolves `system` in CSS (a light block with the dark values repeated inside `prefers-color-scheme`), so the page no longer computes light or dark itself and follows a change of the system setting while it is open.
- Actions are the kit's buttons, ranked the way the kit ranks them: one filled `primary` per block for the action the step waits for (Install, Download model, Start, Send, Save settings, Add), a framed `secondary` beside it (Stop, Cancel, Copy answer, Remove, Refresh in the log's title, Clear cache, Update opencode), and words without a frame for the lowest rank (Remove from list, the theme in the sidebar). The panel's older rule - a button is a word, so every action was `variant="text"` - is gone; keeping it meant drawing around the kit instead of with it.
- Action rows sit at the right edge of their block, so the next step is in the same corner on every card and in every step. A row that pairs a note with an action gives the left side to the note.
- Programs, models, model folders and the models added by repository are the kit's `Table`: a named header, one column per fact, the size aligned to its right edge, the state as a badge, and the action in the last column, in the same right corner as every other action. The rows used to be a grid drawn by hand in `app.css`, which `Table` replaces.
- The Settings view reads its facts from the kit's `DescriptionList` instead of a grid of rows drawn by hand, and swap - the one figure with a ceiling - is a `Meter` bar that says "2.12 of 3 GiB" at a glance.
- The Simple view marks a finished step with a `Badge` beside its title, and draws the assistant's answer inside `Prose`, so the text a person reads is set by the kit rather than by the panel's own rules.
- The Python that installs an engine is now the interpreter that runs the panel (`sys.executable`) instead of `.venv/bin/python` in the project folder, so an installed application can install its engine too.
- A path written as `./...` in the registry resolves against the data folder, so `./engines/llama.cpp/bin` follows `LLM_HUB_HOME`.
- `docs/architecture.md` describes the Svelte interface and the bundled fonts instead of the removed single-file page, and documents the prefix cache folder, the data folder and the window.
- The window is split into files by duty - `titlebar.cjs`, `window-state.cjs`, `menu.cjs`, `preload.cjs` - as in the Monos application, and each has its own test: `npm test` runs them without starting Electron.
- The bundle declares macOS 12 as its minimum, takes only the arm64 build, and its dmg opens with the application on the left of `/Applications`, on the panel's own paper.
- The ad-hoc signature carries no hardened runtime: with one, macOS refuses to load the bundled framework ("different Team IDs"), and the application does not start at all. The entitlements stay for the signed build.
- Diagnostics are a section of the page, open, not a disclosure: answering a question or reading the program log is what a person opens this view for. The confirmation dialog is the kit's own with the cursor starting on Cancel; its `AlertDialog` is not used, because it always draws a framed Cancel and a filled confirm.
- The page tells the window one thing and asks it nothing else: `electron/preload.cjs` exposes five things - that it is in the window, the platform, the height of the strip, the menu's Settings command and the chosen theme. In return the window denies the page every permission but the clipboard.

### Fixed

- Opening the application from Finder now works: the engines of the clone are found when the settings, logs and cache live in Application Support, and the window does not load a model just because it was opened.
- A second copy of the application activates the open window instead of starting a second panel on the same data, and the window comes to the front even when another application was in front of it.
- In automatic mode the page could stay light while the system was dark. A chosen theme overrides the system appearance, and the media query the page read still followed the window, so the two could disagree. The mode is now one word passed to the kit and to the window, and the kit's own `system` block decides light or dark.
- The window adds the Homebrew folders to `PATH` when they are missing, so an application opened from Finder can still run `uv`, `git` and `cmake` to install an engine.
- A panel started by the application window no longer outlives it: the window passes its process id, and the panel stops itself when that process is gone, including after a force-quit. Before this, a killed window left the panel running with its port and its loaded model.
- Cancelling an install or a removal of a program stopped the job but not the command: the cancel raised an error instead of signalling the process, and a build kept running in the background. Cancelling a download had the same shape of mistake and now stops the downloader the same way.
- The engine writes its prefix cache into the data folder (`cache/apc/`), and the folder in Status and behind Clear cache is the folder the engine uses. A hard-coded path meant a clone under another folder name reported and cleared the wrong directory. `LLM_HUB_APC_DIR` moves both.
- Download progress counts finished files only: a half-written file no longer pushes the bar past the bytes actually on disk.
- The size of the prefix cache is measured at most once in ten seconds instead of on every status poll, and Clear cache reports the folder as empty right after clearing it.

## [0.2.0] - 2026-11-25

### Added

- KV cache compression for MLX models: 8-bit or 4-bit (4-bit is the recommended default). The memory check and the context advice account for the smaller cache.
- More context sizes for MLX: 48k, 96k, 160k, 180k and 224k tokens, besides 32k, 64k, 128k and 256k.
- Sidebar navigation on desktop; on phones the same sections are a top bar.
- Settings is grouped into "Launch and status", a collapsed "Diagnostics" block (answer check, program log, history) and "General settings".
- Light, dark and automatic themes from the monos-ui kit (Catppuccin palette), with the choice kept between launches.
- Cancel for model downloads and for installing or removing a program.

### Changed

- The interface is rewritten as a Svelte 4 app on the monos-ui kit components. It is built with `cd frontend && npm install && npm run build`; the built files are committed in `src/llm_hub/static/app/`, so the panel runs without Node.
- Fonts are bundled (Medeo Mono, SIL OFL 1.1). The panel no longer loads anything from Google Fonts.
- The opencode configuration gets a 32k output limit per model. Long files written in one tool call were cut at 8k and failed.
- "Update opencode config" writes the context that is selected on the page, not the context of the running engine. The panel warns when the two differ.
- Start and Stop check the memory with the options the engine will really start with, including the registry defaults and autostart.

### Fixed

- Program and port are shown in Status while the engine runs.
- The mode shown in the Simple view matches the running mode.
- Status text stays visible on phones.
- Step 1 of the Simple view no longer shows "Checking…" until the Programs tab is opened.
- The Install button hides once the program is installed.
- The installer prints the panel port from the registry.

### Removed

- The old plain-HTML interface (`static/index.html`, `static/app.js`) and the IBM Plex font.

## [0.1.0] - 2026-11-23

### Added

- Web panel with three sections: "Simple" (four steps), "Settings", and "Programs and models".
- Running models through MLX (`mlx_vlm.server`) and llama.cpp (`llama-server`, Metal).
- Memory check before start, based on weights and the KV cache.
- Automatic engine restart after a failure, no more than three times in ten minutes.
- Background downloads of models from Hugging Face, with progress and resume after an interruption.
- Finding models in user folders without downloading them again.
- Installing and removing engines and models from the interface.
- opencode integration: a `local-hub` provider block, with a backup of the config.
- Settings: autostart, start section, download folder, Hugging Face token, swap threshold.
- Installer `scripts/bootstrap.sh` and the `install.command` file for double-click installation.
