#!/usr/bin/env python3
"""reel-edit kit: the same pop-ups on Mac and Windows (and a terminal fallback anywhere else).

    ask(title, text)                     -> True / False        ("Yes, install" / "Not now")
    tell(title, text, button="OK")       -> None                (one button; waits for the click)
    password(title, text)                -> str, or None if cancelled (hidden typing)

Mac: AppleScript dialogs (osascript). Windows: a small always-on-top Windows Forms window (PowerShell).
No screen (SSH, CI): asks in the terminal, or answers "no" when there is no terminal either.
Standard library only.
"""
import os, shutil, subprocess, sys

YES, NO = "Yes, install", "Not now"
MAC = sys.platform == "darwin" and shutil.which("osascript") and not os.environ.get("SSH_CONNECTION")
WIN = os.name == "nt" and shutil.which("powershell") and not os.environ.get("SSH_CONNECTION")

# One Windows Forms dialog for everything: a message, an optional hidden text box, and buttons (first = default).
# The texts come in through environment variables, so no quoting problems. Prints the clicked button, then the typed text.
_PS = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$f = New-Object System.Windows.Forms.Form
$f.Text = $env:RK_TITLE; $f.TopMost = $true; $f.StartPosition = 'CenterScreen'
$f.FormBorderStyle = 'FixedDialog'; $f.MaximizeBox = $false; $f.MinimizeBox = $false; $f.ShowInTaskbar = $true
$f.AutoSize = $true; $f.AutoSizeMode = 'GrowAndShrink'; $f.Padding = New-Object System.Windows.Forms.Padding(14)
$f.Font = New-Object System.Drawing.Font('Segoe UI', 10)
$p = New-Object System.Windows.Forms.FlowLayoutPanel; $p.FlowDirection = 'TopDown'; $p.AutoSize = $true; $p.WrapContents = $false
$l = New-Object System.Windows.Forms.Label; $l.Text = $env:RK_TEXT; $l.AutoSize = $true
$l.MaximumSize = New-Object System.Drawing.Size(460, 0); $l.Margin = New-Object System.Windows.Forms.Padding(0, 0, 0, 10)
$p.Controls.Add($l)
$t = $null
if ($env:RK_SECRET -eq '1') {
  $t = New-Object System.Windows.Forms.TextBox; $t.UseSystemPasswordChar = $true; $t.Width = 460
  $t.Margin = New-Object System.Windows.Forms.Padding(0, 0, 0, 10); $p.Controls.Add($t)
}
$row = New-Object System.Windows.Forms.FlowLayoutPanel; $row.FlowDirection = 'RightToLeft'; $row.AutoSize = $true
$row.MinimumSize = New-Object System.Drawing.Size(460, 0)
$script:clicked = ''
foreach ($name in ($env:RK_BUTTONS -split '\|')) {
  $b = New-Object System.Windows.Forms.Button; $b.Text = $name; $b.AutoSize = $true; $b.Padding = New-Object System.Windows.Forms.Padding(8, 2, 8, 2)
  $b.Add_Click({ param($s, $e) $script:clicked = $s.Text; $f.Close() })
  $row.Controls.Add($b)
}
$f.AcceptButton = $row.Controls[0]
$p.Controls.Add($row); $f.Controls.Add($p)
$f.Add_Shown({ $f.Activate(); if ($t) { $t.Focus() } })
if ($env:RK_TEST_CLICK) {                                         # automated test only: type, then click a button
  $tm = New-Object System.Windows.Forms.Timer; $tm.Interval = 800
  $tm.Add_Tick({ $tm.Stop(); if ($t) { $t.Text = $env:RK_TEST_TEXT }; ($row.Controls | Where-Object { $_.Text -eq $env:RK_TEST_CLICK }).PerformClick() })
  $tm.Start()
}
[void]$f.ShowDialog()
if ($script:clicked -eq '') { exit 2 }
[Console]::Out.Write($script:clicked + "`n")
if ($t) { [Console]::Out.Write($t.Text) }
"""


def _win(title, text, buttons, secret=False):
    """Returns (button, typed) or None if the window was closed or couldn't open."""
    env = dict(os.environ, RK_TITLE=f"reel-edit kit: {title}", RK_TEXT=text, RK_BUTTONS="|".join(buttons),
               RK_SECRET="1" if secret else "0")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-STA", "-ExecutionPolicy", "Bypass",
                            "-Command", _PS], env=env, capture_output=True, timeout=3600)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None if r.returncode == 2 else "error"
    out = r.stdout.decode("utf-8", "replace")
    button, _, typed = out.partition("\n")
    return button.strip(), typed


def _osa_quote(s):
    return s.replace("\\", "\\\\").replace('"', '\\"')


def _mac(title, text, buttons, secret=False):
    b = ", ".join(f'"{_osa_quote(x)}"' for x in reversed(buttons))       # AppleScript lists left to right; default last
    extra = ' default answer "" with hidden answer' if secret else ""
    script = (f'set r to display dialog "{_osa_quote(text)}" with title "reel-edit kit: {_osa_quote(title)}"{extra} '
              f'buttons {{{b}}} default button "{_osa_quote(buttons[0])}" giving up after 1800\n'
              'if gave up of r then error number -128\n'
              + ('return (button returned of r) & linefeed & (text returned of r)' if secret else 'return button returned of r'))
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    if r.returncode != 0:
        return None if "-128" in r.stderr else "error"
    button, _, typed = r.stdout.rstrip("\n").partition("\n")
    return button, typed


def _dialog(title, text, buttons, secret=False):
    if MAC:
        return _mac(title, text, buttons, secret)
    if WIN:
        return _win(title, text, buttons, secret)
    return "error"


def _terminal_line(prompt):
    """Read one line from the person at the keyboard (not from a pipe), or None if there is nobody."""
    try:
        if os.name == "nt":
            with open("CONIN$") as i, open("CONOUT$", "w") as o:
                o.write(prompt); o.flush(); return i.readline()
        with open("/dev/tty", "r+") as tty:
            tty.write(prompt); tty.flush(); return tty.readline()
    except OSError:
        return None


def ask(title, text):
    if os.environ.get("REEL_EDIT_YES"):
        return True
    r = _dialog(title, text, [YES, NO])
    if r not in ("error",):
        return bool(r) and r[0] == YES
    line = _terminal_line(f"\n{title}: {text}\nInstall it? [Y/n] ")
    return line is not None and line.strip().lower() in ("", "y", "yes")


def tell(title, text, button="OK"):
    r = _dialog(title, text, [button])
    if r == "error":
        print(f"\n{title}: {text}")
        if button != "OK":
            _terminal_line(f"Press Enter when done ({button}) ")


def password(title, text):
    r = _dialog(title, text, ["Unlock", "Cancel"], secret=True)
    if r is None:
        return None
    if r != "error":
        return r[1] if r[0] == "Unlock" else None
    try:
        import getpass
        return getpass.getpass(text + " ")                       # hidden; reads the keyboard (tty / console)
    except (EOFError, OSError, KeyboardInterrupt):
        pass
    if not sys.stdin.isatty():                                    # no keyboard at all: one line from stdin
        line = sys.stdin.readline()
        return line.rstrip("\r\n") if line else None
    return None


if __name__ == "__main__":                                        # quick look: python3 popup.py
    print(ask("Test", "Does this pop-up look right?"))
