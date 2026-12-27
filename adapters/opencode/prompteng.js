// prompteng in OpenCode and Kilo Code. It needs the command `prompteng`, and does nothing in a project without prompts.
// Put it into ~/.config/opencode/plugins/ or ~/.config/kilo/plugin/. What it can do there: docs/agents.md.
import { spawn } from "node:child_process"

const COMMAND = ["prompteng", "hook", "--agent", "opencode"]
const HERE = "PROMPTENG_SESSION" // tells the commands that the agent runs which session they are in

export const Prompteng = async ({ client, directory }) => {
  const parents = new Map() // the session that each one works for, or nothing if it is the person's own
  const begun = new Set() // those that a message came to
  const starts = new Map() // what the start of a session said, until a message brings it
  const rounds = new Map() // sessions that go on because the end of their turn was held back, with the reason

  const say = (message) =>
    client.tui.showToast({ body: { title: "prompteng", message, variant: "warning" } }).catch(() => {})

  // Its answer to one event: context, notice, decision and reason, each only if there is one.
  const ask = async (event, session, fields = {}) => {
    const parent = parents.get(session)
    const payload = { hook_event_name: event, session_id: parent || session, cwd: directory, ...fields }
    if (parent) payload.agent_id = session
    try {
      const reply = await run(payload, directory)
      if (reply.notice) say(reply.notice)
      return reply
    } catch (error) {
      say(`prompteng failed, so this step has no prompts and is not verified: ${error.message}`)
      return {}
    }
  }

  const parentOf = async (session) => {
    if (!parents.has(session)) {
      const { data } = await client.session.get({ path: { id: session } }).catch(() => ({}))
      parents.set(session, data?.parentID ?? "")
    }
    return parents.get(session)
  }

  const begin = async (session) => {
    if (begun.has(session)) return
    begun.add(session)
    if (await parentOf(session)) return
    starts.set(session, (await ask("SessionStart", session, { source: "resume" })).context)
  }

  const end = async (session) => {
    if (!begun.has(session) || parents.get(session)) return
    const again = rounds.delete(session)
    const { data } = await client.session.messages({ path: { id: session } })
    const last = data?.at(-1)
    if (last?.info.role !== "assistant" || last.info.error || last.info.summary) return // stopped, or compacted
    const said = last.parts.filter((part) => part.type === "text").map((part) => part.text)
    const reply = await ask("Stop", session, { last_assistant_message: said.join("\n"), stop_hook_active: again })
    if (reply.decision !== "deny") return
    rounds.set(session, reply.reason)
    await client.session.promptAsync({ path: { id: session }, body: { parts: [{ type: "text", text: reply.reason }] } })
  }

  return {
    "chat.message": async ({ sessionID }, { parts }) => {
      await begin(sessionID)
      const first = parts.find((part) => part.type === "text")
      const texts = parts.filter((part) => part.type === "text" && !part.synthetic).map((part) => part.text)
      const prompt = texts.join("\n")
      if (parents.get(sessionID) || !first || prompt === rounds.get(sessionID)) return
      const reply = await ask("UserPromptSubmit", sessionID, { prompt })
      if (reply.decision === "deny") {
        say(reply.reason)
        throw new Error(reply.reason) // which keeps the message from the model
      }
      const text = [starts.get(sessionID), reply.context].filter(Boolean).join("\n\n")
      starts.delete(sessionID)
      // Parts are put in the order of their ids, which are digits and letters after `prt_`. So this one is the first.
      if (text) parts.unshift({ ...first, id: `${first.id.slice(0, 4)}-${first.id.slice(5)}`, text, synthetic: true })
    },
    "tool.execute.before": async ({ tool, sessionID }, { args }) => {
      const reply = await ask("PreToolUse", sessionID, { tool_name: tool, tool_input: args })
      if (reply.decision) throw new Error(reply.reason)
    },
    "tool.execute.after": async ({ tool, sessionID, args }, result) => {
      const output = result.output ?? result.content ?? result // a tool of an MCP server gives a list of parts
      const { context } = await ask("PostToolUse", sessionID, { tool_name: tool, tool_input: args, tool_response: output })
      if (!context) return
      if (typeof output === "string") result.output = `${output}\n\n${context}`
      else if (Array.isArray(output)) output.push({ type: "text", text: context })
      else say(context)
    },
    "shell.env": async ({ sessionID }, { env }) => {
      if (sessionID) env[HERE] = parents.get(sessionID) || sessionID
    },
    event: async ({ event }) => {
      const session = event.properties?.sessionID
      if (event.type === "session.compacted" && !(await parentOf(session))) await ask("PostCompact", session)
      if (event.type === "session.idle") await end(session).catch((error) => say(`The response was not verified: ${error.message}`))
    },
  }
}

const run = (payload, cwd) =>
  new Promise((resolve, reject) => {
    const [program, ...options] = COMMAND
    const child = spawn(program, options, { cwd, env: { ...process.env, [HERE]: payload.session_id } })
    const said = { stdout: "", stderr: "" }
    for (const name of ["stdout", "stderr"]) child[name].setEncoding("utf8").on("data", (text) => (said[name] += text))
    child.on("error", reject)
    child.on("close", (code) => {
      if (code) return reject(new Error(said.stderr.trim() || `exit code ${code}`))
      resolve(said.stdout ? JSON.parse(said.stdout) : {})
    })
    child.stdin.on("error", () => {}) // it ended before it read this, which `close` tells
    child.stdin.end(JSON.stringify(payload))
  })
