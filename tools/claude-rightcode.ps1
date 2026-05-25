param(
  [ValidateSet("opus-4.7", "opus-4.6", "sonnet-4.6", "haiku")]
  [string]$Model = "sonnet-4.6",

  [Parameter(ValueFromRemainingArguments = $true)]
  [string[]]$ClaudeArgs
)

$modelIds = @{
  "opus-4.7" = "claude-opus-4-7"
  "opus-4.6" = "claude-opus-4-6"
  "sonnet-4.6" = "claude-sonnet-4-6"
  "haiku" = "claude-haiku-4-5-20251001"
}

$selectedModel = $modelIds[$Model]
$env:ANTHROPIC_MODEL = $selectedModel

$launchArgs = @("--model", $selectedModel)
if ($ClaudeArgs) {
  $launchArgs += $ClaudeArgs
}

& claude @launchArgs
exit $LASTEXITCODE
