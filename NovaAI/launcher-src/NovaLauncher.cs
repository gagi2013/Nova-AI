using System;
using System.Diagnostics;
using System.IO;
#if NOVA || CHAT
using System.Windows.Forms;
#endif

internal static class NovaLauncher
{
    private static readonly string Root = AppDomain.CurrentDomain.BaseDirectory;
    private static string Python { get { return Path.Combine(Root, ".venv", "Scripts", "python.exe"); } }
    private static string PythonW { get { return Path.Combine(Root, ".venv", "Scripts", "pythonw.exe"); } }

    private static int Run(string executable, string arguments)
    {
        ProcessStartInfo info = new ProcessStartInfo(executable, arguments);
        info.WorkingDirectory = Root;
        info.UseShellExecute = false;
        using (Process process = Process.Start(info))
        {
            process.WaitForExit();
            return process.ExitCode;
        }
    }

    private static void RequireEnvironment()
    {
        if (!File.Exists(Python))
            throw new InvalidOperationException("Python environment missing. Run setup.exe first.");
    }

    private static void Launch(bool chat)
    {
        if (!File.Exists(PythonW) || !File.Exists(Path.Combine(Root, "launcher.py")))
            throw new InvalidOperationException("Nova is not set up. Run setup.exe first.");
        ProcessStartInfo info = new ProcessStartInfo(PythonW, chat ? "launcher.py --chat" : "launcher.py");
        info.WorkingDirectory = Root;
        info.UseShellExecute = false;
        info.CreateNoWindow = true;
        Process.Start(info);
    }

    private static void Checked(string executable, string arguments)
    {
        int code = Run(executable, arguments);
        if (code != 0)
            throw new InvalidOperationException("A setup step failed with exit code " + code + ".");
    }

    private static void Setup(bool update)
    {
        if (!update && !File.Exists(Python))
        {
            int code;
            try { code = Run("py.exe", "-3.12 -m venv .venv"); }
            catch (System.ComponentModel.Win32Exception) { code = -1; }
            if (code != 0)
                Checked("py.exe", "-3 -m venv .venv");
        }
        RequireEnvironment();
        if (!update)
            Checked(Python, "-m pip install --upgrade pip");
        Checked(Python, "-m pip install -r requirements.txt");
        Checked(Python, "download_model.py");
        Checked(Python, "download_voice.py");
        Checked(Python, "download_recognition.py");
        if (!update)
            Checked(Python, "startup.py on");
    }

    private static void Pause()
    {
        try
        {
            Console.WriteLine();
            Console.WriteLine("Press any key to close.");
            if (!Console.IsInputRedirected) Console.ReadKey(true);
        }
        catch (InvalidOperationException) { }
    }

    [STAThread]
    private static int Main(string[] args)
    {
        if (args.Length == 1 && args[0] == "--self-test")
            return File.Exists(Path.Combine(Root, "launcher.py")) ? 0 : 1;
        try
        {
#if NOVA
            Launch(false);
#elif CHAT
            Launch(true);
#elif SETUP
            Setup(false);
            Console.WriteLine("Setup complete. Open nova.exe.");
#elif UPDATE
            Setup(true);
            Console.WriteLine("Update complete. Open nova.exe.");
#elif DEBUG
            RequireEnvironment();
            int result = Run(Python, "-u launcher.py");
            Console.WriteLine("Nova exited with code " + result + ".");
#elif ENABLE
            RequireEnvironment();
            Checked(Python, "startup.py on");
            Console.WriteLine("Nova will start at Windows sign-in.");
#elif DISABLE
            RequireEnvironment();
            Checked(Python, "startup.py off");
            Console.WriteLine("Nova will no longer start at Windows sign-in.");
#else
            throw new InvalidOperationException("Launcher mode was not specified.");
#endif
#if !NOVA && !CHAT
            Pause();
#endif
            return 0;
        }
        catch (Exception error)
        {
#if NOVA || CHAT
            MessageBox.Show(error.Message, "Nova AI", MessageBoxButtons.OK, MessageBoxIcon.Error);
#else
            Console.Error.WriteLine(error.Message);
            Pause();
#endif
            return 1;
        }
    }
}
