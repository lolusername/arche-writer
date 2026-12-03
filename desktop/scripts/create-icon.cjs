'use strict';
const {app, BrowserWindow} = require('electron');
const fs = require('node:fs/promises');
const path = require('node:path');
app.whenReady().then(async () => {
  const svg = await fs.readFile(path.join(__dirname, '../assets/icon.svg'), 'utf8');
  const window = new BrowserWindow({width: 1024, height: 1024, useContentSize: true, frame: false,
    show: false, transparent: true, webPreferences: {sandbox: true, nodeIntegration: false, contextIsolation: true}});
  await window.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent('<style>html,body{margin:0;background:transparent}svg{display:block}</style>' + svg));
  const image = await window.webContents.capturePage();
  await fs.writeFile(path.join(__dirname, '../assets/icon.png'), image.resize({width: 1024, height: 1024}).toPNG());
  app.exit(0);
}).catch(() => app.exit(1));
