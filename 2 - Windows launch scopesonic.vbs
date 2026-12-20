Option Explicit
Dim shell, files, folder, python
Set shell = CreateObject("WScript.Shell")
Set files = CreateObject("Scripting.FileSystemObject")
folder = files.GetParentFolderName(WScript.ScriptFullName)
python = files.BuildPath(folder, ".venv\Scripts\pythonw.exe")
If Not files.FileExists(python) Then
    MsgBox "Run ""1 - Windows setup (run first).bat"" once to set up scopesonic in this folder. After that, use this launcher.", 48, "scopesonic setup needed"
    WScript.Quit 1
End If
shell.CurrentDirectory = folder
shell.Run Chr(34) & python & Chr(34) & " -m scopesonic", 0, False
