using System;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Threading;
using System.Threading.Tasks;
partial class Prism {
 [StructLayout(LayoutKind.Sequential)] struct Box {public int x,y,r,b;}
 [DllImport("user32.dll")]static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")]static extern uint GetWindowThreadProcessId(IntPtr h,out int pid);
 [DllImport("user32.dll")]static extern bool GetWindowRect(IntPtr h,out Box r);
 [DllImport("user32.dll")]static extern bool IsIconic(IntPtr h);
 [DllImport("user32.dll")]static extern uint GetDpiForWindow(IntPtr h);
 [DllImport("user32.dll")]static extern bool SetWindowPos(IntPtr h,IntPtr z,int x,int y,int w,int height,uint flags);
 [DllImport("user32.dll")]static extern IntPtr GetAncestor(IntPtr h,uint flags);
 IntPtr target,last;bool dock,scanning,manual,paused;
 Rect anchor=Rect.Empty;DateTime next;Action<string,string> notify;
 static string Agent(IntPtr h){
  try{int pid;GetWindowThreadProcessId(h,out pid);using(var p=Process.GetProcessById(pid)){
   switch(p.ProcessName.ToLowerInvariant()){
    case "chatgpt":case "codex":return "Codex";
    case "antigravity":case "antigravity ide":case "antigravityide":case "agy":return "Antigravity";
    case "claude":return "Claude Code";
    case "windowsterminal":case "wezterm-gui":case "conhost":
     var t=p.MainWindowTitle.ToLowerInvariant();if(t.Contains("claude"))return "Claude Code";if(t.Contains("codex"))return "Codex";break;
   }
  }}catch{}return "";
 }
 static Rect Input(IntPtr h){
  try{
   Box b;if(!GetWindowRect(h,out b))return Rect.Empty;
   var root=AutomationElement.FromHandle(h);
   var edits=root.FindAll(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Edit));
   Rect best=Rect.Empty;
   foreach(AutomationElement el in edits){
    var r=el.Current.BoundingRectangle;
    if(el.Current.IsOffscreen||el.Current.IsPassword||r.IsEmpty||r.Width<130||r.Height<12||r.Height>(b.b-b.y)*.45||r.Top<b.y+(b.b-b.y)*.52||r.Bottom>b.b+4)continue;
    if(best.IsEmpty||r.Bottom>best.Bottom)best=r;
   }
   if(!best.IsEmpty)return new Rect(best.X-b.x,best.Y-b.y,best.Width,best.Height);
  }catch{}return Rect.Empty;
 }
 async void Scan(IntPtr h){
  scanning=true;next=DateTime.UtcNow.AddSeconds(2);
  try{var a=await Task.Run(()=>Input(h));if(target==h){anchor=a;Report();}}finally{scanning=false;}
 }
 void Report(){
  var ag=target==IntPtr.Zero?"":Agent(target);
  if(notify!=null)notify(!dock?"Свободно":ag==""?"Жду агента":ag,ag);
 }
 void Follow(){
  if(!dock||paused)return;
  var fg=GetForegroundWindow();
  if(fg==handle||GetAncestor(fg,3)==handle){manual=false;return;}
  if(fg!=IntPtr.Zero&&fg!=last){
   last=fg;var ag=Agent(fg);
   target=ag!=""?fg:IntPtr.Zero;anchor=Rect.Empty;next=DateTime.MinValue;manual=false;Report();
  }
  if(manual)return;
  Box b;if(target==IntPtr.Zero||IsIconic(target)||!GetWindowRect(target,out b)){if(mini&&IsVisible)Hide();return;}
  if(!scanning&&DateTime.UtcNow>=next)Scan(target);
  var scale=GetDpiForWindow(target)/96.0;if(scale<=0)scale=1;
  int width=(int)(Width*scale),height=(int)(Height*scale);
  int right=anchor.IsEmpty?b.r-(int)(24*scale):b.x+(int)anchor.Right;
  int bottom=anchor.IsEmpty?b.b-(int)(90*scale):b.y+(int)(anchor.Top-12*scale);
  int x=Math.Max(b.x+8,Math.Min(right-width,b.r-width-8)),y=Math.Max(b.y+8,Math.Min(bottom-height,b.b-height-8));
  if(!IsVisible)Show();
  Box now;if(GetWindowRect(handle,out now)&&(now.x!=x||now.y!=y))SetWindowPos(handle,IntPtr.Zero,x,y,0,0,0x55);
 }
 void StartDock(){
  var timer=new DispatcherTimer{Interval=TimeSpan.FromMilliseconds(120)};
  timer.Tick+=(s,e)=>Follow();timer.Start();Closed+=(s,e)=>timer.Stop();
 }
}
