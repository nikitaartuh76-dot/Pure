using System;
using System.IO;
using System.Diagnostics;
using System.Windows;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Shell;
using System.Runtime.InteropServices;
using Microsoft.Web.WebView2.Wpf;
using Microsoft.Web.WebView2.Core;
partial class Prism:Window {
 [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr h,int attr,ref int value,int size);
 [DllImport("user32.dll")] static extern bool RegisterHotKey(IntPtr h,int id,uint mods,uint key);
 [DllImport("user32.dll")] static extern bool UnregisterHotKey(IntPtr h,int id);
 [DllImport("user32.dll")] static extern bool ReleaseCapture();
 [DllImport("user32.dll")] static extern IntPtr SendMessage(IntPtr h,int msg,IntPtr wp,IntPtr lp);
 [STAThread] static void Main(){new Application().Run(new Prism());}
 Process py;IntPtr handle;bool mini,wide,dirty,registered;WindowChrome chrome;
 void SizePanel(){
  var r=SystemParameters.WorkArea;double right=Left+Width,bottom=Top+Height;
  if(chrome!=null)chrome.ResizeBorderThickness=new Thickness(mini?0:6);
  ResizeMode=mini?ResizeMode.NoResize:ResizeMode.CanResize;
  MinWidth=mini?220:500;MinHeight=mini?38:480;
  Width=Math.Min(r.Width,mini?264:wide?1000:640);Height=Math.Min(r.Height-16,mini?40:wide?800:760);
  Left=Math.Max(r.Left,Math.Min(r.Right-Width,right-Width));Top=Math.Max(r.Top,Math.Min(bottom-Height,r.Bottom-Height));
 }
 IntPtr Hook(IntPtr h,int msg,IntPtr w,IntPtr l,ref bool handled){
  if(msg==0x312&&w.ToInt32()==77){if(IsVisible&&IsActive&&!mini){paused=true;Hide();}else{paused=false;manual=true;mini=false;SizePanel();Show();Activate();}handled=true;}
  return IntPtr.Zero;
 }
 Prism(){
  mini=false;dock=false;Title="Prism · Инспектор контекста";WindowStyle=WindowStyle.None;ResizeMode=ResizeMode.CanResize;Topmost=true;Background=Brushes.Transparent;
  chrome=new WindowChrome{CaptionHeight=0,ResizeBorderThickness=new Thickness(6),GlassFrameThickness=new Thickness(-1),UseAeroCaptionButtons=false};
  WindowChrome.SetWindowChrome(this,chrome);
  var r=SystemParameters.WorkArea;Width=640;Height=760;Left=r.Right-Width-24;Top=r.Bottom-Height-32;SizePanel();
  var root=AppDomain.CurrentDomain.BaseDirectory;
  var w=new WebView2();w.DefaultBackgroundColor=System.Drawing.Color.Transparent;Content=w;
  SourceInitialized+=(s,e)=>{
   handle=new WindowInteropHelper(this).Handle;var src=HwndSource.FromHwnd(handle);src.CompositionTarget.BackgroundColor=Colors.Transparent;
   src.AddHook(Hook);registered=RegisterHotKey(handle,77,0x4003,0x49);
   int dark=0,round=2;
   DwmSetWindowAttribute(handle,20,ref dark,4);DwmSetWindowAttribute(handle,33,ref round,4);
  };
  Closing+=(s,e)=>{if(dirty)e.Cancel=MessageBox.Show(this,"Выйти без сохранения правок?","Prism",MessageBoxButton.YesNo,MessageBoxImage.Question)!=MessageBoxResult.Yes;};
  Closed+=(s,e)=>{if(registered)UnregisterHotKey(handle,77);if(py!=null&&!py.HasExited)py.Kill();};
  Loaded+=async(s,e)=>{
   try{
    var start=new ProcessStartInfo("python.exe","-I -u -X utf8 core.py"){WorkingDirectory=root,CreateNoWindow=true,UseShellExecute=false,RedirectStandardInput=true,RedirectStandardOutput=true,StandardOutputEncoding=System.Text.Encoding.UTF8};
    py=Process.Start(start);
    py.OutputDataReceived+=(a,b)=>{if(b.Data!=null)Dispatcher.BeginInvoke(new Action(()=>{if(w.CoreWebView2!=null)w.CoreWebView2.PostWebMessageAsJson(b.Data);}));};
    py.BeginOutputReadLine();
    var env=await CoreWebView2Environment.CreateAsync(null,Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"PrismInspector","WebView"));
    await w.EnsureCoreWebView2Async(env);
    var v=w.CoreWebView2;v.Settings.AreHostObjectsAllowed=false;v.Settings.IsZoomControlEnabled=false;
    v.NewWindowRequested+=(a,b)=>b.Handled=true;
    v.NavigationStarting+=(a,b)=>{if(b.Uri!="about:blank"&&!b.Uri.StartsWith("data:text/html"))b.Cancel=true;};
    var gate=new System.Threading.SemaphoreSlim(1);
    v.WebMessageReceived+=async(a,b)=>{
     var json=b.WebMessageAsJson;
     if(json.StartsWith("\"")){
      var cmd=b.TryGetWebMessageAsString()??"";
      if(cmd.StartsWith("copy:")){Clipboard.SetText(cmd.Substring(5));return;}
      switch(cmd){
       case "dock":dock=!dock;last=IntPtr.Zero;paused=false;Report();break;
       case "drag":if(dock){dock=false;Report();}if(WindowState==WindowState.Maximized)WindowState=WindowState.Normal;ReleaseCapture();SendMessage(handle,0xA1,new IntPtr(2),IntPtr.Zero);break;
       case "compact":mini=true;SizePanel();break;
       case "unfold":mini=false;SizePanel();break;
       case "mini":mini=!mini;SizePanel();break;
       case "wide":wide=!wide;mini=false;SizePanel();break;
       case "pin":Topmost=!Topmost;break;
       case "dirty":dirty=true;break;
       case "clean":dirty=false;break;
       case "close":Close();break;
      }return;}
     var bytes=System.Text.Encoding.UTF8.GetBytes(json+"\n");await gate.WaitAsync();
     try{await py.StandardInput.BaseStream.WriteAsync(bytes,0,bytes.Length);await py.StandardInput.BaseStream.FlushAsync();}finally{gate.Release();}
    };
    notify=(label,ag)=>v.PostWebMessageAsJson("{\"dock\":\""+label+"\",\"activeApp\":\""+ag+"\"}");
    v.NavigationCompleted+=(a,b)=>{Report();StartDock();};
    v.NavigateToString(File.ReadAllText(Path.Combine(root,"index.html"),System.Text.Encoding.UTF8).Replace("HOTKEY",registered?"Ctrl + Alt + I":"Хоткей занят"));
   }catch(Exception ex){MessageBox.Show(ex.Message);Close();}
  };
 }
}
