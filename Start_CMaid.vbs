Set fso = CreateObject("Scripting.FileSystemObject")
Set WshShell = CreateObject("WScript.Shell")
dir = fso.GetParentFolderName(WScript.ScriptFullName)
venvPyw = dir & "\.venv\Scripts\pythonw.exe"
If fso.FileExists(venvPyw) Then
    WshShell.Run """" & venvPyw & """ """ & dir & "\cmaid_desktop.py""", 0, False
Else
    WshShell.Run "pythonw.exe """ & dir & "\cmaid_desktop.py""", 0, False
End If
