---
name: Local LLM Hub
description: A quiet control panel for local models, built on the monos-ui kit: Gruvbox in light and dark, one 6px radius, one filled action per block.
colors:
  ground: "#eff1f5"
  surface: "#e6e9ef"
  ink: "#4c4f69"
  ink-soft: "#5c5f71"
  line: "#ccd0da"
  accent: "#1e66f5"
  success: "#307820"
  warning: "#b24608"
  danger: "#d00f38"
---

# Local LLM Hub: design system

## Source

The panel is a Svelte 5 application built on the [monos-ui](https://github.com/aa-blinov/monos-ui) 3.4.0 kit (commit `b6f9908`).
Build it with `cd frontend && npm install && npm run build`; the built page lands in `src/llm_hub/static/app/`.
The kit is vendored in `frontend/vendor/monos-ui/`; its tokens and themes apply through `data-mode` on the root element.

The panel's own layout rules read the kit's tokens directly (`--ui-bg`, `--ui-line`, `--ui-radius`, `--ui-space-*`);
change a colour in the kit and the panel follows.

## Overview

The panel is a tool, not a showcase: a lot of information, little decoration. The page is warm paper with dark ink.
One action per block is filled, the rest are framed or bare words: the rank says what the block waits for. Statuses use colour with text next to them. There are no shadows and no gradients.

## Colors

The panel paints on the kit's Gruvbox palette (`data-theme="gruvbox"`), the one the Monos application uses and the
kit's own default. The kit also ships Catppuccin, GitHub, Dracula, Nord and Solarized; the panel does not offer them.

One mode at a time is set with `data-mode` on the root element: `system`, `dark` or `light`. The sidebar button cycles
system, dark, light and shows the current choice; a copy starts on `system`. The kit resolves `system` in CSS - a light
block with the dark values repeated inside `prefers-color-scheme` - so the page follows a change of the system setting
while it is open, and nothing in the page reads a media query.

Gruvbox light (`data-mode="light"`): ground `#fbf1c7`, surface `#ebdbb2`, ink `#3c3836`, soft ink `#6a5e55`, line
`#d5c4a1`, accent `#458588`.

Gruvbox dark (`data-mode="dark"`): ground `#282828`, surface `#3c3836`, ink `#ebdbb2`, soft ink `#b1a491`, line
`#504945`, accent `#83a598`.

Contrast: body ink is at least 7:1 on the ground in both modes; secondary text is at least 4.5:1. Check the pairs with the
numbers in the kit before changing a colour.

## Typography

Medeo Mono, bundled by the build into `static/app/assets/` (SIL Open Font License 1.1). No remote font is loaded. Numbers use the
same face, so they line up.

Four sizes, the kit's own working steps, and nothing else:

| Role | Size | Where |
| --- | --- | --- |
| title | 20 px (`1.25rem`) | a card's title, a step's title, the product name |
| body | 14 px (`0.875rem`) | every sentence, a list row, a field's value, a table cell |
| note | 12 px (`0.75rem`) | the hint under a field, the second line of a row, the sidebar's figures |
| metadata | 11 px (`0.6875rem`), upper case, tracked | a section's name, a table's header |

A fifth size is not added for emphasis: emphasis is weight and colour, and the ranking of the block.

Every size the panel writes is in `rem`, on the browser's own 16 px root. The root is not touched: `rem` is read from the root
element, so a font size written on `html` for "just the text" would move the kit's spacing and control heights with it and
either shrink the whole window or overflow it. Body text is set on `body` alone.

A field is `Select`, `TextField` or `TextArea` with its `label`, never a control plus a hand-written `<label>`: the kit sets
that label at 12 px upper case with wide tracking, above the control, and the hint that explains the field under it, also
12 px. Both are the kit's own text, so they stay the same as the rest of the interface.

## Layout

Desktop: a fixed sidebar with the sections, the running mode, the status and the theme switch. The content scrolls
beside it under a slim sticky section bar: the current section's name, and in Settings its three tabs, stay pinned
at the top while the rest of the page scrolls. The macOS window also puts the running status in a menu bar status
item, whose click menu shows the running model, program, conversation length, uptime and last answer, with Stop,
Open, Status, Settings and Quit actions. Closing the window with the red button hides it while the panel stays alive
in the menu bar. The sidebar has a separate Status section pairing the assistant's state with Mac memory. Simple is
two columns on a wide screen: steps 1-3 on the left and the composer/answer card on the right, stacking in order on
narrow screens. Settings is split into three tabs - Launch, General and Diagnostics - so each job has a short page of
its own: Launch keeps the Model and Runtime cards side by side with the Run card below, General groups startup,
storage, runtime and integrations into cards with one save bar, and Diagnostics opens answer check and history in
one column with the program log beside them. The log card takes the height of the diagnostics row and its text
scrolls inside it instead of stretching the page. Narrow screens (up to 900 px): the sidebar becomes a top bar, the
status takes its own row, and the page scrolls normally.

The layout is the kit's primitives, not the panel's own CSS: `Container` gives the page its column, `Stack` its one axis,
`Grid` its columns. `Grid min="22rem"` is the rule for two panels - the number of columns follows the room, so a narrow
window stacks them without a breakpoint and without a second grid to keep in step.

Row heights are reserved for the content, so updating the state does not move neighbouring blocks.

Two cards in one row are read as one block, so they are the same height, and the content is balanced between them
rather than left with a hole at the bottom. That is why the cache these fields set - how much of the conversation starts
is on disk, and the button that empties it - ends the launch card instead of sitting in the status card: the two panels
are then about the same length, and the block a person reads is one story from the mode to the agent that reads it.

A chart that is still collecting measurements keeps its box, so the figures under it do not jump when the line arrives;
the sentence that stands in for it is centred in that box, not left at the top of an empty rectangle.

### Spacing

The kit's scale, one 4 px grid: `--ui-space-hair` 2, `--ui-space-tight` 4, `--ui-space-field` 6, `--ui-space-snug` 8,
`--ui-space-input` 10, `--ui-space-base` 12, `--ui-space-comfortable` 16, `--ui-space-roomy` 24, `--ui-space-section` 32.
Write the token, never the number; a gap inside a kit component comes from its own `gap` prop (`sm`, `md`, `lg`, `xl`), which
is the same scale. Heights that belong to a control come from `--ui-control-*`, not from a pixel value.

Vertically the panel uses three steps and no others, because a page where every element picks its own 12 or 16 px reads as
a page with no rhythm at all:

- 16 px, `--ui-space-comfortable`, is the gap between two blocks: a title and what follows it, a field and the next field,
  a block and its action row, a chart under its figures, an answer under its question. Two cards inside one group are 16 px
  apart as well;
- 24 px, `--ui-space-roomy`, opens a group: above a sub-heading inside a card, above a section caption, and between the
  sections of a page. Below such a caption it is 16 px again;
- 4 px, `--ui-space-tight`, belongs to the hint that explains the line just above it. A hint is never separated from its
  control by a block gap, and nothing else uses 4 px.

Nothing else sets a vertical margin: no `mt-3`, no `mt-4`, no `style="margin-top: …"` in a view. A field that follows a
block carries `.block`, an action row carries `.actions`, `.row-actions` or `.split-actions`, and each of those names the same
16 px in one place.

## Elevation & Depth

There is no depth. Panels are separated by a 1 px `--ui-line` and spacing. Shadows are not used.

## Shapes

One radius for every rectangle: 6 px. Panels, cards, fields and buttons all use it. The step number and the status dot
are circles.

## Window

The panel is also a Mac application, and the application borrows nothing from the page's look: it
only gets out of the way. The system's title bar is hidden, and the strip above the sidebar belongs
to the window. Forty pixels tall, in the page's own `--ui-bg`, with the three traffic lights in its
left corner 16 px from the edge. Dragging it moves the window; everything under it stays a click.

The menus are the system's: About, Settings (⌘,), Services, Hide, Quit in the application menu;
Edit acting on the field that holds the cursor; Window; and a Help menu holding the documentation,
the issue list, the folder the panel writes and its log (⌘L). The Dock menu carries the same two
ways in. The About panel is the system's, with the icon above and the version below.

Nothing in the page changes for this: the strip is `padding-top` on the sidebar, and the page draws
it only inside the window (`html[data-shell="electron"]`), so a browser still shows the panel as it
always was.

The window also decides the appearance. A chosen theme overrides the system one, so the page cannot
read it from a media query: the window answers before the first paint, and the page paints itself in
that answer. With `system` the two always agree, which is what stops a light page sitting in a dark frame.
Before the panel is ready, a small frameless splash uses the same Gruvbox colours and the same dot-and-bar
mark; it follows the system theme and replaces its moving line with a static one when reduced motion is requested.

## Icon

The application icon is the panel's own status line, drawn on the paper it uses. A tile of
82.4 percent of the canvas, corner 22.4 percent of the tile, Gruvbox light ground
`#fbf1c7` with a `#d5c4a1` hairline. The mark is a dot in the accent `#458588` and a bar in
the ink `#3c3836`: a status word beside its dot, the same pair the sidebar shows. No
gradient, no shadow, no second colour.

It is drawn in code, `scripts/generate-app-icons.mjs`, and written by `npm run icons` into
`build/icon.icns` at every size from 16 to 1024 px, so it never drifts from the palette. Change
the drawing, not a picture.

## Components

Status is a dot with the status word next to it. The progress indicator is a thin bar: indeterminate when the duration
is unknown, filled when known, both through `transform`. Error text says what to do.

The Simple view is four steps, each a number, a title and a card of its own. A step that is finished
says so with the kit's `Badge` beside its title, next to the number that turned solid: the two agree,
so the state reads from either. An answer from the assistant is drawn inside `Prose`, which is the
kit's typography for text a person reads rather than a form. Status lines under the steps stay
sentences: a `Notice` box there would shrink them to 12 px and put a frame around every sentence.

### Buttons

The panel uses the kit's ranking as it is. One filled `primary` per block - the action the step is
waiting for, the one that moves the person on: Install, Download model, Start, Send, Save settings,
Add. A framed `secondary` sits beside it for the action that follows or undoes it: Stop, Cancel,
Copy answer, Remove, Download model in the Settings card. Words without a frame, `quiet`, are for
the lowest rank, the ones that belong to a sentence or a heading: Refresh in the log's title, Remove
from list, Cancel a running job, the theme in the sidebar.

A filled button is ink on canvas, bold and upper case with wide tracking; a framed one is the same
word inside a hairline. Size follows where the button sits, not how important it is: `sm`, 28 px, for
an action inside a list row, where a taller button would set the height of the whole row; `md`, 36 px,
everywhere else - a card, a step, a dialog. `lg`, 44 px, is not used: it reads as a bar rather than a
button, and the filled rank already marks the action the step waits for.

Actions are aligned to the right edge of their block. A row of actions grows to the left, so the
next step is always in the same corner - of a card, of a step, of the window. When a row pairs a
note with an action, the note takes the left side and the button keeps the right.

### Tables

A list of things that each carry several facts is the kit's `Table`: programs, models, folders,
models found on disk, models added by repository. One column per fact, named in the kit's own
header - 12 px, upper case, wide tracking - the number in a column of its own and aligned to its
right edge, the state as a badge, and the action in the last column, which is the same right corner
as every other action. The name of a thing carries its note as a second line, so a long repository
name wraps inside its column instead of pushing the rest of the row.

A list of one fact per row - the status block of the Settings view - is not a table: it is the
kit's `DescriptionList` in its inline layout, a term and its value, with the term column widened in
`app.css` because the panel's terms are sentences ("Automatic restarts (10 min)"). The one figure
with a ceiling, swap, is a `Meter`: a bar says "2.12 of 3 GiB" faster than a row does.

### Trends

A number says what is true now; a person reading a Mac's memory wants to know which way it is going. The Status card
therefore carries two trends, both the kit's `LineChart`: the memory the program uses, and free memory with swap under
the memory figures. Five minutes of samples come from the panel's own poll, one per poll, and the window is kept in
`frontend/src/lib/history.js`.

A trend is drawn with a scale. A `Sparkline` has no axis, so a line that climbs looks the same whether it moved by 0.1
or 4 GiB - it says "something changed" without saying what. Both charts therefore keep the value axis and its labels,
and both start at zero, so a rise is read against the memory a Mac actually has.

Both are interactive in the kit's way - a tooltip on hover, arrows, Home and End on the keyboard - so a moment can be
read exactly, and the figures above stay: a chart explains a number, it does not replace it. A missing figure is a gap in
the line, never a zero.

A chart holds its place before it has anything to draw. The first measurement takes ten seconds and a trend needs three
of them, so the block would otherwise grow by a chart's height a moment after the view opens; a line of text stands in
for the chart instead, in a box of the same height, and says why there is nothing yet - a stopped program, or a
measurement still to come. The same rule covers the swap bar and the sentence that answers a button.

### Fields

A field is the kit's control at its `md` size: 36 px high, the one radius, a 1 px `--ui-line-control` edge, its value at
14 px. Focus is the kit's own - the edge turns full ink and doubles to 2 px - and is never removed.

### Engines

The panel runs a program that serves a model, and it learns that program from a record in the registry, not from
Python: install recipe, removal recipe, the command, the ready address and the line the list shows. Two things stay
in code because a record cannot hold them - the prefix cache that MLX reads from its environment, and the projector
that llama.cpp wants beside the weights - and a record that needs neither is the whole engine.

The rule exists for one reason: a person should get a new engine by pressing Install, not by waiting for whoever
writes the panel. Nothing in the interface is written per engine: the row, the buttons, the log, the state and the
context list all come from the same record.

A model belongs to the engines that can read its files, not to one of them: a folder of MLX 4-bit weights is offered
under MLX, under mlx-lm, under Rapid-MLX and under oMLX, and the engine a person picks is what the start request carries.
That is what makes the panel a hub rather than a launcher: five engines, one set of models on disk, and the choice of
server is a choice and not a re-download.

The port belongs to the person, not to the product. 8000 is what a registry ships with and what everything else on a
Mac with a developer setup grabs first, so the port is a setting: it is refused in a sentence that names the reason
(another program holds it, or the program is running) and the status card and the opencode block follow it. What each
program was set up with is remembered per program, so switching MLX to llama.cpp and back returns the conversation
length and the prefix-cache choices instead of the defaults.

A program is installed from where its own project publishes it. A `pip` record names a package on PyPI; a source
that exists only as a repository is pinned to a full commit, because a tag can be moved under a build that has already
happened, and every engine here is installed into the panel's own Python, next to the panel's own code. The removal
recipe names the same packages, so taking an engine out never takes an unrelated library with it.

A record that needs a program the Mac does not have says so before the button is pressed: `needs Homebrew` sits on the
row, and Install answers with a sentence instead of starting a download it cannot finish. A row is a promise, so the
row states what is missing.

The panel then helps with the one thing it cannot do quietly. Homebrew copies files into the system and asks for a
password, so the panel does not pretend to install it: `Install Homebrew` opens Terminal on Homebrew's own installer,
the command brew.sh prints, written into the panel's cache folder as a `.command` file. The window that carries the
password and the progress is Homebrew's, the person can read the whole command, and the panel only watches for the
result: the note goes away on the next poll. A message that would appear for nothing is not shown either - the offer
sits there only while a program in the list actually needs Homebrew.

### Memory and monitoring

Two things are called memory and only one can be freed on purpose. Inactive memory is RAM the system keeps as a cache of
files and closed programs; macOS hands it back the moment something needs it, but a person who sees "0.4 GiB free"
worries. `purge` returns it at once, and that is what `Free memory` does. Swap is memory the system wrote to disk because
RAM was short: no supported command empties it, it shrinks when the programs that own it exit, and a restart clears it.
The panel therefore offers one button, not two, and the block says in a sentence what the button cannot do.

The button needs root, so the panel uses macOS's own prompt (`osascript ... with administrator privileges`) rather than
keeping a password of its own: the system draws the dialog, the command is visible in it, and nothing is stored. A
cancelled dialog is an answer, not an error, and it says so.

An engine is watched by its own figures. The Status card shows what a person would otherwise open a terminal for: the
memory the program uses, how long it has been running, and what the last answer was - speed, tokens, seconds and the
time. A slow program then looks slow on the page instead of only in the log.

## Do's and Don'ts

Do: keep one filled action per block and align actions right, show error text that says what to do, add hints under
technical labels, keep a target at least 36 px under a pointer and 44 px under a finger (the kit's `touch:` variant does
the second for free).

Don't: use emoji or check-mark symbols in text, shadows, gradients, animation that moves neighbouring blocks, text
smaller than 14 px, or a second font.
