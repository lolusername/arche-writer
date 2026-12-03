'use strict';

const {contextBridge, ipcRenderer} = require('electron');

contextBridge.exposeInMainWorld('proseDesktop', Object.freeze({
  bootstrap: () => ipcRenderer.invoke('prose:bootstrap'),
  credentialsStatus: () => ipcRenderer.invoke('prose:credentials-status'),
  saveCredentials: fields => ipcRenderer.invoke('prose:credentials-save', fields),
  restoreCredentials: () => ipcRenderer.invoke('prose:credentials-restore'),
  forgetCredentials: () => ipcRenderer.invoke('prose:credentials-forget'),
  openExternal: url => ipcRenderer.invoke('prose:open-external', url),
}));
