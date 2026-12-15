const { app, BrowserWindow, dialog } = require("electron");
const { autoUpdater } = require("electron-updater");
const { spawn } = require("child_process");
const fs = require("fs");
const net = require("net");
const path = require("path");

const repoRoot = path.resolve(__dirname, "..");
let backend = null;
let quitting = false;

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
  const logPath = path.join(app.getPath("userData"), "backend.log");
  const log = fs.createWriteStream(logPath, { flags: "a" });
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
  backend.stdout?.pipe(log);
  backend.stderr?.pipe(log);
  backend.on("exit", (code) => {
    if (!quitting && code) {
      dialog.showErrorBox("Invoice Data Extractor", `The local service stopped (code ${code}). See backend.log in the app data folder.`);
    }
  });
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
  throw new Error("The invoice service did not start. See backend.log in the app data folder.");
}

function watchForUpdates() {
  if (!app.isPackaged) return;
  autoUpdater.autoDownload = false;
  autoUpdater.autoInstallOnAppQuit = true;
  autoUpdater.on("update-available", (info) => {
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
  autoUpdater.on("update-downloaded", () => {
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
  autoUpdater.on("error", () => {
    // A failed update check should not block the desk.
  });
  autoUpdater.checkForUpdates();
  setInterval(() => {
    autoUpdater.checkForUpdates();
  }, 4 * 60 * 60 * 1000);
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
    autoHideMenuBar: true,
    webPreferences: { preload: path.join(__dirname, "preload.js") },
  });
  await window.loadURL(url);
  watchForUpdates();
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
  app.whenReady().then(openDesk).catch((error) => {
    dialog.showErrorBox("Invoice Data Extractor", error.message);
    app.quit();
  });
  app.on("before-quit", () => {
    quitting = true;
    stopBackend();
  });
  app.on("window-all-closed", () => app.quit());
}
