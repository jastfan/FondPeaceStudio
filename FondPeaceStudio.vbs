' FondPeace Studio — Silent Native Desktop App Launcher
' Runs launch_app.py via pythonw without any black CMD console window

Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
currentDir = fso.GetParentFolderName(WScript.ScriptFullName)
localApp = WshShell.ExpandEnvironmentStrings("%LOCALAPPDATA%")
pyExe = "pythonw"

If fso.FileExists(localApp & "\Programs\Python\Python313\pythonw.exe") Then
    pyExe = """" & localApp & "\Programs\Python\Python313\pythonw.exe"""
ElseIf fso.FileExists(localApp & "\Programs\Python\Python312\pythonw.exe") Then
    pyExe = """" & localApp & "\Programs\Python\Python312\pythonw.exe"""
End If

' Prefer pythonw.exe for zero-console execution; window style 0 hides any fallback console
WshShell.CurrentDirectory = currentDir
On Error Resume Next
WshShell.Run pyExe & " """ & currentDir & "\launch_app.py""", 0, False
If Err.Number <> 0 Then
    Err.Clear
    WshShell.Run "python """ & currentDir & "\launch_app.py""", 0, False
End If
On Error GoTo 0
