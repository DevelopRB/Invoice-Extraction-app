const { app, BrowserWindow, Menu, dialog, ipcMain, shell } = require("electron");
const { autoUpdater } = require("electron-updater");
const { spawn } = require("child_process");
const fs = require("fs");
const net = require("net");
const path = require("path");
const { createLogger } = require("./logger");

const repoRoot = path.resolve(__dirname, "..");
let backend = null;
let mainWindow = null;
let quitting = false;
let log = null;
let manualCheck = null;
let stderrTail = "";

function freePort(start) {
  return new Promise((resolve) => {
    const server = net.createServer();
    server.once("error", () => resolve(freePort(start + 1)));
    server.listen(start, "127.0.0.1", () => {
      const { port } = server.address();
      server.close(() => resolve(port));
    });
  });
}

function backendLaunch() {
  if (app.isPackaged) {
    const exe = path.join(process.resourcesPath, "backend", "invoice-backend.exe");
    return { command: exe, args: [], cwd: path.dirname(exe) };
  }
  const python = path.join(repoRoot, "backend", ".venv", "Scripts", "python.exe");
  return {
    command: python,
    args: [path.join(repoRoot, "backend", "desktop_entry.py")],
    cwd: path.join(repoRoot, "backend"),
  };
}

function startBackend(port) {
  const launch = backendLaunch();
  if (!fs.existsSync(launch.command)) {
    throw new Error(`Invoice service was not found at ${launch.command}`);
  }
  const backendLog = fs.createWriteStream(path.join(log.directory, "backend.log"), { flags: "a" });
  backend = spawn(launch.command, launch.args, {
    cwd: launch.cwd,
    env: {
      ...process.env,
      INVOICE_PORT: String(port),
      INVOICE_DATA_DIR: app.getPath("userData"),
      INVOICE_STATIC_DIR: app.isPackaged ? "" : path.join(repoRoot, "frontend", "dist"),
    },
    windowsHide: true,
  });
  stderrTail = "";
  backend.stdout?.pipe(backendLog);
  backend.stderr?.on("data", (chunk) => {
    stderrTail = `${stderrTail}${chunk.toString()}`.slice(-8000);
  });
  backend.stderr?.pipe(backendLog);
  backend.on("exit", (code, signal) => {
    if (quitting || !code) return;
    const detail = [
      `The invoice service stopped (code ${code}${signal ? `, signal ${signal}` : ""}).`,
      stderrTail.trim(),
    ]
      .filter(Boolean)
      .join("\n");
    log.crash(detail);
    dialog.showErrorBox(
      "Invoice Data Extractor",
      `The local service stopped (code ${code}). The details were saved in the log folder.`,
    );
  });
  log.info(`Invoice service started on port ${port}`);
}

function stopBackend() {
  if (!backend || backend.killed) return;
  backend.kill();
  backend = null;
}

async function waitForService(port) {
  const url = `http://127.0.0.1:${port}/api/health`;
  for (let attempt = 0; attempt < 80; attempt += 1) {
    try {
      const response = await fetch(url);
      if (response.ok) return `http://127.0.0.1:${port}/`;
    } catch {
      // The service is still starting.
    }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error("The invoice service did not start. See the log folder for backend.log.");
}

function finishManualCheck(result) {
  if (!manualCheck) return;
  const resolve = manualCheck;
  manualCheck = null;
  resolve(result);
}

function setupUpdater() {
  autoUpdater.autoDownload = false;
  autoUpdater.autoInstallOnAppQuit = true;
  autoUpdater.on("update-available", (info) => {
    log.info(`Update available: ${info.version}`);
    finishManualCheck({
      status: "available",
      version: info.version,
      message: `Version ${info.version} is ready to download.`,
    });
    dialog
      .showMessageBox({
        type: "info",
        buttons: ["Download update", "Later"],
        defaultId: 0,
        cancelId: 1,
        title: "Update available",
        message: `Version ${info.version} is ready.`,
        detail: "Your current invoices stay on this computer. Download the update, then restart when you are ready.",
      })
      .then(({ response }) => {
        if (response === 0) autoUpdater.downloadUpdate();
      });
  });
  autoUpdater.on("update-not-available", () => {
    const message = `Version ${app.getVersion()} is the latest.`;
    log.info(message);
    if (manualCheck) {
      dialog.showMessageBox({ type: "info", title: "No update", message });
    }
    finishManualCheck({ status: "current", version: app.getVersion(), message });
  });
  autoUpdater.on("update-downloaded", () => {
    log.info("Update downloaded");
    dialog
      .showMessageBox({
        type: "info",
        buttons: ["Restart now", "Later"],
        defaultId: 0,
        cancelId: 1,
        title: "Update ready",
        message: "The new version has been downloaded.",
        detail: "Restart the app to finish installing it.",
      })
      .then(({ response }) => {
        if (response === 0) {
          quitting = true;
          stopBackend();
          autoUpdater.quitAndInstall(false, true);
        }
      });
  });
  autoUpdater.on("error", (error) => {
    const message = error?.message || "The update check failed.";
    log.error(`Update check failed: ${message}`);
    if (manualCheck) {
      dialog.showMessageBox({
        type: "error",
        title: "Update check failed",
        message: "Could not check for updates.",
        detail: `${message}\n\nThe details were saved in the log folder.`,
      });
    }
    finishManualCheck({ status: "error", version: app.getVersion(), message });
  });
}

function checkForUpdates() {
  if (!app.isPackaged) {
    return Promise.resolve({
      status: "unavailable",
      version: app.getVersion(),
      message: "Update checks run in the installed app. This development copy does not contact GitHub.",
    });
  }
  if (manualCheck) {
    return Promise.resolve({
      status: "checking",
      version: app.getVersion(),
      message: "An update check is already running.",
    });
  }
  return new Promise((resolve) => {
    manualCheck = resolve;
    autoUpdater.checkForUpdates().catch((error) => {
      const message = error?.message || "The update check failed.";
      log.error(message);
      finishManualCheck({ status: "error", version: app.getVersion(), message });
    });
  });
}

function openHowTo() {
  if (!mainWindow) return;
  const current = mainWindow.webContents.getURL();
  if (!current) return;
  mainWindow.loadURL(new URL("/how-to", current).toString());
  if (mainWindow.isMinimized()) mainWindow.restore();
  mainWindow.focus();
}

function installMenu() {
  const menu = Menu.buildFromTemplate([
    {
      label: "File",
      submenu: [{ role: "quit" }],
    },
    {
      label: "How to",
      submenu: [{ label: "How to use this app", click: () => openHowTo() }],
    },
    {
      label: "Help",
      submenu: [
        { label: "Check for updates", click: () => checkForUpdates() },
        {
          label: "Open log folder",
          click: () => shell.openPath(log.directory),
        },
        { type: "separator" },
        { label: `Version ${app.getVersion()}`, enabled: false },
      ],
    },
  ]);
  Menu.setApplicationMenu(menu);
}

function installIpc() {
  ipcMain.handle("desk:info", () => ({
    version: app.getVersion(),
    packaged: app.isPackaged,
    logDirectory: log.directory,
  }));
  ipcMain.handle("desk:check-for-updates", () => checkForUpdates());
  ipcMain.handle("desk:open-logs", async () => {
    const error = await shell.openPath(log.directory);
    if (error) log.error(`Could not open the log folder: ${error}`);
    return { ok: !error, message: error || log.directory };
  });
  ipcMain.on("desk:report-error", (_event, details) => {
    const message = details?.message || "Unknown renderer error";
    const stack = details?.stack ? `\n${details.stack}` : "";
    const source = details?.source || "renderer";
    log.error(`${source}: ${message}${stack}`);
  });
}

function installCrashHandlers() {
  process.on("uncaughtException", (error) => {
    log.crash(`Main process exception: ${error?.stack || error}`);
  });
  process.on("unhandledRejection", (reason) => {
    const detail = reason instanceof Error ? reason.stack || reason.message : String(reason);
    log.crash(`Main process rejection: ${detail}`);
  });
  app.on("render-process-gone", (_event, _contents, details) => {
    log.crash(`Window process ended: ${details.reason} (exit ${details.exitCode})`);
  });
  app.on("child-process-gone", (_event, details) => {
    if (details.reason === "clean-exit") return;
    log.crash(`Child process ended: ${details.type} ${details.reason} (exit ${details.exitCode})`);
  });
}

async function openDesk() {
  const port = await freePort(8765);
  startBackend(port);
  const url = await waitForService(port);
  const window = new BrowserWindow({
    width: 1360,
    height: 900,
    minWidth: 960,
    minHeight: 640,
    title: "Invoice Data Extractor",
    autoHideMenuBar: false,
    webPreferences: { preload: path.join(__dirname, "preload.js") },
  });
  window.webContents.on("unresponsive", () => {
    log.error("The window stopped responding.");
  });
  window.webContents.on("did-fail-load", (_event, code, description, failedUrl) => {
    log.error(`Page failed to load (${code}) ${failedUrl}: ${description}`);
  });
  mainWindow = window;
  window.on("closed", () => {
    mainWindow = null;
  });
  await window.loadURL(url);
  if (app.isPackaged) {
    autoUpdater.checkForUpdates().catch((error) => log.error(error?.message || String(error)));
    setInterval(() => {
      autoUpdater.checkForUpdates().catch((error) => log.error(error?.message || String(error)));
    }, 4 * 60 * 60 * 1000);
  }
}

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on("second-instance", () => {
    const [window] = BrowserWindow.getAllWindows();
    if (window) {
      if (window.isMinimized()) window.restore();
      window.focus();
    }
  });
  app.whenReady().then(() => {
    log = createLogger(path.join(app.getPath("userData"), "logs"));
    log.info(`Started version ${app.getVersion()} packaged=${app.isPackaged}`);
    installCrashHandlers();
    setupUpdater();
    installIpc();
    installMenu();
    return openDesk();
  }).catch((error) => {
    log?.crash(error?.stack || error?.message || String(error));
    dialog.showErrorBox("Invoice Data Extractor", error.message);
    app.quit();
  });
  app.on("before-quit", () => {
    quitting = true;
    stopBackend();
  });
  app.on("window-all-closed", () => app.quit());
}
