using System;
using System.IO;
using System.Text;
using System.Diagnostics;
using System.Threading;
using System.Windows;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Shell;
using System.Runtime.InteropServices;
using Microsoft.Web.WebView2.Wpf;
using Microsoft.Web.WebView2.Core;
[assembly:System.Reflection.AssemblyVersion("0.3.4.0")]
[assembly:System.Reflection.AssemblyFileVersion("0.3.4.0")]
[assembly:System.Reflection.AssemblyProduct("Pure")]
partial class Pure:Window {
 [StructLayout(LayoutKind.Sequential)] struct RECT {public int L,T,R,B;}
 [StructLayout(LayoutKind.Sequential)] struct MONITORINFO {public int cbSize;public RECT rcMonitor;public RECT rcWork;public uint dwFlags;}
 [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr h,int attr,ref int value,int size);
 [DllImport("user32.dll")] static extern bool RegisterHotKey(IntPtr h,int id,uint mods,uint key);
 [DllImport("user32.dll")] static extern bool UnregisterHotKey(IntPtr h,int id);
 [DllImport("user32.dll")] static extern bool ReleaseCapture();
 [DllImport("user32.dll")] static extern IntPtr SendMessage(IntPtr h,int msg,IntPtr wp,IntPtr lp);
 [DllImport("user32.dll")] static extern IntPtr MonitorFromWindow(IntPtr h,uint flags);
 [DllImport("user32.dll")] static extern bool GetMonitorInfo(IntPtr mon,ref MONITORINFO mi);
 [STAThread] static void Main(){new Application().Run(new Pure());}
 Process py;IntPtr handle;bool mini,wide,dirty,registered,closing,pageLoaded;WindowChrome chrome;
 SemaphoreSlim gate=new SemaphoreSlim(1);
 double savedW=640,savedH=760;
 readonly string placement=Path.Combine(Environment.GetEnvironmentVariable("LOCALAPPDATA") ?? Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"PrismInspector","window.txt");
 [DllImport("user32.dll")] static extern IntPtr MonitorFromRect(ref Box rect,uint flags);

 void RestorePanel(){
  try{
   if(!File.Exists(placement))return;
   var parts=File.ReadAllLines(placement);
   if(parts.Length!=4)return;
   Box box=new Box();
   if(!int.TryParse(parts[0],out box.x)||!int.TryParse(parts[1],out box.y)||
      !int.TryParse(parts[2],out box.r)||!int.TryParse(parts[3],out box.b))return;
   if(box.r<=box.x||box.b<=box.y)return;
   var mi=new MONITORINFO{cbSize=Marshal.SizeOf(typeof(MONITORINFO))};
   if(!GetMonitorInfo(MonitorFromRect(ref box,2),ref mi))return;
   var r=mi.rcWork;
   int width=Math.Min(r.R-r.L,Math.Max(440,box.r-box.x));
   int height=Math.Min(r.B-r.T,Math.Max(360,box.b-box.y));
   double scale=HwndSource.FromHwnd(handle).CompositionTarget.TransformToDevice.M11;
   Width=width/scale;Height=height/scale;
   Left=Math.Max(r.L,Math.Min(box.x,r.R-width))/scale;
   Top=Math.Max(r.T,Math.Min(box.y,r.B-height))/scale;
  }catch(IOException){}catch(UnauthorizedAccessException){}
 }

 void RememberPanel(){
  Box b;
  if(mini||wide||dock||WindowState!=WindowState.Normal||!GetWindowRect(handle,out b))return;
  try{
   Directory.CreateDirectory(Path.GetDirectoryName(placement));
   File.WriteAllLines(placement,new[]{b.x.ToString(),b.y.ToString(),b.r.ToString(),b.b.ToString()});
  }catch(IOException){}catch(UnauthorizedAccessException){}
 }

 void StartMove(bool resize){
  if(resize&&mini)return;
  if(dock)ToggleDock(false);
  ReleaseCapture();
  // WM_SYSCOMMAND: move by the caption or size from the lower right.
  SendMessage(handle,0x112,new IntPtr(resize?0xF008:0xF012),IntPtr.Zero);
 }


 static string EscapeJson(string s){
  if(string.IsNullOrEmpty(s))return "";
  var sb=new StringBuilder(s.Length+8);
  foreach(char c in s){
   if(c=='\\')sb.Append("\\\\");
   else if(c=='"')sb.Append("\\\"");
   else if(c=='\r')sb.Append("\\r");
   else if(c=='\n')sb.Append("\\n");
   else if(c=='\t')sb.Append("\\t");
   else if(c<0x20)sb.Append("\\u").Append(((int)c).ToString("x4"));
   else sb.Append(c);
  }
  return sb.ToString();
 }

 static void CopyClipboard(string text){
  for(int i=0;i<3;i++){
   try{Clipboard.SetDataObject(text,true);return;}
   catch(COMException){Thread.Sleep(25);}
   catch{return;}
  }
 }

 Rect CurrentWorkArea(){
  try{
   if(handle!=IntPtr.Zero){
    var mon=MonitorFromWindow(handle,2);
    var mi=new MONITORINFO{cbSize=Marshal.SizeOf(typeof(MONITORINFO))};
    if(mon!=IntPtr.Zero&&GetMonitorInfo(mon,ref mi)){
     double scale=HwndSource.FromHwnd(handle).CompositionTarget.TransformToDevice.M11;
     return new Rect(mi.rcWork.L/scale,mi.rcWork.T/scale,(mi.rcWork.R-mi.rcWork.L)/scale,(mi.rcWork.B-mi.rcWork.T)/scale);
    }
   }
  }catch{}
  return SystemParameters.WorkArea;
 }

 void SizePanel(bool forcePreset=false){
  if(WindowState==WindowState.Maximized)WindowState=WindowState.Normal;
  var r=CurrentWorkArea();double right=Left+Width,bottom=Top+Height;
  if(chrome!=null)chrome.ResizeBorderThickness=new Thickness((mini)?0:6);
  if(Content is WebView2)((WebView2)Content).Margin=new Thickness((mini)?0:6);
  ResizeMode=(mini)?ResizeMode.NoResize:ResizeMode.CanResize;
  MinWidth=mini?160:Math.Min(452,Math.Max(320,r.Width-24));
  MinHeight=mini?36:Math.Min(380,Math.Max(280,r.Height-24));
  double targetW=mini?190:(forcePreset?(wide?1000:640):(wide?1000:savedW));
  double targetH=mini?40:(forcePreset?(wide?800:760):(wide?800:savedH));
  Width=Math.Min(r.Width-8,Math.Max(MinWidth,targetW));
  Height=Math.Min(r.Height-16,Math.Max(MinHeight,targetH));
  if(!dock){
   Left=Math.Max(r.Left,Math.Min(r.Right-Width,right-Width));
   Top=Math.Max(r.Top,Math.Min(bottom-Height,r.Bottom-Height));
  }
 }

 void SaveUserSize(){
  if(!dock&&!mini&&!wide&&ActualWidth>=420&&ActualHeight>=360){savedW=ActualWidth;savedH=ActualHeight;}
 }

 IntPtr Hook(IntPtr h,int msg,IntPtr w,IntPtr l,ref bool handled){
  // WM_ACTIVATE supplies the preceding window when the user clicks into Pure.
  if(msg==6&&!dock&&(w.ToInt64()&0xffff)!=0&&l!=IntPtr.Zero){
   targetAgent=Agent(l);
   target=targetAgent==""?IntPtr.Zero:l;
  }
  if(msg==0x231&&dock)ToggleDock(false);
  if(msg==0x232){SaveUserSize();RememberPanel();}
  if(msg==0x312&&w==(IntPtr)77){
   if(IsVisible&&IsActive&&!mini){paused=true;Hide();}
   else{
    paused=false;
    if(WindowState==WindowState.Minimized)WindowState=WindowState.Normal;
    Show();
    if(dock)Follow();
    if(mini)SetMini(false);
    Activate();
   }
   handled=true;
  }
  return IntPtr.Zero;
 }

 static string FindPython(){
  var path=Environment.GetEnvironmentVariable("PATH")??"";
  string fallback="python.exe";
  foreach(var dir in path.Split(new[]{';'},StringSplitOptions.RemoveEmptyEntries)){
   try{
    var cand=Path.Combine(dir.Trim(),"python.exe");
    if(!File.Exists(cand))continue;
    if(cand.IndexOf("\\WindowsApps\\",StringComparison.OrdinalIgnoreCase)>=0)continue;
    return cand;
   }catch{}
  }
  return fallback;
 }

 Pure(){
  try{dock=File.Exists(DockFile)&&File.ReadAllText(DockFile)=="auto";}
  catch(IOException){}catch(UnauthorizedAccessException){}
  target=GetForegroundWindow();targetAgent=Agent(target);
  if(targetAgent=="")target=IntPtr.Zero;
  ShowActivated=!dock;
  Title="Pure";WindowStyle=WindowStyle.None;ResizeMode=ResizeMode.CanResize;Topmost=!dock;Background=Brushes.White;
  chrome=new WindowChrome{CaptionHeight=0,ResizeBorderThickness=new Thickness(6),GlassFrameThickness=new Thickness(0),UseAeroCaptionButtons=false};
  WindowChrome.SetWindowChrome(this,chrome);
  var r=SystemParameters.WorkArea;Width=savedW;Height=savedH;Left=r.Right-Width-24;Top=r.Bottom-Height-32;SizePanel(true);
  var root=AppDomain.CurrentDomain.BaseDirectory;
  var w=new WebView2();w.DefaultBackgroundColor=System.Drawing.Color.White;
  // The child HWND must not cover the native resize border.
  w.Margin=new Thickness(6);Content=w;
  SizeChanged+=(s,e)=>SaveUserSize();
  SourceInitialized+=(s,e)=>{
   handle=new WindowInteropHelper(this).Handle;var src=HwndSource.FromHwnd(handle);src.CompositionTarget.BackgroundColor=Colors.Transparent;
   RestorePanel();
   src.AddHook(Hook);registered=RegisterHotKey(handle,77,0x4003,0x49);
   int dark=0,round=2;
   DwmSetWindowAttribute(handle,20,ref dark,4);DwmSetWindowAttribute(handle,33,ref round,4);
  };
  Closing+=(s,e)=>{
   if(dirty){
    if(!IsVisible){Show();Activate();}
    e.Cancel=MessageBox.Show(this,"Выйти без сохранения правок?","Pure",MessageBoxButton.YesNo,MessageBoxImage.Question)!=MessageBoxResult.Yes;
   }
  };
  Closed+=(s,e)=>{
   RememberPanel();closing=true;
   if(registered)UnregisterHotKey(handle,77);
   try{if(py!=null&&!py.HasExited)py.Kill();}catch{}
   try{if(py!=null)py.Dispose();}catch{}
   try{gate.Dispose();}catch{}
  };
  Loaded+=async(s,e)=>{
   try{
    var start=new ProcessStartInfo(FindPython(),"-I -u -X utf8 core.py"){
     WorkingDirectory=root,CreateNoWindow=true,UseShellExecute=false,
     RedirectStandardInput=true,RedirectStandardOutput=true,RedirectStandardError=true,
     StandardOutputEncoding=Encoding.UTF8,StandardErrorEncoding=Encoding.UTF8
    };
    py=Process.Start(start);
    py.ErrorDataReceived+=(a,b)=>{};
    py.BeginErrorReadLine();
    var env=await CoreWebView2Environment.CreateAsync(null,Path.Combine(Environment.GetEnvironmentVariable("LOCALAPPDATA") ?? Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"PrismInspector","WebView"));
    await w.EnsureCoreWebView2Async(env);
    var v=w.CoreWebView2;v.Settings.AreHostObjectsAllowed=false;v.Settings.IsZoomControlEnabled=false;
    v.NewWindowRequested+=(a,b)=>b.Handled=true;
    v.NavigationStarting+=(a,b)=>{if(pageLoaded||(b.Uri!="about:blank"&&!b.Uri.StartsWith("data:text/html")))b.Cancel=true;};
    py.OutputDataReceived+=(a,b)=>{
     if(closing||string.IsNullOrEmpty(b.Data))return;
     var line=b.Data;
     Dispatcher.BeginInvoke(new Action(()=>{
      if(closing||w.CoreWebView2==null)return;
      try{w.CoreWebView2.PostWebMessageAsJson(line);}catch{}
     }));
    };
    py.BeginOutputReadLine();
    Action notifyVisibility=()=>{
     if(!closing&&pageLoaded){
      bool hidden=!IsVisible||WindowState==WindowState.Minimized;
      v.PostWebMessageAsJson(hidden?"{\"hidden\":true}":"{\"hidden\":false}");
     }
    };
    IsVisibleChanged+=(sender,args)=>notifyVisibility();
    StateChanged+=(sender,args)=>notifyVisibility();
    v.WebMessageReceived+=async(a,b)=>{
     try{
      if(closing)return;
      var json=b.WebMessageAsJson;
      if(string.IsNullOrEmpty(json))return;
      if(json.StartsWith("\"")){
       var cmd=b.TryGetWebMessageAsString()??"";
       if(cmd.StartsWith("copy:")){CopyClipboard(cmd.Substring(5));return;}
       switch(cmd){
        case "dock":ToggleDock(true);break;
        case "drag":StartMove(false);break;
        case "resize":StartMove(true);break;
        case "compact":SetMini(true);break;
        case "expand":case "unfold":SetMini(false);break;
        case "mini":SetMini(!mini);break;
        case "wide":if(dock)ToggleDock(true);if(!mini&&!wide){RememberPanel();SaveUserSize();}wide=!wide;mini=false;SizePanel();break;
        case "pin":if(!dock)Topmost=!Topmost;break;
        case "dirty":dirty=true;break;
        case "clean":dirty=false;break;
        case "close":Close();break;
       }return;
      }
      if(!json.StartsWith("{"))return;
      if(py==null||py.HasExited){
       if(!closing&&w.CoreWebView2!=null)try{w.CoreWebView2.PostWebMessageAsJson("{\"backendExited\":true}");}catch{}
       return;
      }
      var bytes=Encoding.UTF8.GetBytes(json+"\n");
      await gate.WaitAsync();
      try{
       if(!closing&&py!=null&&!py.HasExited){
        await py.StandardInput.BaseStream.WriteAsync(bytes,0,bytes.Length);
        await py.StandardInput.BaseStream.FlushAsync();
       }
      }finally{if(!closing)gate.Release();}
     }catch{}
    };
    notify=(label,ag)=>{
     if(closing||w.CoreWebView2==null)return;
     try{w.CoreWebView2.PostWebMessageAsJson("{\"dock\":\""+EscapeJson(label)+"\",\"activeApp\":\""+EscapeJson(ag)+"\"}");}catch{}
    };
    v.NavigationCompleted+=(a,b)=>{pageLoaded=true;Report();Follow();StartDock();};
    string ui=Path.Combine(root,"ui");
    string html=File.ReadAllText(Path.Combine(ui,"index.html"),Encoding.UTF8)
      .Replace("{{style}}",File.ReadAllText(Path.Combine(ui,"styles.css"),Encoding.UTF8))
      .Replace("{{script}}",File.ReadAllText(Path.Combine(ui,"app.js"),Encoding.UTF8));
    v.NavigateToString(html.Replace("{{HOTKEY}}",registered?"Ctrl + Alt + I":"Хоткей занят"));
   }catch(Exception ex){MessageBox.Show("Ошибка запуска Pure: "+ex.Message,"Pure",MessageBoxButton.OK,MessageBoxImage.Error);Close();}
  };
 }
}
