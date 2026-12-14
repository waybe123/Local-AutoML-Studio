using System;
using System.IO;
using System.Diagnostics;
class Studio {
 static int Main(string[] args){
 var dir=AppDomain.CurrentDomain.BaseDirectory;
 var p=new ProcessStartInfo(Path.Combine(dir,"runtime","python.exe"),"-B studio.py "+(args.Length>0?"--test":""));
 p.WorkingDirectory=dir;p.UseShellExecute=false;
 var proc=Process.Start(p);proc.WaitForExit();return proc.ExitCode;
 }
}
