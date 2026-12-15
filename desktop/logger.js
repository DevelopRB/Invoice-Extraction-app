const fs = require("fs");
const path = require("path");

const MAX_BYTES = 2_000_000;

function append(file, line) {
  try {
    if (fs.existsSync(file) && fs.statSync(file).size > MAX_BYTES) {
      const previous = `${file}.1`;
      if (fs.existsSync(previous)) fs.unlinkSync(previous);
      fs.renameSync(file, previous);
    }
    fs.appendFileSync(file, line);
  } catch {
    // A logging failure must not take the desk down with it.
  }
}

function createLogger(directory) {
  fs.mkdirSync(directory, { recursive: true });
  const appLog = path.join(directory, "app.log");
  const crashLog = path.join(directory, "crash.log");

  function write(level, message, crash) {
    const text = String(message || "").trim() || "(no details)";
    const line = `${new Date().toISOString()} ${level} ${text}\n`;
    append(appLog, line);
    if (crash) append(crashLog, line);
  }

  return {
    directory,
    appLog,
    crashLog,
    info(message) {
      write("INFO", message, false);
    },
    error(message) {
      write("ERROR", message, true);
    },
    crash(message) {
      write("CRASH", message, true);
    },
  };
}

module.exports = { createLogger };
