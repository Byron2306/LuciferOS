rule ReverseShell_Patterns
{
  meta:
    description = "Reverse shell keywords / typical one-liners"
    author = "openclaw"
  strings:
    $s1 = "/dev/tcp"
    $s2 = "python -c 'import socket'"
    $s3 = "bash -i >& /dev/tcp/"
    $s4 = "nc -e"
  condition:
    any of them
}

rule SuspiciousDownload
{
  meta:
    description = "Detect simple suspicious download commands"
    author = "openclaw"
  strings:
    $c1 = "curl -sL"
    $c2 = "wget -qO-"
  condition:
    any of them
}

rule Powershell_Obfuscation
{
  meta:
    description = "PowerShell obfuscation invocation often used in stagers"
    author = "openclaw"
  strings:
    $p1 = "powershell -nop -w hidden"
    $p2 = "IEX (New-Object Net.WebClient)"
  condition:
    any of them
}
