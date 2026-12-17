param(
  [string]$BaseUrl = "http://localhost:8080"
)

$checks = @(
  @{ Name = "health"; Path = "/api/health/"; Match = '"status": "ok"|"status":"ok"' },
  @{ Name = "landing"; Path = "/"; Match = "AI Customer Support Agent" },
  @{ Name = "dashboard"; Path = "/app/"; Match = "root" },
  @{ Name = "demo"; Path = "/demo.html"; Match = "Demo Store" },
  @{ Name = "widget.js"; Path = "/widget.js"; Match = "attachShadow" },
  @{ Name = "api docs"; Path = "/api/docs/"; Match = "swagger" },
  @{ Name = "admin login"; Path = "/admin/login/"; Match = "Django" }
)

$failed = 0
foreach ($check in $checks) {
  $url = "$BaseUrl$($check.Path)"
  try {
    $response = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 20
    $ok = $response.StatusCode -eq 200 -and ($response.Content -match $check.Match)
    if ($ok) {
      Write-Host "PASS $($check.Name) ($($response.StatusCode))" -ForegroundColor Green
    } else {
      Write-Host "FAIL $($check.Name) (status $($response.StatusCode))" -ForegroundColor Red
      $failed += 1
    }
  } catch {
    Write-Host "FAIL $($check.Name) - $($_.Exception.Message)" -ForegroundColor Red
    $failed += 1
  }
}

if ($failed -gt 0) {
  Write-Host "$failed smoke check(s) failed." -ForegroundColor Red
  exit 1
}
Write-Host "All stack smoke checks passed." -ForegroundColor Green
