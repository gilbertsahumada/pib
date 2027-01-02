# What's new

What changes for whoever uses pib, newest first. `pib docs changelog` prints it, and each [release](https://github.com/gilbertsahumada/pib/releases) has its part.

## Unreleased

### New

- **MCP servers.** `pib mcp add exa https://mcp.exa.ai/mcp`, or `/mcp`, gives the model the tools of a server, after you allow it: one at an address, or a program that runs on your computer, as in `pib mcp add notion -- npx -y @notionhq/notion-mcp-server`. The model looks up the tools it needs, so a server adds one line to each request and not thousands of tokens, and all your threads share one process. Once a server has said which tools it has, you choose what the model can use: those that only read, all of them, or the ones that you pick. Those of Sentry, Notion, Linear and others like them open the page to sign in by themselves: `pib mcp add sentry https://mcp.sentry.dev/mcp`. ([#103](https://github.com/gilbertsahumada/pib/pull/103), [#105](https://github.com/gilbertsahumada/pib/pull/105), [#107](https://github.com/gilbertsahumada/pib/pull/107), [#108](https://github.com/gilbertsahumada/pib/pull/108), [how](mcp.md))
- **Keep what you use from outside at hand.** Drop a folder and pib offers to save it as a reference of the project, with when to use it. It comes first in `@`, and the model and its threads know where it is. `/references` has them all. ([#99](https://github.com/gilbertsahumada/pib/pull/99))
- **Your agents can work in a sandbox.** With the plugin `sandbox`, their commands run in Docker, InstaBox or Daytona instead of on your computer, and the files come back to your folder. ([#104](https://github.com/gilbertsahumada/pib/pull/104))

### Fixed

- With `grep`, `find` and `ls` on, or plugins with many optional parameters, Claude models up to 5.5 refused the first request of each session, and after that no tool had its arguments checked. Now the request fits, and only the tools that are too many go unchecked. ([#101](https://github.com/gilbertsahumada/pib/pull/101))
- A swarm with a file as the folder of one agent started the others and lost that one. Now none starts, and the model is told why. ([#101](https://github.com/gilbertsahumada/pib/pull/101))
- `/max-cost` written as soon as pib opens was accepted for a model whose price is not known, and could not be kept. Now pib says so and goes back to the limit there was. ([#102](https://github.com/gilbertsahumada/pib/pull/102))
- With a plugin that runs the commands, such as `sandbox`, a swarm said "tests pass in 2 of 8" when all eight had passed, and left out the files that their commands changed. ([#106](https://github.com/gilbertsahumada/pib/pull/106))

## 0.1.3-alpha (2027-01-01)

### New

- **A plugin can do the work of pib's tools.** `read`, `bash`, `edit` and the rest can run in a container or on another computer, and the model notices nothing. ([#96](https://github.com/gilbertsahumada/pib/pull/96))

### Better

- A very fast answer shows sooner, with less than half of the processor time. ([#83](https://github.com/gilbertsahumada/pib/pull/83))
- A long session opens in two thirds of the time and memory. ([#84](https://github.com/gilbertsahumada/pib/pull/84))
- pib speaks plainer: `/settings` says "yes", "no limit" or "one at a time" and keeps its values in one column, `/help` is aligned, an error says what could not be done, and output that is cut says which key shows it all. ([#91](https://github.com/gilbertsahumada/pib/pull/91))
- In a narrow window, or with a long path, the first lines no longer break in pieces. ([#91](https://github.com/gilbertsahumada/pib/pull/91))
- While a request is sent again there is one line that says when and why, and an error is said once. A message that got no answer goes back to the box. ([#88](https://github.com/gilbertsahumada/pib/pull/88))
- `/diff` shows what a thread did as the edits of a chat, with colors, line numbers and its name. `/discard` asks with a list that starts at "No, keep it", instead of a second command. ([#92](https://github.com/gilbertsahumada/pib/pull/92))
- The first start is easier: the question about trusting a folder has colors and arrows and starts at the answer that risks nothing, and `/login` begins with Claude, GPT, Gemini and OpenRouter. The question about a session that is open elsewhere looks the same. ([#93](https://github.com/gilbertsahumada/pib/pull/93))

### Fixed

- pib could say that nothing was left of a folder when git had brought its branch back while it was being deleted. ([#95](https://github.com/gilbertsahumada/pib/pull/95))
- A message written as soon as `pib -c` opened went without what the main session still had to know about its threads. Now it waits that instant. ([#94](https://github.com/gilbertsahumada/pib/pull/94))
- Making the window narrower left copies of the box, or of the threads at work, on the screen. ([#87](https://github.com/gilbertsahumada/pib/pull/87))
- The board said "done" of a thread that had ended with a question for you. Now it shows the question. ([#87](https://github.com/gilbertsahumada/pib/pull/87))
- When a plugin that stays running died but had left something open, the next question to it waited 5 seconds and was lost. Now it starts again and gets it. ([#72](https://github.com/gilbertsahumada/pib/issues/72))

## 0.1.2-alpha (2027-01-01)

### New

- **Go through your project with `@`.** The arrows open folders and go back, typing searches files and folders by name, and the file you are on is shown beside the list. ([#69](https://github.com/gilbertsahumada/pib/pull/69))
- **Drop files on the terminal.** The box shows a short name instead of a long path, and the model sees the images. Those that are too big go smaller. ([#73](https://github.com/gilbertsahumada/pib/pull/73))
- **See the images you drop.** Small under the box, and beside the list of `@`. Sharp in Ghostty and Kitty, in blocks of color in other terminals. ([#77](https://github.com/gilbertsahumada/pib/pull/77))
- **Icons for files and folders.** `@` and what you drop say at a glance what each thing is. In Ghostty, Kitty and WezTerm there is nothing to install. ([#78](https://github.com/gilbertsahumada/pib/pull/78))
- **See, apply or throw away what a thread did.** `/diff`, `/apply` and `/discard` work on the folder of a thread, and on the candidates of a `megacook`. A second `/apply` brings only what is new. ([#61](https://github.com/gilbertsahumada/pib/pull/61), [#74](https://github.com/gilbertsahumada/pib/pull/74))
- **Another program can drive the threads.** `pib --mode rpc --threads` [speaks JSON](rpc.md): threads, what they changed, questions and limits, for an app or a script. ([#64](https://github.com/gilbertsahumada/pib/pull/64), [#76](https://github.com/gilbertsahumada/pib/pull/76))

### Fixed

- What you said to a thread was lost for the main session if you closed pib while the thread was at work. ([#81](https://github.com/gilbertsahumada/pib/pull/81))
- A thread that was stopped just as it began to answer could stay at work for ever. ([#75](https://github.com/gilbertsahumada/pib/pull/75))
- A thread could be left without its folder, and with a branch too many, when another pib was cleaning. ([#68](https://github.com/gilbertsahumada/pib/pull/68))
- A folder could never be cleaned if pib was killed while it saved the work in it. ([#68](https://github.com/gilbertsahumada/pib/pull/68))

## 0.1.1-alpha (2027-01-01)

### New

- **Three columns.** Ctrl+N, or `/columns`: your projects, the chat and its threads side by side. Keep asking while they work, or talk to a thread directly. `/btw` asks something on the side. ([#33](https://github.com/gilbertsahumada/pib/pull/33))
- **Nothing is left on your disk.** Deleting a session takes the folders of its threads with it. Work that is nowhere else is saved in a local branch first, and `/clean` shows what older sessions left. ([#52](https://github.com/gilbertsahumada/pib/pull/52))
- **A model for the threads.** A strong one to talk to and a cheap one for the work: `/settings` → Model of the threads. ([#44](https://github.com/gilbertsahumada/pib/pull/44))
- **Plugins in TypeScript**, with Node, Bun or Deno and nothing to install. Plugins also hear what happens in a session and can stay running. ([#43](https://github.com/gilbertsahumada/pib/pull/43), [#33](https://github.com/gilbertsahumada/pib/pull/33))
- **An example plugin that searches the web** and reads pages, without an account. ([#42](https://github.com/gilbertsahumada/pib/pull/42))
- **pib carries its documentation, its own source and Blood's guide**: `pib docs` and `pib self`, which builds the next pib. ([#38](https://github.com/gilbertsahumada/pib/pull/38))
- **Six effects** for how a swarm appears, and two looks, black and blood. Choose in `/settings`. ([#34](https://github.com/gilbertsahumada/pib/pull/34), [#54](https://github.com/gilbertsahumada/pib/pull/54))
- **Hide more variables from commands** with `bashHiddenEnv`. ([#41](https://github.com/gilbertsahumada/pib/pull/41))

### Better

- Threads hear of each other sooner, and two that wait for each other no longer stand still. ([#53](https://github.com/gilbertsahumada/pib/pull/53))
- pib starts lighter, and sleeps when nothing happens. ([#33](https://github.com/gilbertsahumada/pib/pull/33))
- It starts with the black look. Your own `theme` stays. ([#60](https://github.com/gilbertsahumada/pib/pull/60))
- There is a [site with the documentation](https://gilbertsahumada.github.io/pib/). ([#36](https://github.com/gilbertsahumada/pib/pull/36))

### Fixed

- Typing `grind it` ended pib on a machine that had been on for more than a day. ([#46](https://github.com/gilbertsahumada/pib/pull/46))
- Two pibs could open the same session, and what one of them said was lost. Now the second one asks. ([#57](https://github.com/gilbertsahumada/pib/pull/57))
- What a thread changed through commands did not count as changed. ([#35](https://github.com/gilbertsahumada/pib/pull/35))

## 0.1.0-alpha (2026-12-31)

The first release: pi rewritten in Blood, with [threads and swarms](threads.md). `swarm it`, `zerg it`, `megacook`, `grind it` and `delusional` start many agents from one line, with a [spending limit](usage.md#spending-limit).
