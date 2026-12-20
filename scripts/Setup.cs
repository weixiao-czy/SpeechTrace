// Built with the Windows .NET Framework compiler. No setup runtime or elevation.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Threading.Tasks;
using System.Windows.Forms;

[assembly: AssemblyTitle("SpeechTrace Setup")]
[assembly: AssemblyProduct("SpeechTrace")]

static class Setup
{
    internal static bool English = System.Globalization.CultureInfo.CurrentUICulture.TwoLetterISOLanguageName != "zh";

    internal static string Tr(string zh, string en)
    {
        return English ? en : zh;
    }

    [DllImport("user32.dll")]
    private static extern bool SetProcessDPIAware();

    [STAThread]
    static int Main(string[] args)
    {
        if (args.Length == 1 && args[0] == "--verify")
        {
            try { Unpack(null); return 0; }
            catch { return 1; }
        }
        if (args.Length != 0) return 2;
        SetProcessDPIAware();
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new SetupForm());
        return 0;
    }

    public static string DefaultFolder()
    {
        var drive = new DriveInfo("D");
        string parent = drive.DriveType == DriveType.Fixed && drive.IsReady
            ? @"D:\"
            : Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        return Path.Combine(parent, "Programs", "SpeechTrace");
    }

    public static string ValidateFolder(string path)
    {
        path = path.Trim();
        if (path.Length < 4 || path[1] != ':' || path[2] != '\\' || path.IndexOf(':', 2) != -1)
            throw new IOException(Setup.Tr(@"请填写本地文件夹的完整路径，例如 D:\Programs\SpeechTrace。", @"Enter a full local path such as D:\Programs\SpeechTrace."));
        var folder = new DirectoryInfo(path);
        if (folder.Parent == null || new DriveInfo(folder.Root.Name).DriveType != DriveType.Fixed)
            throw new IOException(Setup.Tr("请选择本地磁盘上的子文件夹。", "Choose a subfolder on a local drive."));
        for (var current = folder; current != null; current = current.Parent)
        {
            if (current.Exists && (current.Attributes & FileAttributes.ReparsePoint) != 0)
                throw new IOException(Setup.Tr("请选择不经过符号链接或目录联接的安装位置。", "Choose a path without symbolic links or junctions."));
        }
        if (File.Exists(folder.FullName) || (folder.Exists && folder.EnumerateFileSystemInfos().Any()))
            throw new IOException(Setup.Tr("目标位置已有文件，请选择空文件夹或新的目录名。", "This folder contains files. Choose an empty folder or a new name."));
        return folder.FullName;
    }

    private static string RelativeName(ZipArchiveEntry entry)
    {
        string name = entry.FullName.Replace('/', '\\').TrimEnd('\\');
        foreach (var part in name.Split('\\'))
        {
            if (part.Length == 0 || part.EndsWith(".") || part.EndsWith(" ") ||
                part.IndexOfAny(Path.GetInvalidFileNameChars()) != -1)
                throw new InvalidDataException(Setup.Tr("安装包中存在无效路径。", "The installer contains an invalid path."));
        }
        return name;
    }

    // --verify uses exactly the same checks and decompressor, with no disk writes.
    private static void Unpack(string destination)
    {
        var assembly = Assembly.GetExecutingAssembly();
        using (var payload = assembly.GetManifestResourceStream("SpeechTrace.Payload"))
        using (var manifest = new StreamReader(assembly.GetManifestResourceStream("SpeechTrace.Digest")))
        using (var sha = SHA256.Create())
        {
            string actual = BitConverter.ToString(sha.ComputeHash(payload)).Replace("-", "");
            if (actual != manifest.ReadToEnd())
                throw new InvalidDataException(Setup.Tr("安装包校验失败，请重新获取安装包。", "Integrity check failed. Download the installer again."));
            payload.Position = 0;
            using (var archive = new ZipArchive(payload, ZipArchiveMode.Read))
            {
                var files = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
                foreach (var entry in archive.Entries)
                {
                    string name = RelativeName(entry);
                    if (destination != null && Path.Combine(destination, name).Length >= 248)
                        throw new IOException(Setup.Tr("安装路径过长，请选择更短的目录名。", "Choose a shorter installation path."));
                    if (entry.Name.Length != 0 && !files.Add(name))
                        throw new InvalidDataException(Setup.Tr("安装包存在重复文件。", "The installer contains duplicate files."));
                }
                if (!files.Contains("SpeechTrace.exe") || !files.Contains("SpeechTrace-MCP.exe") ||
                    !files.Any(f => f.StartsWith(@"_internal\", StringComparison.OrdinalIgnoreCase)))
                    throw new InvalidDataException(Setup.Tr("安装包缺少必要组件。", "A required component is missing."));

                if (destination != null) Directory.CreateDirectory(ValidateFolder(destination));
                byte[] buffer = new byte[81920];
                foreach (var entry in archive.Entries)
                {
                    string file = destination == null ? null : Path.Combine(destination, RelativeName(entry));
                    bool directory = entry.Name.Length == 0;
                    if (file != null)
                        Directory.CreateDirectory(directory ? file : Path.GetDirectoryName(file));
                    if (directory) continue;
                    using (var input = entry.Open())
                    using (Stream output = file == null ? Stream.Null :
                           new FileStream(file, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                    {
                        int n;
                        long count = 0;
                        while ((n = input.Read(buffer, 0, buffer.Length)) > 0)
                        {
                            output.Write(buffer, 0, n);
                            count += n;
                        }
                        if (count != entry.Length) throw new InvalidDataException(Setup.Tr("安装文件不完整。", "An installation file is incomplete."));
                    }
                }
            }
        }
    }

    public static void Install(string folder)
    {
        if (String.IsNullOrEmpty(folder)) throw new IOException(Setup.Tr("请选择安装位置。", "Choose an installation folder."));
        Unpack(ValidateFolder(folder));
    }

    public static string CreateShortcut(string folder)
    {
        string desktop = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
        if (String.IsNullOrEmpty(desktop)) return Setup.Tr("未找到当前用户的桌面。", "Desktop folder unavailable.");
        string file = Path.Combine(desktop, "SpeechTrace.lnk");
        if (File.Exists(file)) return Setup.Tr("桌面上已有同名快捷方式，已保留。", "Kept the existing desktop shortcut.");
        dynamic shell = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic shortcut = shell.CreateShortcut(file);
        shortcut.TargetPath = Path.Combine(folder, "SpeechTrace.exe");
        shortcut.WorkingDirectory = folder;
        shortcut.Save();
        return Setup.Tr("已创建桌面快捷方式。", "Desktop shortcut created.");
    }
}

sealed class SetupForm : Form
{
    readonly Button language = new Button { AutoSize = true, Anchor = AnchorStyles.Right };
    readonly TextBox location = new TextBox();
    readonly CheckBox link = new CheckBox { AutoSize = true };
    readonly Button browse = new Button { AutoSize = true };
    readonly Button install = new Button { AutoSize = true, Padding = new Padding(20, 4, 20, 4) };
    readonly Label status = new Label { AutoSize = true };
    bool working, done;

    public SetupForm()
    {
        StartPosition = FormStartPosition.CenterScreen;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        ShowIcon = false;
        BackColor = Color.White;
        ForeColor = Color.FromArgb(27, 39, 56);
        Font = new Font("Microsoft YaHei UI", 10);
        AutoSize = true;
        AutoSizeMode = AutoSizeMode.GrowAndShrink;
        var panel = new TableLayoutPanel {
            AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, ColumnCount = 2,
            Padding = new Padding(24), Dock = DockStyle.Fill
        };
        panel.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        panel.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        var title = new Label { AutoSize = true, Text = "SpeechTrace",
            Font = new Font(Font.FontFamily, 19, FontStyle.Bold) };
        var subtitle = new Label { AutoSize = true,
            Margin = new Padding(4, 4, 4, 20) };
        var pathLabel = new Label { AutoSize = true };
        using (Graphics g = CreateGraphics())
            location.MinimumSize = new Size((int)(395 * g.DpiX / 96), 0);
        location.Text = Setup.DefaultFolder();
        location.Anchor = AnchorStyles.Left | AnchorStyles.Right;
        browse.Anchor = AnchorStyles.Right;
        link.Margin = new Padding(4, 8, 4, 20);
        status.Anchor = AnchorStyles.Left;
        status.ForeColor = Color.FromArgb(79, 93, 109);
        install.Anchor = AnchorStyles.Right;
        install.FlatStyle = FlatStyle.Flat;
        install.FlatAppearance.BorderSize = 0;
        install.BackColor = Color.FromArgb(72, 71, 227);
        install.ForeColor = Color.White;
        Action refreshLanguage = () => {
            Text = Setup.Tr("安装 SpeechTrace", "Install SpeechTrace");
            language.Text = Setup.Tr("English", "中文");
            subtitle.Text = Setup.Tr("本地音频对齐与采集诊断   ·   桌面端和 MCP 服务",
                                     "Local audio diagnostics   ·   Desktop app and MCP server");
            pathLabel.Text = Setup.Tr("安装到空文件夹   ·   不覆盖已有文件", "Choose a new or empty folder");
            browse.Text = Setup.Tr("浏览…", "Browse…");
            link.Text = Setup.Tr("在桌面创建快捷方式", "Create a desktop shortcut");
            install.Text = Setup.Tr("安装", "Install");
            status.Text = Setup.Tr("为当前用户安装，不会开机自启。", "For this user only. No launch at startup.");
        };
        refreshLanguage();
        language.Click += (sender, e) => {
            Setup.English = !Setup.English;
            refreshLanguage();
        };
        panel.Controls.Add(title, 0, 0);
        panel.Controls.Add(language, 1, 0);
        panel.Controls.Add(subtitle, 0, 1);
        panel.Controls.Add(pathLabel, 0, 2);
        foreach (var label in new[] { subtitle, pathLabel }) panel.SetColumnSpan(label, 2);
        panel.Controls.Add(location, 0, 3);
        panel.Controls.Add(browse, 1, 3);
        panel.Controls.Add(link, 0, 4);
        panel.Controls.Add(status, 0, 5);
        panel.Controls.Add(install, 1, 5);
        Controls.Add(panel);
        AcceptButton = install;
        browse.Click += Browse;
        install.Click += StartInstallation;
        FormClosing += (sender, e) => { if (working) e.Cancel = true; };
    }

    void Browse(object sender, EventArgs e)
    {
        using (var dialog = new FolderBrowserDialog {
            Description = Setup.Tr("请选择空文件夹。也可在主界面填写新的目录名。", "Choose an empty folder or enter a new path in the installer."),
            SelectedPath = location.Text, ShowNewFolderButton = true
        })
        {
            if (dialog.ShowDialog(this) == DialogResult.OK) location.Text = dialog.SelectedPath;
        }
    }

    async void StartInstallation(object sender, EventArgs e)
    {
        if (done) { Close(); return; }
        working = true;
        language.Enabled = install.Enabled = browse.Enabled = location.Enabled = link.Enabled = false;
        status.Text = Setup.Tr("正在校验并安装…", "Verifying and installing…");
        try
        {
            string folder = Setup.ValidateFolder(location.Text);
            await Task.Run(() => Setup.Install(folder));
            string note = Setup.Tr("可从安装目录运行 SpeechTrace.exe。", "Run SpeechTrace.exe from the installation folder.");
            if (link.Checked)
            {
                try { note = Setup.CreateShortcut(folder); }
                catch { note = Setup.Tr("桌面快捷方式未能创建。", "Could not create the desktop shortcut."); }
            }
            done = true;
            Text = Setup.Tr("安装完成", "Installation complete");
            status.Text = Setup.Tr("安装完成。", "Installed. ") + note;
            location.Text = folder;
            location.ReadOnly = true;
            install.Text = Setup.Tr("完成", "Finish");
        }
        catch (Exception ex)
        {
            status.Text = Setup.Tr("未完成安装，请检查目标位置。", "Check the destination and try again.");
            language.Enabled = browse.Enabled = link.Enabled = true;
            MessageBox.Show(this, ex.Message, Setup.Tr("无法安装", "Installation failed"), MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
        finally
        {
            working = false;
            install.Enabled = location.Enabled = true;
        }
    }
}
