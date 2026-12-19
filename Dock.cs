using System;
using System.IO;
using System.Text;
using System.Runtime.InteropServices;
using System.Windows.Threading;
partial class Prism {
 [StructLayout(LayoutKind.Sequential)] struct Box {public int x,y,r,b;}
 [DllImport("user32.dll")]static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")]static extern uint GetWindowThreadProcessId(IntPtr h,out uint pid);
 [DllImport("user32.dll")]static extern bool GetWindowRect(IntPtr h,out Box r);
 [DllImport("user32.dll")]static extern bool IsIconic(IntPtr h);
 [DllImport("user32.dll")]static extern uint GetDpiForWindow(IntPtr h);
 [DllImport("user32.dll")]static extern bool SetWindowPos(IntPtr h,IntPtr z,int x,int y,int w,int height,uint flags);
 [DllImport("user32.dll")]static extern IntPtr GetAncestor(IntPtr h,uint flags);
 [DllImport("user32.dll",CharSet=CharSet.Unicode)]static extern int GetWindowText(IntPtr h,StringBuilder sb,int max);
 [DllImport("user32.dll")]static extern bool ShowWindow(IntPtr h,int cmd);
 [DllImport("kernel32.dll")]static extern IntPtr OpenProcess(uint access,bool inherit,uint pid);
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode)]static extern bool QueryFullProcessImageName(IntPtr h,uint flags,StringBuilder sb,ref uint size);
 [DllImport("kernel32.dll")]static extern bool CloseHandle(IntPtr h);

 IntPtr target,last;string targetAgent="";bool dock,manual,paused;
 Action<string,string> notify;DispatcherTimer dockTimer;

 static string ProcessBaseName(uint pid){
  if(pid==0)return "";
  IntPtr hp=OpenProcess(0x1000,false,pid);
  if(hp==IntPtr.Zero)return "";
  try{
   uint sz=512;var sb=new StringBuilder((int)sz);
   if(QueryFullProcessImageName(hp,0,sb,ref sz))return Path.GetFileNameWithoutExtension(sb.ToString()).ToLowerInvariant();
  }catch{}finally{CloseHandle(hp);}
  return "";
 }

 static string Agent(IntPtr h){
  if(h==IntPtr.Zero)return "";
  try{
   uint pid;GetWindowThreadProcessId(h,out pid);
   var proc=ProcessBaseName(pid);
   switch(proc){
    case "chatgpt":case "codex":return "Codex";
    case "antigravity":case "antigravity ide":case "antigravityide":case "agy":return "Antigravity";
    case "claude":return "Claude Code";
    case "windowsterminal":case "wezterm-gui":case "conhost":
     var sb=new StringBuilder(256);GetWindowText(h,sb,sb.Capacity);
     var t=sb.ToString().ToLowerInvariant();
     if(t.Contains("claude"))return "Claude Code";
     if(t.Contains("codex"))return "Codex";
     break;
   }
  }catch{}
  return "";
 }

 void Report(){
  if(notify!=null)notify(!dock?"Свободно":targetAgent==""?"Жду агента":targetAgent,targetAgent);
 }

 void Follow(){
  if(closing||!dock||paused)return;
  var fg=GetForegroundWindow();
  if(fg==handle||GetAncestor(fg,3)==handle)return;
  if(fg!=IntPtr.Zero&&fg!=last){
   last=fg;var ag=Agent(fg);
   target=ag!=""?fg:IntPtr.Zero;targetAgent=ag;manual=false;Report();
  }
  if(manual)return;
  Box b;if(target==IntPtr.Zero||IsIconic(target)||!GetWindowRect(target,out b)){if(mini&&IsVisible)Hide();return;}
  Box now;if(!GetWindowRect(handle,out now))return;
  int width=Math.Max(1,now.r-now.x),height=Math.Max(1,now.b-now.y);
  var scale=GetDpiForWindow(target)/96.0;if(scale<=0)scale=1;
  int x=b.r-width-(int)(20*scale),y=b.b-height-(int)(76*scale);
  var mon=MonitorFromWindow(target,2);
  var mi=new MONITORINFO{cbSize=Marshal.SizeOf(typeof(MONITORINFO))};
  if(mon!=IntPtr.Zero&&GetMonitorInfo(mon,ref mi)){
   x=Math.Max(mi.rcWork.L+8,Math.Min(x,mi.rcWork.R-width-8));
   y=Math.Max(mi.rcWork.T+8,Math.Min(y,mi.rcWork.B-height-8));
  }
  if(!IsVisible)ShowWindow(handle,4);
  if(now.x!=x||now.y!=y)SetWindowPos(handle,IntPtr.Zero,x,y,0,0,0x55);
 }

 void StartDock(){
  if(dockTimer!=null)return;
  dockTimer=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(150)};
  dockTimer.Tick+=(s,e)=>Follow();
  dockTimer.Start();
  Closed+=(s,e)=>{if(dockTimer!=null)dockTimer.Stop();};
 }
}
