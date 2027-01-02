# MCP servers

An [MCP](https://modelcontextprotocol.io) server gives the model tools for something else: Notion, a browser, a database. It may be a program that pib starts on your computer, or be at an address, as those of Exa, Firecrawl, Sentry, Notion and Linear are.

## Adding one

```sh
pib mcp add notion --env 'NOTION_TOKEN=${NOTION_TOKEN}' -- npx -y @notionhq/notion-mcp-server
pib mcp add exa https://mcp.exa.ai/mcp
pib mcp add firecrawl --header 'Authorization: Bearer ${FIRECRAWL_API_KEY}' https://mcp.firecrawl.dev/v2/mcp
pib mcp add sentry https://mcp.sentry.dev/mcp
```

Or write `/mcp` and press Ctrl+N. pib shows what it runs, or where it is, and asks you whether it runs. If you say yes, it starts the server, and asks [what the model can use](#what-the-model-can-use) of the tools that it has. The sessions that are open have them from their next message on.

| | |
|---|---|
| `/mcp` | The servers you have and what each one is doing. Enter looks inside, where you can also turn it off or start it again |
| `pib mcp` | The same from a terminal |
| `pib mcp check [name]` | Starts it and says which tools it has, or why it does not work |
| `pib mcp allow <name>` | For one that is written down and has not been allowed, or to change what the model can use of it |
| `pib mcp login <name>`, `pib mcp logout <name>` | [Signs in](#signing-in) to one, and ends that |
| `pib mcp off <name>`, `pib mcp on <name>` | Leaves it out for a while |
| `pib mcp remove <name>` | Takes it off |
| `pib --no-mcp` | None of them this time |

## Signing in

Some servers want to know who you are, as those of Sentry, Notion and Linear do. When you add one in a terminal, pib opens the page to sign in by itself. In `/mcp` it says that it asks you to sign in: Enter looks inside, and **Sign in** opens the page. `pib mcp login <name>` does the same at any time.

pib says where you sign in, what it asks for, and who gets what you allow when that is another address. If the browser is on another machine it can't come back by itself: copy the address that it ends at and paste it in pib.

- **What you allowed is in `mcp-auth.json`**, which only you can read, and which `read` and `grep` don't show to the model. It goes to that server and to who renews it, and to nobody else.
- **pib renews it by itself.** When the server does not want it any more, or a tool needs more than you allowed, the model hears that you have to sign in, and can't do that for you.
- **`pib mcp logout`, or Sign out in `/mcp`, ends it**, here and at the service if it has a way to do that. Taking the server off does too.
- **Two accounts of one service** are two servers with the same address and other names.

pib registers itself as "pib" at each sign-in. Where only known apps can sign in, register one of your own that comes back to `http://127.0.0.1:8765/callback`, and write it in [the file](#the-file):

```json
"example": {
  "url": "https://mcp.example.com/mcp",
  "oauth": { "clientId": "my-app", "clientSecret": "${EXAMPLE_SECRET}", "callbackPort": 8765 }
}
```

pib asks for all that the server says that it has, which may include changing things: many services don't offer less. What the model can do with that is [another matter](#what-the-model-can-use). `scope` in `oauth` asks for less: `"oauth": { "scope": "org:read" }`.

## What the model can use

A server often has tools to look at things and others to change or delete them. Once it has said which ones it has, pib asks you what the model can use:

| | |
|---|---|
| **Read only** | The tools that only look at things. It is this until you answer |
| **Read and write** | All of them, and pib doesn't ask you each time |
| **Choose the tools** | The ones that you pick, one by one. Those that the server gets later stay out |

When all its tools only look, there is nothing to ask. You can change your mind at any time, and it counts at once, for the sessions that are open too: in `/mcp`, inside the server, with **Choose what the model can use**, or with `pib mcp allow <name>`. Without a terminal, `pib mcp add` and `allow` take `--yes --write` for all the tools and `--yes --tools 'find_*,get_issue'` for some.

The model doesn't get the other tools. When it tries one, nothing happens, and it hears that only you can allow it.

Servers say of each tool whether it only looks (`readOnlyHint`), and pib takes their word for it. A tool that says nothing counts as one that changes things, so with some servers the model can't use any until you choose. This is a guard against mistakes of the model, and no protection from a server that lies.

## Before you say yes

**A server can do anything that you can on this computer**, and the model decides when to use those that you let it. Only add those you trust. What pib does:

- **Nothing runs until you allow it.** That also goes for what you copy from elsewhere and for what comes with a project. With another command, folder or variable it is another server, and pib asks again. An entry such as `npx -y something` runs whatever its author publishes next: write the version (`something@1.2.3`) if that matters to you.
- **It does not get the keys of your model providers**, only the variables that its entry names. The question shows them, and says so when one is a key of a provider.
- **Yours start in your home folder**, not in the one that pib is in, where a file could take the place of what you allowed. With `cwd` they start where it says, which `pib mcp add` writes down when the command names a file of the folder you are in. Those of a project start in its folder.
- **One at an address gets what the model asks it**, and that can be anything from the conversation. It has to be `https://`, unless it is on your computer. With another address or key it is another server too. pib does not follow it to another address, where your key would go with it.
- **What its tools return is data.** pib tells the model so, which helps and is no guarantee: a page that it reads may still try to give it orders.

It runs on your computer also when a plugin runs pib's own tools somewhere else.

A [plugin](plugins.md) can look at each call before it runs, and stop it or ask you: its tool is `mcp_call`, with `server`, `tool` and `arguments`.

## What it costs

The tools of one server can take more than all the rest of a request: those of Notion are about 19,000 tokens, and pib's own tools and instructions about 2,000. So the model doesn't get them. It gets one line for each server, about 200 tokens in all, and two tools: `mcp_tools` looks up the ones it needs, and `mcp_call` uses them.

That line is what the model has to know that a server is of use. If you write what it is for (`--about "our tasks and notes"`), it says that; otherwise, how the server describes itself. Its `instructions` are left out, since they would be in every request. The line also has the names of the first tools.

**All your threads share one process of each server.** It starts when the first one needs it, and ends with pib. So what a server keeps, such as the open page of a browser, is the same for all of them. Esc stops only the call at work, if the server knows how to do that.

Without servers, pib sends and weighs the same as before.

## The file

`~/.pib/mcp.json` is in the format of pi, Claude and others, so you can copy their entries into it:

```json
{
  "mcpServers": {
    "notion": {
      "command": "npx",
      "args": ["-y", "@notionhq/notion-mcp-server"],
      "env": { "NOTION_TOKEN": "${NOTION_TOKEN}" },
      "description": "Our tasks and notes",
      "timeout": 120
    },
    "exa": {
      "url": "https://mcp.exa.ai/mcp",
      "headers": { "x-api-key": "${EXA_API_KEY}" }
    }
  }
}
```

- `command` is one program, and `args` what comes after it. They are not a line for a shell.
- `${NAME}` is the value of one of your variables, and `${NAME:-other}` has something for when there is none. It works in `command`, `args`, `env`, `cwd`, `url`, `headers`, `clientId` and `clientSecret`.
- `url` is for one at an address, which speaks streamable HTTP, `headers` is what each request to it has, and `oauth` is for [signing in](#signing-in) with an app of your own.
- `timeout` is how many seconds a call may take, 60 if you don't say. A server that says how it is doing has more.
- `enabled: false` leaves it out.

A project can have its own in `.pib/mcp.json` or `.pi/mcp.json` (`pib mcp add -l` writes the first). They count once you [trust](usage.md#project-trust) the folder, and you allow each one. One with the name of yours takes its place there. An entry with only `"enabled"` turns one of yours on or off in that project.

What you allowed is in `mcp-allowed.json`.

## What is missing

- **Signing in without a browser of yours**, as an app or a company does, and pi's `clientName`, `callbackUrl` and `clientRegistration`.
- **The older kind of address** (`"type": "sse"`). Most of those servers also answer at one that ends in `/mcp`.
- **Resources, prompts and `instructions`** of a server, and what it asks of you or of the model in the middle of a call. Only its tools.
- **Values that run a command** (`"!command"`) in `env` and `headers`.
- pi's `exposure`: all tools are looked up, whatever a server says.

With `--engine pi`, the servers are pi's: `pi mcp list`.
