# Wokwi CLI local — projet 2 serre
# 1. Token : https://wokwi.com/dashboard/ci
#    $env:WOKWI_CLI_TOKEN = "wok_..."
# 2. PATH (si wokwi-cli introuvable) :
#    $env:Path += ";$env:USERPROFILE\.wokwi\bin"

$WokwiCli = "$env:USERPROFILE\.wokwi\bin\wokwi-cli.exe"
$Project = $PSScriptRoot

& $WokwiCli lint $Project
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if ($args -contains "--sim") {
    & $WokwiCli $Project --timeout 45000 --expect-text "MQTT OK"
}
