const {app,BrowserWindow,ipcMain,dialog,shell}=require('electron');
const path=require('node:path');
const fs=require('node:fs');
const {spawn,spawnSync}=require('node:child_process');
const readline=require('node:readline');
const {createHash}=require('node:crypto');

const root=path.resolve(__dirname,'..');
let win,service,connection,closing=false,serviceLog,memoryJob;
const writable=(dir)=>{
  try{fs.mkdirSync(dir,{recursive:true});const check=path.join(dir,'.write-check-'+process.pid);fs.writeFileSync(check,'',{flag:'wx'});fs.unlinkSync(check);return true;}catch{return false;}
};
let dataDir;
if(!app.isPackaged){
  const argument=process.argv.find(value=>value.startsWith('--dev-data='));
  dataDir=argument?path.resolve(root,argument.slice('--dev-data='.length)):path.join(root,'data');
  if(!dataDir.toLowerCase().startsWith(root.toLowerCase()+path.sep))throw new Error('开发测试存档必须位于 JEV-NPC 项目内');
}
else if(process.env.PORTABLE_EXECUTABLE_DIR&&writable(path.join(process.env.PORTABLE_EXECUTABLE_DIR,'JEV-NPC-data')))dataDir=path.join(process.env.PORTABLE_EXECUTABLE_DIR,'JEV-NPC-data');
else dataDir=path.join(app.getPath('appData'),'JEV-NPC');
fs.mkdirSync(dataDir,{recursive:true});
app.setPath('userData',path.join(dataDir,'profile'));
if(!app.requestSingleInstanceLock()){app.quit();}else{
  app.on('second-instance',()=>{if(win){if(win.isMinimized())win.restore();win.show();win.focus();}});
  // This must finish before yielding the main thread to Electron readiness.
  // Otherwise already-sandboxed Chromium children cannot join a parent job.
  try{
    const base=app.isPackaged?process.resourcesPath:root;
    if(app.isPackaged)verifyResources(base);
    const executable=app.isPackaged?path.join(base,'backend','JEV-NPC-service.exe'):path.join(root,'.venv','Scripts','python.exe');
    const args=app.isPackaged?[]:['-m','backend.service'];
    args.push('--memory-bootstrap','--desktop-pid',String(process.pid));
    const bootstrap=spawnSync(executable,args,{cwd:app.isPackaged?base:root,windowsHide:true,encoding:'utf8',timeout:20000,maxBuffer:1024*1024});
    if(bootstrap.error||bootstrap.status!==0)throw new Error('内存保护无法启用，游戏未加载。\n'+(bootstrap.error?.message||bootstrap.stderr||'启动助手异常退出'));
    memoryJob=JSON.parse(bootstrap.stdout.trim()).memory_job;
    if(!memoryJob)throw new Error('启动器未返回内存保护标识。');
    app.whenReady().then(start).catch(error=>{dialog.showErrorBox('JEV-NPC 无法启动',String(error.message));app.exit(1);});
  }catch(error){fs.writeFileSync(path.join(dataDir,'memory-startup-error.log'),String(error.stack));app.whenReady().then(()=>{dialog.showErrorBox('JEV-NPC 无法启动',String(error.message));app.exit(1);});}
}
async function api(route,body){
  if(!connection)return;
  const r=await fetch(connection.url+'/api/'+route,{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+connection.token},body:JSON.stringify(body),signal:AbortSignal.timeout(6000)});
  const result=await r.json();
  if(!r.ok||result.ok===false)throw new Error(result.error||'本地请求未完成');
  return result;
}
async function start(){
  const base=app.isPackaged?process.resourcesPath:root;
  const executable=app.isPackaged?path.join(base,'backend','JEV-NPC-service.exe'):path.join(root,'.venv','Scripts','python.exe');
  const args=app.isPackaged?[]:['-m','backend.service'];
  args.push('--models',path.join(base,'models','nanojev'),'--data',dataDir,'--assets',app.isPackaged?path.join(base,'ui'):path.join(root,'frontend-dist'),'--port','0','--desktop-pid',String(process.pid),'--memory-job',memoryJob);
  fs.mkdirSync(path.join(dataDir,'logs'),{recursive:true});
  serviceLog=fs.createWriteStream(path.join(dataDir,'logs','desktop-service.log'),{flags:'a'});
  service=spawn(executable,args,{cwd:app.isPackaged?base:root,windowsHide:true,stdio:['ignore','pipe','pipe'],env:{...process.env,PYTHONUNBUFFERED:'1',PYTHONIOENCODING:'utf-8',HF_HUB_OFFLINE:'1',TRANSFORMERS_OFFLINE:'1'}});
  service.stderr.pipe(serviceLog);
  connection=await new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>reject(new Error('本地服务启动超时。可在数据目录的 logs 中查看详情。')),45000);
    service.once('error',error=>{clearTimeout(timer);reject(error);});
    service.once('exit',code=>{if(!connection){clearTimeout(timer);reject(new Error('本地服务在启动时退出，代码 '+code));}});
    const lines=readline.createInterface({input:service.stdout});
    lines.on('line',line=>{try{const msg=JSON.parse(line);if(msg.ready&&msg.port){clearTimeout(timer);resolve({url:'http://127.0.0.1:'+msg.port,token:msg.token,dataDir});}}catch{serviceLog.write(line+'\n');}});
  });
  win=new BrowserWindow({width:1440,height:960,minWidth:1000,minHeight:700,show:false,backgroundColor:'#F0EFE8',title:'JEV-NPC · 潮汐里',
    icon:app.isPackaged?path.join(base,'ui','art','icon.png'):path.join(root,'assets','public','art','icon.png'),autoHideMenuBar:true,
    webPreferences:{preload:path.join(__dirname,'preload.cjs'),nodeIntegration:false,contextIsolation:true,sandbox:true,webSecurity:true,spellcheck:false,backgroundThrottling:true}});
  win.setMenuBarVisibility(false);
  win.webContents.session.setPermissionRequestHandler((_wc,_permission,callback)=>callback(false));
  win.webContents.setWindowOpenHandler(()=>({action:'deny'}));
  win.webContents.on('will-navigate',(event,url)=>{if(!url.startsWith(connection.url+'/'))event.preventDefault();});
  win.webContents.session.webRequest.onBeforeRequest((details,callback)=>{
    callback({cancel:!(details.url.startsWith(connection.url+'/')||details.url.startsWith('devtools:')||details.url.startsWith('data:')||details.url.startsWith('blob:'))});
  });
  ipcMain.handle('jev:connection',()=>connection);
  ipcMain.handle('jev:fullscreen',()=>{win.setFullScreen(!win.isFullScreen());return win.isFullScreen();});
  ipcMain.handle('jev:data',()=>shell.openPath(dataDir));
  ipcMain.handle('jev:quit',()=>shutdown());
  // Windows can report isFocused() === true after minimizing without a blur.
  // Native visibility is authoritative; restoring never automatically unpauses.
  let focusSync=Promise.resolve();
  const syncFocus=()=>{
    if(closing||win.isDestroyed())return;
    const focused=win.isFocused()&&win.isVisible()&&!win.isMinimized();
    focusSync=focusSync.then(()=>api('command',{op:'focus',value:focused})).catch(()=>{});
  };
  for(const event of ['focus','blur','minimize','restore','hide','show'])win.on(event,syncFocus);
  win.on('close',event=>{if(!closing){event.preventDefault();shutdown();}});
  win.once('ready-to-show',()=>{win.show();win.focus();});
  service.on('exit',code=>{if(!closing){dialog.showErrorBox('本地服务已停止','游戏已经暂停。重新打开会从最近保存点继续。退出代码：'+code);win?.close();}});
  await win.loadURL(connection.url+'/');
}
function verifyResources(base){
  const manifest=require('./integrity.json'),verification=path.join(dataDir,'verified-resources.json');
  let cache={};try{cache=JSON.parse(fs.readFileSync(verification,'utf8'));}catch{}
  const current={},buffer=Buffer.allocUnsafe(2*1024*1024);
  for(const entry of manifest.entries){
    const file=path.join(base,entry.path);let info;
    try{info=fs.statSync(file);}catch{throw new Error('缺少游戏资源：'+entry.path+'。请重新解压便携版。');}
    const signature=entry.sha256+':'+info.size+':'+info.mtimeMs;
    if(cache[entry.path]!==signature){
      const hash=createHash('sha256'),fd=fs.openSync(file,'r');
      try{let count;while((count=fs.readSync(fd,buffer,0,buffer.length,null))>0)hash.update(buffer.subarray(0,count));}
      finally{fs.closeSync(fd);}
      if(info.size!==entry.bytes||hash.digest('hex')!==entry.sha256)throw new Error('游戏资源校验失败：'+entry.path+'。存档未受影响，请重新获取便携版。');
    }
    current[entry.path]=signature;
  }
  fs.writeFileSync(verification,JSON.stringify(current));
}
async function shutdown(){
  if(closing)return;closing=true;
  try{await api('shutdown',{});}catch(error){
    const answer=await dialog.showMessageBox(win,{type:'warning',title:'这次保存没有完成',message:'最近的变化还没有确认保存。',detail:String(error.message),buttons:['留在小镇，稍后重试','放弃本次变化并退出'],defaultId:0,cancelId:0,noLink:true});
    if(answer.response===0){closing=false;return;}
  }
  if(service&&service.exitCode===null){
    await new Promise(resolve=>{const timer=setTimeout(resolve,15000);service.once('exit',()=>{clearTimeout(timer);resolve();});});
    if(service.exitCode===null){
      if(process.platform==='win32')await new Promise(resolve=>spawn('taskkill',['/PID',String(service.pid),'/T','/F'],{windowsHide:true,stdio:'ignore'}).once('exit',resolve));
      else service.kill();
    }
  }
  serviceLog?.end();win?.destroy();app.quit();
}
app.on('window-all-closed',()=>{if(!closing)shutdown();});
