rule SuspiciousStrings
{
  meta:
    description = "Detect suspicious strings often seen in stagers"
    author = "openclaw"
    score = 10

  strings:
    $s1 = "powershell -nop -w hidden"
    $s2 = "/dev/tcp"
    $s3 = "base64 -d"

  condition:
    any of them
}

include "extra_rules.yar"
