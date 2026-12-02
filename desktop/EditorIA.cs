using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Windows.Forms;

[assembly: AssemblyTitle("Editor IA")]
[assembly: AssemblyVersion("0.2.0.0")]

internal sealed class EditorWindow : Form
{
    private readonly TextBox video = new TextBox();
    private readonly TextBox transcript = new TextBox();
    private readonly TextBox output = new TextBox();
    private readonly TextBox cli = new TextBox();
    private readonly TextBox brief = new TextBox { Enabled = false };
    private readonly TextBox log = new TextBox { Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical };
    private readonly CheckBox ai = new CheckBox { AutoSize = true, Text = "Usar IA da OpenAI" };
    private readonly Button edit = new Button { AutoSize = true, Text = "Editar vídeo" };
    private readonly Button check = new Button { AutoSize = true, Text = "Verificar atualização" };
    private readonly Button open = new Button { AutoSize = true, Text = "Abrir saída", Enabled = false };
    private readonly Label status = new Label { AutoSize = true };
    private readonly TableLayoutPanel grid = new TableLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(18), ColumnCount = 3 };
    private string completedFolder;

    [STAThread]
    private static int Main(string[] args)
    {
        if (args.Length > 0)
            return Run(args).GetAwaiter().GetResult().Item1;
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new EditorWindow());
        return 0;
    }

    private EditorWindow()
    {
        Text = "Editor IA";
        Font = new Font("Segoe UI", 10);
        StartPosition = FormStartPosition.CenterScreen;
        MinimumSize = new Size(700, 480);
        Size = new Size(800, 530);
        grid.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        grid.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100F));
        grid.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        Controls.Add(grid);
        PathField("Vídeo", video, "Vídeos|*.mp4;*.mov;*.mkv;*.webm;*.m4v;*.avi", delegate
        {
            if (String.IsNullOrWhiteSpace(output.Text))
                output.Text = Path.Combine(Path.GetDirectoryName(video.Text), "edicao-" + DateTime.Now.ToString("yyyyMMdd-HHmmss"));
        });
        PathField("Transcrição", transcript, "Transcrições|*.json;*.txt");
        PathField("Nova pasta de saída", output, null);
        PathField("FilmCraft CLI", cli, "FilmCraft CLI|filmcraft-cli.exe", async delegate { await Check(); });
        PathField("Briefing (IA)", brief, null);
        ai.CheckedChanged += delegate { brief.Enabled = ai.Checked; };
        Wide(ai);
        Wide(new Label { AutoSize = true, Text = "Com IA, a transcrição vai para a OpenAI. TXT sem tempos também envia o vídeo." });
        var actions = new FlowLayoutPanel { AutoSize = true, Dock = DockStyle.Top };
        var download = new LinkLabel { AutoSize = true, Text = "Baixar FilmCraft", Margin = new Padding(8, 7, 0, 0) };
        download.LinkClicked += delegate { Process.Start("https://github.com/storytold/filmcraft/releases/latest"); };
        actions.Controls.AddRange(new Control[] { edit, open, check, download });
        Wide(actions);
        Wide(status);
        log.Dock = DockStyle.Fill;
        Wide(log, SizeType.Percent);
        edit.Click += async delegate { await Edit(); };
        check.Click += async delegate { await Check(); };
        open.Click += delegate { if (Directory.Exists(completedFolder)) Process.Start("explorer.exe", Quote(completedFolder)); };
        Shown += async delegate { await Check(); };
        FormClosing += delegate(object sender, FormClosingEventArgs e) { if (!edit.Enabled) e.Cancel = true; };
    }

    private void Wide(Control control, SizeType height = SizeType.AutoSize)
    {
        int row = grid.RowCount++;
        grid.RowStyles.Add(new RowStyle(height, 100F));
        grid.Controls.Add(control, 0, row);
        grid.SetColumnSpan(control, 3);
    }

    private void PathField(string label, TextBox field, string filter, Action selected = null)
    {
        int row = grid.RowCount++;
        grid.RowStyles.Add(new RowStyle(SizeType.AutoSize));
        grid.Controls.Add(new Label { Text = label, AutoSize = true, Anchor = AnchorStyles.Left }, 0, row);
        field.Dock = DockStyle.Fill;
        grid.Controls.Add(field, 1, row);
        if (filter == null)
        {
            grid.SetColumnSpan(field, 2);
            return;
        }
        var picker = new Button { AutoSize = true, Text = "Procurar…" };
        picker.Click += delegate
        {
            using (var dialog = new OpenFileDialog { Filter = filter })
            {
                if (dialog.ShowDialog(this) != DialogResult.OK) return;
                field.Text = dialog.FileName;
                if (selected != null) selected();
            }
        };
        grid.Controls.Add(picker, 2, row);
    }

    private List<string> Options()
    {
        var options = new List<string>();
        if (!String.IsNullOrWhiteSpace(cli.Text)) options.AddRange(new[] { "-FilmCraft", cli.Text.Trim() });
        return options;
    }

    private async Task Check()
    {
        if (!check.Enabled) return;
        check.Enabled = false;
        status.Text = "Verificando a versão do FilmCraft…";
        try
        {
            var options = Options();
            options.Add("-VerificarAtualizacao");
            var result = await Run(options);
            status.Text = result.Item2.Split('\n')[0].Trim();
        }
        catch (Exception error) { status.Text = "Falha na verificação. " + error.Message; }
        finally { check.Enabled = true; }
    }

    private async Task Edit()
    {
        if (!File.Exists(video.Text) || !File.Exists(transcript.Text) || String.IsNullOrWhiteSpace(output.Text))
        {
            log.Text = "Selecione o vídeo, a transcrição e uma pasta de saída nova.";
            return;
        }
        var options = Options();
        options.AddRange(new[] { "-Video", video.Text, "-Transcricao", transcript.Text, "-Saida", output.Text.Trim() });
        if (ai.Checked)
        {
            options.Add("-UsarIA");
            if (!String.IsNullOrWhiteSpace(brief.Text)) options.AddRange(new[] { "-Briefing", brief.Text });
        }
        edit.Enabled = false;
        open.Enabled = false;
        log.Text = "Processando a edição…";
        try
        {
            string folder = Path.GetFullPath(output.Text.Trim());
            var result = await Run(options);
            log.Text = result.Item2;
            completedFolder = folder;
            open.Enabled = Directory.Exists(folder);
        }
        catch (Exception error) { log.Text = error.Message; }
        finally { edit.Enabled = true; }
    }

    private static async Task<Tuple<int, string>> Run(IEnumerable<string> arguments)
    {
        string folder = Path.Combine(Path.GetTempPath(), "editor-ia-app-" + Guid.NewGuid());
        Directory.CreateDirectory(folder);
        string[] scripts = { "automatico.ps1", "editar.ps1" };
        try
        {
            foreach (string name in scripts)
            {
                using (var source = Assembly.GetExecutingAssembly().GetManifestResourceStream(name))
                using (var destination = File.Create(Path.Combine(folder, name)))
                    source.CopyTo(destination);
            }
            var command = new[] { "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "RemoteSigned",
                "-File", Path.Combine(folder, scripts[0]) }.Concat(arguments);
            var start = new ProcessStartInfo
            {
                FileName = Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe"),
                Arguments = string.Join(" ", command.Select(Quote)),
                UseShellExecute = false, CreateNoWindow = true,
                RedirectStandardOutput = true, RedirectStandardError = true
            };
            using (var process = Process.Start(start))
            {
                Task<string> stdout = process.StandardOutput.ReadToEndAsync();
                Task<string> stderr = process.StandardError.ReadToEndAsync();
                await Task.WhenAll(stdout, stderr).ConfigureAwait(false);
                process.WaitForExit();
                return Tuple.Create(process.ExitCode, (stdout.Result + stderr.Result).Trim());
            }
        }
        finally
        {
            foreach (string name in scripts) File.Delete(Path.Combine(folder, name));
            Directory.Delete(folder);
        }
    }

    private static string Quote(string value)
    {
        return "\"" + Regex.Replace(value, "(\\\\*)(\"|$)", delegate(Match match)
        {
            if (match.Length == 0) return "";
            string end = match.Groups[2].Value;
            return match.Groups[1].Value + match.Groups[1].Value + (end.Length > 0 ? "\\\"" : "");
        }) + "\"";
    }
}
