#!/usr/bin/env node
/**
 * Zero-dependency release packager for Habitly Pro v1.2.0.
 * Uses only Node.js built-ins (fs, path, zlib) to build:
 *   releases/v1.2.0/habitly-pro-v1.2.0-source.zip
 */

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import zlib from "node:zlib";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");
const RELEASE_DIR = path.join(ROOT, "releases", "v1.2.0");
const OUT_ZIP = path.join(RELEASE_DIR, "habitly-pro-v1.2.0-source.zip");

const SETUP_MD = `# Habitly Pro v1.2.0 — Self-Hosting & Smart-RPC Setup Guide

Follow these steps to deploy your own copy of **Habitly Pro** on GitHub Pages and connect it to **Smart-RPC** for automatic desktop & gaming telemetry.

---

## 1. Unzip the Release Package

Extract \`habitly-pro-v1.2.0-source.zip\` into a new folder or your GitHub repository root.

Included files:
- \`index.html\`, \`src/\`, \`styles/\` — Modular Habitly Pro web application
- \`firebase.config.example.js\` — Blank Firebase Web App template
- \`firestore.rules\` — Firestore security rules for \`users/{userId}\`, \`telemetry/{date}\`, and immutable \`dayLocks/{date}\`
- \`smart-rpc-bridge/\` — \`habitly_bridge.py\`, \`rpc_config.example.json\`, and \`habitly-service-account.example.json\`

---

## 2. Create & Configure Your Firebase Project

1. Go to the [Firebase Console](https://console.firebase.google.com/) and create a project.
2. Enable **Authentication → Sign-in method → Google**.
3. Under **Authentication → Settings → Authorized domains**, add your GitHub Pages domain (e.g. \`your-username.github.io\`) and \`localhost\` for local testing.
4. Create a **Firestore Database** in production mode.
5. Open **Firestore Database → Rules** and paste the contents of \`firestore.rules\`, then click **Publish**.
6. Go to **Project Settings → General → Your apps**, register a **Web App**, and copy the \`firebaseConfig\` object.
7. Paste your \`firebaseConfig\` into \`src/config/firebase.js\` (use \`firebase.config.example.js\` as your template).

---

## 3. Deploy to GitHub Pages

1. Commit and push \`index.html\`, \`src/\`, and \`styles/\` to your GitHub repository's \`main\` branch.
2. In your GitHub repository, open **Settings → Pages**.
3. Under **Build and deployment**, select **Deploy from a branch**, choose \`main\` and \`/ (root)\`, and save.
4. Open your published URL (\`https://<username>.github.io/<repo>/\`) and sign in with Google.

---

## 4. Connect Smart-RPC Desktop Telemetry (Optional)

1. In Firebase Console → **Project Settings → Service accounts**, click **Generate new private key**.
2. Save the downloaded JSON file as \`RPC Assets/habitly-service-account.json\` (never commit this file).
3. In Habitly Pro → **Settings**, copy **Your UID**.
4. Configure \`RPC Assets/rpc_config.json\` (using \`smart-rpc-bridge/rpc_config.example.json\` as reference):
   - Set \`"habitly_uid"\` to your copied UID.
   - Set \`"habitly_service_account_path"\` to \`"habitly-service-account.json"\`.
   - Toggle \`"discord_rpc_enabled"\` and \`"habitly_telemetry_enabled"\` independently anytime!
5. Launch Smart-RPC (\`python source_code.py\` inside \`RPC Assets/\`). Telemetry flushes every 5 minutes and on clean exit to \`users/{uid}/telemetry/{YYYY-MM-DD}\`.
`;

// Precompute standard IEEE 802.3 CRC-32 table
const CRC_TABLE = new Uint32Array(256);
for (let i = 0; i < 256; i++) {
  let c = i;
  for (let k = 0; k < 8; k++) {
    c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  }
  CRC_TABLE[i] = c >>> 0;
}

function crc32(buf) {
  let crc = 0xffffffff;
  for (let i = 0; i < buf.length; i++) {
    crc = CRC_TABLE[(crc ^ buf[i]) & 0xff] ^ (crc >>> 8);
  }
  return (crc ^ 0xffffffff) >>> 0;
}

function dosDateTime(date = new Date()) {
  const year = Math.max(1980, date.getFullYear());
  const dosTime =
    ((date.getHours() & 0x1f) << 11) |
    ((date.getMinutes() & 0x3f) << 5) |
    ((date.getSeconds() >> 1) & 0x1f);
  const dosDate =
    (((year - 1980) & 0x7f) << 9) |
    (((date.getMonth() + 1) & 0x0f) << 5) |
    (date.getDate() & 0x1f);
  return { dosTime, dosDate };
}

function buildZip(entries) {
  const localParts = [];
  const centralParts = [];
  let offset = 0;
  const { dosTime, dosDate } = dosDateTime();

  for (const entry of entries) {
    const nameBuf = Buffer.from(entry.zipPath, "utf8");
    const raw = entry.data;
    const crc = crc32(raw);
    const compressed = zlib.deflateRawSync(raw, { level: 9 });
    const useDeflate = compressed.length < raw.length;
    const method = useDeflate ? 8 : 0;
    const payload = useDeflate ? compressed : raw;

    const localHeader = Buffer.alloc(30);
    localHeader.writeUInt32LE(0x04034b50, 0);
    localHeader.writeUInt16LE(20, 4); // version needed
    localHeader.writeUInt16LE(0x0800, 6); // UTF-8 flag
    localHeader.writeUInt16LE(method, 8);
    localHeader.writeUInt16LE(dosTime, 10);
    localHeader.writeUInt16LE(dosDate, 12);
    localHeader.writeUInt32LE(crc, 14);
    localHeader.writeUInt32LE(payload.length, 18);
    localHeader.writeUInt32LE(raw.length, 22);
    localHeader.writeUInt16LE(nameBuf.length, 26);
    localHeader.writeUInt16LE(0, 28);

    localParts.push(localHeader, nameBuf, payload);

    const centralHeader = Buffer.alloc(46);
    centralHeader.writeUInt32LE(0x02014b50, 0);
    centralHeader.writeUInt16LE(20, 4);
    centralHeader.writeUInt16LE(20, 6);
    centralHeader.writeUInt16LE(0x0800, 8);
    centralHeader.writeUInt16LE(method, 10);
    centralHeader.writeUInt16LE(dosTime, 12);
    centralHeader.writeUInt16LE(dosDate, 14);
    centralHeader.writeUInt32LE(crc, 16);
    centralHeader.writeUInt32LE(payload.length, 20);
    centralHeader.writeUInt32LE(raw.length, 24);
    centralHeader.writeUInt16LE(nameBuf.length, 28);
    centralHeader.writeUInt16LE(0, 30);
    centralHeader.writeUInt16LE(0, 32);
    centralHeader.writeUInt16LE(0, 34);
    centralHeader.writeUInt16LE(0, 36);
    centralHeader.writeUInt32LE(0, 38);
    centralHeader.writeUInt32LE(offset, 42);

    centralParts.push(centralHeader, nameBuf);
    offset += localHeader.length + nameBuf.length + payload.length;
  }

  const centralSize = centralParts.reduce((sum, b) => sum + b.length, 0);
  const eocd = Buffer.alloc(22);
  eocd.writeUInt32LE(0x06054b50, 0);
  eocd.writeUInt16LE(0, 4);
  eocd.writeUInt16LE(0, 6);
  eocd.writeUInt16LE(entries.length, 8);
  eocd.writeUInt16LE(entries.length, 10);
  eocd.writeUInt32LE(centralSize, 12);
  eocd.writeUInt32LE(offset, 16);
  eocd.writeUInt16LE(0, 20);

  return Buffer.concat([...localParts, ...centralParts, eocd]);
}

function collectFiles(absDir, zipPrefix) {
  const results = [];
  const items = fs.readdirSync(absDir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name));
  for (const item of items) {
    const abs = path.join(absDir, item.name);
    const rel = `${zipPrefix}/${item.name}`;
    if (item.isDirectory()) {
      results.push(...collectFiles(abs, rel));
    } else if (item.isFile()) {
      results.push({ zipPath: rel, data: fs.readFileSync(abs) });
    }
  }
  return results;
}

function main() {
  const entries = [
    { zipPath: "index.html", data: fs.readFileSync(path.join(ROOT, "index.html")) },
    ...collectFiles(path.join(ROOT, "src"), "src"),
    ...collectFiles(path.join(ROOT, "styles"), "styles"),
    ...collectFiles(path.join(ROOT, "assets"), "assets"),
    {
      zipPath: "firebase.config.example.js",
      data: fs.readFileSync(path.join(ROOT, "firebase.config.example.js"))
    },
    {
      zipPath: "firestore.rules",
      data: fs.readFileSync(path.join(ROOT, "firestore.rules"))
    },
    {
      zipPath: "smart-rpc-bridge/habitly_auth.py",
      data: fs.readFileSync(path.join(ROOT, "RPC Assets", "smartrpc", "habitly_auth.py"))
    },
    {
      zipPath: "smart-rpc-bridge/habitly_bridge.py",
      data: fs.readFileSync(path.join(ROOT, "RPC Assets", "smartrpc", "habitly_bridge.py"))
    },
    {
      zipPath: "smart-rpc-bridge/rpc_config.example.json",
      data: fs.readFileSync(path.join(ROOT, "RPC Assets", "rpc_config.example.json"))
    },
    {
      zipPath: "smart-rpc-bridge/habitly-service-account.example.json",
      data: fs.readFileSync(path.join(ROOT, "RPC Assets", "habitly-service-account.example.json"))
    },
    {
      zipPath: "SETUP.md",
      data: Buffer.from(SETUP_MD, "utf8")
    }
  ];

  fs.mkdirSync(RELEASE_DIR, { recursive: true });
  const zipBuffer = buildZip(entries);
  fs.writeFileSync(OUT_ZIP, zipBuffer);
  console.log(`Built ${path.relative(ROOT, OUT_ZIP)} (${entries.length} files, ${zipBuffer.length} bytes)`);
}

main();
