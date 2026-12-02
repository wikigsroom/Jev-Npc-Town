const {contextBridge,ipcRenderer}=require('electron');
contextBridge.exposeInMainWorld('jevDesktop',Object.freeze({
  connection:()=>ipcRenderer.invoke('jev:connection'),
  fullscreen:()=>ipcRenderer.invoke('jev:fullscreen'),
  showData:()=>ipcRenderer.invoke('jev:data'),
  quit:()=>ipcRenderer.invoke('jev:quit')
}));
