const { contextBridge } = require("electron");

contextBridge.exposeInMainWorld("invoiceDesk", {
  packaged: true,
});
