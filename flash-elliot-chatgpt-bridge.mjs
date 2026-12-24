#!/usr/bin/env node
// FLASH Elliot ChatGPT sign-in bridge.
// Integrates OpenAI's official local-app Sign in with ChatGPT DevKit.
// The DevKit is noncommercial-only; preserve its upstream license when installed.
import net from "node:net";
import os from "node:os";
import path from "node:path";
import fs from "node:fs";
import { spawn, spawnSync } from "node:child_process";
import { randomBytes, createCipheriv, createDecipheriv } from "node:crypto";
import { createChatGPT } from "./sdk/local/dist/index.js";

const appId = "flash-elliot-mini-chat";
const socketPath = process.env.XDG_RUNTIME_DIR
  ? path.join(process.env.XDG_RUNTIME_DIR, "flash-elliot-chatgpt.sock")
  : path.join(process.env.XDG_CACHE_HOME || path.join(os.homedir(), ".cache"), "flash-elliot-widgets", "chatgpt.sock");
const storageDir = path.join(process.env.XDG_CONFIG_HOME || path.join(os.homedir(), ".config"), "flash-elliot-widgets", "chatgpt");
const SERVICE = "flash-elliot-mini-chat";
const KEY_NAME = "oauth-encryption-key";

function secretTool(args, input) {
  const result = spawnSync("secret-tool", args, {
    input,
    encoding: "utf8",
    timeout: 5000,
    env: { ...process.env, GIO_USE_VFS: "local" },
    maxBuffer: 4096,
  });
  if (result.error) throw new Error("Linux Secret Service is unavailable: " + result.error.message);
  if (result.status !== 0) throw new Error("Linux Secret Service rejected the credential operation.");
  return (result.stdout || "").trim();
}

function getMasterKey() {
  let value = "";
  const lookup = spawnSync("secret-tool", ["lookup", "service", SERVICE, "item", KEY_NAME], {
    encoding: "utf8", timeout: 3000, maxBuffer: 4096,
  });
  if (lookup.error) throw new Error("Install libsecret-tools and unlock a desktop keyring.");
  if (lookup.status === 0) value = (lookup.stdout || "").trim();
  if (value) {
    const key = Buffer.from(value, "base64");
    if (key.length !== 32) throw new Error("The stored ChatGPT keyring entry is invalid.");
    return key;
  }
  if (lookup.status !== 1) throw new Error("Unlock the Linux Secret Service keyring and try again.");
  const key = randomBytes(32);
  secretTool(["store", "--label=FLASH Elliot ChatGPT credential encryption", "service", SERVICE, "item", KEY_NAME], key.toString("base64"));
  const verify = secretTool(["lookup", "service", SERVICE, "item", KEY_NAME]);
  if (verify !== key.toString("base64")) throw new Error("Could not verify the keyring encryption key.");
  return key;
}

const credentialEncryption = {
  id: "flash-secret-service-aes256gcm-v1",
  async isAvailable() {
    try {
      if (!process.env.DBUS_SESSION_BUS_ADDRESS) return false;
      getMasterKey();
      return true;
    } catch { return false; }
  },
  async encrypt(plaintext) {
    const key = getMasterKey();
    const nonce = randomBytes(12);
    const cipher = createCipheriv("aes-256-gcm", key, nonce);
    const data = Buffer.concat([cipher.update(plaintext, "utf8"), cipher.final()]);
    const tag = cipher.getAuthTag();
    return Buffer.concat([Buffer.from("FSG1"), nonce, tag, data]);
  },
  async decrypt(ciphertext) {
    const data = Buffer.from(ciphertext);
    if (data.length < 32 || data.subarray(0, 4).toString() !== "FSG1") throw new Error("Invalid encrypted ChatGPT credential record.");
    const key = getMasterKey();
    const decipher = createDecipheriv("aes-256-gcm", key, data.subarray(4, 16));
    decipher.setAuthTag(data.subarray(16, 32));
    return Buffer.concat([decipher.update(data.subarray(32)), decipher.final()]).toString("utf8");
  },
};

function openBrowser(url) {
  const parsed = new URL(url);
  if (parsed.protocol !== "https:" || !["auth.openai.com", "chatgpt.com"].includes(parsed.hostname)) {
    throw new Error("Unexpected ChatGPT sign-in destination.");
  }
  const child = spawn("xdg-open", [parsed.href], { detached: true, stdio: "ignore" });
  child.unref();
}

let activeController;

const client = createChatGPT({
  appName: "FLASH Elliot Mini Chat",
  appId,
  redirectPort: 0,
  storageDir,
  credentialEncryption,
  openBrowser,
});

function send(socket, value) {
  try { socket.write(JSON.stringify(value) + "\n"); } catch { /* closed renderer */ }
}

function cleanMessages(messages) {
  if (!Array.isArray(messages)) throw new Error("Messages must be an array.");
  return messages.slice(-24).map((item) => {
    if (!item || !["user", "assistant", "developer"].includes(item.role) ||
        typeof item.content !== "string" || item.content.length > 24000) {
      throw new Error("A chat message is invalid or too large.");
    }
    return { role: item.role, content: item.content };
  });
}

async function handle(request, socket) {
  const action = request.action;
  if (action === "status") {
    const session = await client.getSession();
    const profiles = await client.listProfiles();
    send(socket, { type: "result", session, profiles });
    return;
  }
  if (action === "signin") {
    send(socket, { type: "status", message: "Complete sign-in in your browser." });
    const session = await client.signIn({ label: "FLASH Mini Chat" });
    send(socket, { type: "result", session, profiles: await client.listProfiles() });
    return;
  }
  if (action === "disconnect") {
    await client.disconnect();
    send(socket, { type: "result", session: await client.getSession(), profiles: await client.listProfiles() });
    return;
  }
  if (action === "models") {
    const models = await client.listModels();
    send(socket, { type: "result", models, session: await client.getSession() });
    return;
  }
  if (action === "cancel") {
    if (activeController) activeController.abort();
    send(socket, { type: "result", cancelled: true });
    return;
  }

  if (action === "shutdown") {
    if (activeController) activeController.abort();
    send(socket, { type: "result", shutdown: true });
    setImmediate(shutdown);
    return;
  }
  if (action === "send") {
    const session = await client.getSession();
    if (session.status !== "connected" || !session.sharing) {
      throw new Error("Sign in and explicitly enable ChatGPT plan usage for this app before sending.");
    }
    if (activeController) throw new Error("A ChatGPT response is already running.");
    const messages = cleanMessages(request.messages);
    const model = typeof request.model === "string" && request.model.length <= 200 ? request.model : "";
    if (!model) throw new Error("Choose a model from the signed-in ChatGPT model list.");
    const controller = new AbortController();
    activeController = controller;
    const timer = setTimeout(() => controller.abort(), 180000);
    try {
      const result = await client.streamResponse({
        model,
        input: messages,
        instructions: "You are FLASH Mini Chat, a compact desktop assistant. Be accurate and distinguish observed data from assumptions.",
        signal: controller.signal,
        onDelta: (delta) => send(socket, { type: "delta", delta }),
      });
      send(socket, { type: "done", text: result.text });
    } finally {
      clearTimeout(timer);
      if (activeController === controller) activeController = undefined;
    }
    return;
  }
  throw new Error("Unsupported ChatGPT bridge action.");
}

const server = net.createServer((socket) => {
  socket.setTimeout(610000);
  let buffer = "";
  socket.on("data", async (chunk) => {
    buffer += chunk.toString("utf8");
    if (buffer.length > 1024 * 1024) {
      send(socket, { type: "error", message: "Request too large." });
      socket.destroy();
      return;
    }
    const newline = buffer.indexOf("\n");
    if (newline < 0) return;
    const line = buffer.slice(0, newline);
    buffer = "";
    try {
      const request = JSON.parse(line);
      await handle(request, socket);
    } catch (error) {
      send(socket, { type: "error", message: error instanceof Error ? error.message.slice(0, 500) : "ChatGPT request failed." });
    } finally {
      if (!socket.destroyed) socket.end();
    }
  });
});

try { fs.mkdirSync(path.dirname(socketPath), { recursive: true, mode: 0o700 }); } catch {}
try { fs.unlinkSync(socketPath); } catch {}
server.listen(socketPath, () => {
  try { fs.chmodSync(socketPath, 0o600); } catch {}
});
server.on("error", (error) => {
  process.stderr.write("FLASH ChatGPT bridge: " + error.message + "\n");
  process.exitCode = 1;
});
function shutdown() {
  server.close(() => {
    try { fs.unlinkSync(socketPath); } catch {}
    process.exit(0);
  });
}
process.on("SIGTERM", shutdown);
process.on("SIGINT", shutdown);
