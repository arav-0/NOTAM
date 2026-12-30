Set WshShell = CreateObject("WScript.Shell")
Set FSO = CreateObject("Scripting.FileSystemObject")
BackendDir = "C:\Users\Arav\.gemini\antigravity\scratch\notam-intelligence\backend"
WshShell.CurrentDirectory = BackendDir
WshShell.Environment("Process")("NO_BROWSER") = "1"
WshShell.Run "pythonw run_local.py", 0, False
