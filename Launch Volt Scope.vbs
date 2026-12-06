Option Explicit
Dim shell, files, folder, python
Set shell = CreateObject("WScript.Shell")
Set files = CreateObject("Scripting.FileSystemObject")
folder = files.GetParentFolderName(WScript.ScriptFullName)
python = files.BuildPath(folder, ".venv\Scripts\pythonw.exe")
If Not files.FileExists(python) Then
    MsgBox "Run start.bat once to install Volt Scope, then use this launcher.", 48, "Volt Scope setup needed"
    WScript.Quit 1
End If
shell.CurrentDirectory = folder
shell.Run Chr(34) & python & Chr(34) & " -m volt_scope", 0, False
