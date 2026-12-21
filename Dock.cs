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

 [DllImport("kernel32.dll")]static extern IntPtr OpenProcess(uint access,bool inherit,uint pid);
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode)]static extern bool QueryFullProcessImageName(IntPtr h,uint flags,StringBuilder sb,ref uint size);
 [DllImport("kernel32.dll")]static extern bool CloseHandle(IntPtr h);

 IntPtr target,last;
 string targetAgent="";
 bool dock,paused,freePin=true,attached;
 bool? miniChoice;
 string DockFile { get { return Path.ChangeExtension(placement,"dock"); } }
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
  if(notify!=null)notify(!dock?"Свободно":!attached?"Жду агента":targetAgent,attached?targetAgent:"");
 }

 void ToggleDock(bool restore){
  if(!dock){
   RememberPanel();
   SaveUserSize();
   freePin=Topmost;
   wide=false;
  }
  dock=!dock;
  paused=false;
  attached=false;
  miniChoice=null;
  try{
   Directory.CreateDirectory(Path.GetDirectoryName(placement));
   File.WriteAllText(DockFile,dock?"auto":"free");
  }catch(IOException){}catch(UnauthorizedAccessException){}
  if(!dock){
   Topmost=freePin;
   if(restore){
    mini=false;
    SizePanel();
    RestorePanel();
   }
  }else{
   if(Agent(target)!=targetAgent)target=IntPtr.Zero;
   last=IntPtr.Zero;
   Follow();
  }
  Report();
 }

 // Coordinates are pixels on the target monitor. Never resize the agent.
 static Box Layout(Box agent,RECT work,double scale,bool? choice,out bool compact){
  int gap=(int)Math.Round(10*scale),min=(int)Math.Ceiling(452*scale);
  int right=work.R-agent.r-gap*2,left=agent.x-work.L-gap*2;
  bool outside=Math.Max(left,right)>=min;
  bool onLeft=outside?right<min:left>right;
  compact=choice??!outside;
  int w=compact?(int)(238*scale):Math.Min((int)(500*scale),outside?(onLeft?left:right):work.R-work.L-gap*2);
  int h=compact?(int)(40*scale):Math.Min(Math.Max((int)(380*scale),agent.b-agent.y-(outside?0:(int)(168*scale))),work.B-work.T-gap*2);
  int x=outside?(onLeft?agent.x-gap-w:agent.r+gap):(onLeft?agent.x+gap:agent.r-w-gap);
  int y=agent.y+(outside?0:(int)(54*scale));
  x=Math.Max(work.L+gap,Math.Min(x,work.R-gap-w));
  y=Math.Max(work.T+gap,Math.Min(y,work.B-gap-h));
  return new Box{x=x,y=y,r=x+w,b=y+h};
 }

 void Follow(){
  if(!dock||closing||paused||WindowState==System.Windows.WindowState.Minimized)return;
  var fg=GetForegroundWindow();
  bool self=fg==handle||GetAncestor(fg,3)==handle;
  if(!self&&fg!=IntPtr.Zero&&fg!=last){
   last=fg;
   string ag=Agent(fg);
   if(target!=fg){
    if(ag!=""&&!dirty)miniChoice=null;
    target=ag==""?IntPtr.Zero:fg;
    targetAgent=ag;
    if(attached){attached=false;Report();}
   }
  }
  Box b;
  if(target==IntPtr.Zero||IsIconic(target)||!GetWindowRect(target,out b)){
   if(attached){attached=false;Report();}
   // Remain reachable from the taskbar, behind unrelated applications.
   if(!self&&Topmost){
    Topmost=false;
    SetWindowPos(handle,new IntPtr(1),0,0,0,0,0x13);
   }
   return;
  }
  var mi=new MONITORINFO{cbSize=Marshal.SizeOf(typeof(MONITORINFO))};
  if(!GetMonitorInfo(MonitorFromWindow(target,2),ref mi))return;
  var scale=GetDpiForWindow(target)/96.0;if(scale<=0)scale=1;
  bool compact;
  Box dest=Layout(b,mi.rcWork,scale,dirty?(bool?)false:miniChoice,out compact);
  if(mini!=compact){mini=compact;SizePanel();}
  Box now;
  if(GetWindowRect(handle,out now)&&(now.x!=dest.x||now.y!=dest.y||now.r!=dest.r||now.b!=dest.b))
   SetWindowPos(handle,IntPtr.Zero,dest.x,dest.y,dest.r-dest.x,dest.b-dest.y,0x14);
  if(!Topmost)Topmost=true;
  if(!attached){attached=true;Report();}
 }

 void SetMini(bool compact){
  if(!mini){RememberPanel();SaveUserSize();}
  if(dock)miniChoice=compact;
  mini=compact;
  SizePanel();
  if(dock)Follow();
 }

 void StartDock(){
  if(dockTimer!=null)return;
  dockTimer=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(150)};
  dockTimer.Tick+=(s,e)=>Follow();
  dockTimer.Start();
  Closed+=(s,e)=>{if(dockTimer!=null)dockTimer.Stop();};
 }
}
