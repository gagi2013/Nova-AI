# Windows launchers

The launchers are .NET Framework executables. They use the Python environment
in the adjacent .venv folder. Nova's Python files and downloaded models must
remain beside the executables.

- setup.exe creates the environment and downloads the models.
- update.exe installs requirements and downloads missing models.
- nova.exe starts Nova without a console.
- chat.exe opens chat directly.
- debug.exe runs Nova with a console.
- enable-startup.exe and disable-startup.exe control sign-in startup.

The source is NovaLauncher.cs. Build each mode with the .NET Framework C#
compiler using the matching preprocessor symbol.

| Executable | Symbol | Target |
| --- | --- | --- |
| nova.exe | NOVA | winexe |
| setup.exe | SETUP | exe |
| update.exe | UPDATE | exe |
| chat.exe | CHAT | winexe |
| debug.exe | DEBUG | exe |
| enable-startup.exe | ENABLE | exe |
| disable-startup.exe | DISABLE | exe |

The GUI targets reference System.Windows.Forms.dll. The nova.ico file can be
supplied to the compiler with its win32icon option.
