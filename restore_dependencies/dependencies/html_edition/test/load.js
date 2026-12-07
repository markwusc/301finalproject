globalThis.window = globalThis;
const fs = require("fs"), src = __dirname + "/../src/";
globalThis.__TABLES__ = JSON.parse(fs.readFileSync(src + "tables.json"));
globalThis.Lab = require(src + "core.js");
const code = fs.readFileSync(src + "game.js", "utf8");
globalThis.Game = new Function("Lab", code + "\nreturn Game;")(globalThis.Lab);
module.exports = globalThis.Game;
