$name=Get-Content name.txt
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /win32icon:icon.ico /out:$name.exe launcher.cs
if($LASTEXITCODE){throw 'Compiler failed'}
& $args[0] build.py
if($LASTEXITCODE){throw 'Packaging failed'}
