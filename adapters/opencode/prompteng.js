// prompteng in OpenCode and Kilo Code. It needs the command `prompteng`, and does nothing in a project without prompts.
// Put it into ~/.config/opencode/plugins/ or ~/.config/kilo/plugin/. What it can do there: docs/agents.md.
import { spawn } from "node:child_process"

const COMMAND = ["prompteng", "hook", "--agent", "opencode"]
const HERE = "PROMPTENG_SESSION" // tells the commands that the agent runs which session they are in

export const Prompteng = async ({ client, directory }) => {
  const parents = new Map() // the person's session that each one works for, or nothing if it is that one
  const begun = new Set() // those that a message came to
  const waiting = new Map() // what a session has still to be told, as at its start, until a message brings it
  const rounds = new Map() // sessions that go on because the end of their turn was held back, with the reason
  const checked = new Map() // the last response of each session that was checked
  const faults = new Map() // that the person may not have seen, for the model to tell with what it gets next
  const told = new Map() // the last one that it got in this turn
  const choice = new Map() // the agent and the model that the person chose for the last message

  const say = (message) =>
    client.tui.showToast({ body: { title: "prompteng", message, variant: "warning" } }).catch(() => {})

  // Its answer to one event: context, notice, decision and reason, each only if there is one.
  const ask = async (event, session, fields = {}) => {
    const parent = parents.get(session)
    const payload = { hook_event_name: event, session_id: parent || session, cwd: directory, ...fields }
    if (parent) payload.agent_id = session
    if (event === "UserPromptSubmit") told.delete(session)
    const reply = await run(payload, directory).catch((error) => {
      const notice = `prompteng failed, so this step has no prompts and is not verified: ${error.message}`
      if (told.get(parent || session) !== notice) faults.set(parent || session, notice)
      return { notice }
    })
    if (reply.notice) say(reply.notice)
    if (!parent && !reply.decision && ["UserPromptSubmit", "PostToolUse"].includes(event)) {
      const fault = faults.get(session)
      if (fault) {
        reply.context = [`Tell the person: ${fault}`, reply.context].filter(Boolean).join("\n\n")
        told.set(session, fault)
        faults.delete(session)
      }
    }
    return reply
  }

  const parentOf = async (session) => {
    if (!parents.has(session)) {
      const { data } = await client.session.get({ path: { id: session } }).catch(() => ({}))
      const parent = data?.parentID ?? ""
      parents.set(session, parent && ((await parentOf(parent)) || parent)) // a subagent can have some of its own
    }
    return parents.get(session)
  }

  const begin = async (session) => {
    if (begun.has(session)) return
    begun.add(session)
    if (await parentOf(session)) return
    waiting.set(session, (await ask("SessionStart", session, { source: "resume" })).context)
  }

  const end = async (session) => {
    if (!begun.has(session) || parents.get(session)) return
    const again = rounds.delete(session)
    const { data } = await client.session.messages({ path: { id: session } }).catch(() => ({}))
    const finished = ({ info }) => info.role === "assistant" && info.time.completed && !info.summary // of a compaction
    const last = data?.findLast(finished)
    if (data && (!last || last.info.id === checked.get(session))) return // there is no new response
    checked.set(session, last?.info.id)
    if (last?.info.error?.name === "MessageAbortedError") return // the person stopped it
    const texts = last?.parts.filter((part) => part.type === "text").map((part) => part.text)
    const said = texts?.join("\n") ?? null // which counts as not verified
    const reply = await ask("Stop", session, { last_assistant_message: said, stop_hook_active: again })
    if (reply.decision !== "deny") return
    rounds.set(session, reply.reason)
    // Without a choice OpenCode takes its default agent, which may do more than the one that the person chose.
    const kept = waiting.get(session)
    waiting.delete(session)
    const parts = [{ type: "text", text: reply.reason }]
    if (kept) parts.unshift({ type: "text", text: kept, synthetic: true })
    const body = { ...choice.get(session), parts }
    const { error } = await client.session.promptAsync({ path: { id: session }, body }).catch((error) => ({ error }))
    if (!error) return
    rounds.delete(session)
    if (kept) waiting.set(session, kept)
    say(reply.reason)
  }

  return {
    "chat.message": async ({ sessionID }, { message, parts }) => {
      await begin(sessionID)
      const texts = parts.filter((part) => part.type === "text" && !part.synthetic).map((part) => part.text)
      const prompt = texts.join("\n")
      if (parents.get(sessionID) || !parts.length || prompt === rounds.get(sessionID)) return
      const reply = await ask("UserPromptSubmit", sessionID, { prompt })
      if (reply.decision === "deny") {
        say(reply.reason)
        throw new Error(reply.reason) // which keeps the message from the model
      }
      const { variant, ...model } = message.model ?? {}
      choice.set(sessionID, { agent: message.agent, model, variant })
      const text = [waiting.get(sessionID), reply.context].filter(Boolean).join("\n\n")
      waiting.delete(sessionID)
      // Parts are put in the order of their ids, which are digits and letters after `prt_`. So this one is the first.
      const { id, messageID } = parts[0]
      const part = { id: `${id.slice(0, 4)}-${id.slice(5)}`, messageID, sessionID, type: "text", text, synthetic: true }
      if (text) parts.unshift(part)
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
      else {
        say(context)
        if (!parents.get(sessionID)) waiting.set(sessionID, [waiting.get(sessionID), context].filter(Boolean).join("\n\n"))
      }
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
    child.on("close", (code, signal) => {
      if (code !== 0) return reject(new Error(said.stderr.trim() || `it ended with ${signal ?? code}`))
      try {
        resolve(JSON.parse(said.stdout || "{}"))
      } catch (error) {
        reject(error)
      }
    })
    child.stdin.on("error", () => {}) // it ended before it read this, which `close` tells
    child.stdin.end(JSON.stringify(payload))
  })
