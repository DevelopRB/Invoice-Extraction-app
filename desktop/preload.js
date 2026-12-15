const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("invoiceDesk", {
  getInfo: () => ipcRenderer.invoke("desk:info"),
  checkForUpdates: () => ipcRenderer.invoke("desk:check-for-updates"),
  openLogs: () => ipcRenderer.invoke("desk:open-logs"),
  reportError: (details) => ipcRenderer.send("desk:report-error", details),
});
