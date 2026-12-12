
$ErrorActionPreference = "Stop"

$BaseUrl = "http://localhost:8081"
$ApiUrl = "http://localhost:8080"

$Results = [System.Collections.Generic.List[object]]::new()

function Add-Result($Name, $Passed, $Detail) {
    $Results.Add([PSCustomObject]@{
        Test = $Name
        Result = if ($Passed) { "PASS" } else { "FAIL" }
        Detail = [string]$Detail
    })

    if ($Passed) {
        Write-Host "$Name : PASS - $Detail" -ForegroundColor Green
    }
    else {
        Write-Host "$Name : FAIL - $Detail" -ForegroundColor Red
    }
}

function Get-HttpStatus($ErrorRecord) {
    try {
        return [int]$ErrorRecord.Exception.Response.StatusCode.value__
    }
    catch {
        return 0
    }
}

function Get-Token($Email, $Password) {
    $body = @{
        email = $Email
        password = $Password
    } | ConvertTo-Json -Compress

    $response = Invoke-RestMethod `
        -Uri "$ApiUrl/api/auth/login" `
        -Method Post `
        -ContentType "application/json" `
        -Body $body

    if (-not $response.token) {
        throw "Login response did not contain a JWT token."
    }

    return [string]$response.token
}

function Invoke-Api($Method, $Path, $Token, $Body = $null) {
    $headers = @{
        Authorization = "Bearer $Token"
    }

    $params = @{
        Uri = "$ApiUrl$Path"
        Method = $Method
        Headers = $headers
    }

    if ($null -ne $Body) {
        $params.ContentType = "application/json"
        $params.Body = $Body | ConvertTo-Json -Depth 10 -Compress
    }

    return Invoke-RestMethod @params
}

function Read-PasswordSecurely($Prompt) {
    $secure = Read-Host $Prompt -AsSecureString
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)

    try {
        return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
    }
    finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    }
}

Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "   DATADOCTOR COMBINED VERIFICATION" -ForegroundColor Cyan
Write-Host "========================================`n" -ForegroundColor Cyan

# 1. Docker container status
try {
    $containerOutput = docker compose ps --format json

    if ($LASTEXITCODE -ne 0) {
        throw "Docker Compose status command failed."
    }

    $containers = @(
        $containerOutput |
        Where-Object { -not [string]::IsNullOrWhiteSpace($_) } |
        ForEach-Object { $_ | ConvertFrom-Json }
    )

    $apiContainer = $containers |
        Where-Object { $_.Service -eq "java-backend" } |
        Select-Object -First 1

    if ($apiContainer -and $apiContainer.State -eq "running") {
        Add-Result "Backend container" $true $apiContainer.State
    }
    else {
        Add-Result "Backend container" $false "Backend container is not running"
    }
}
catch {
    Add-Result "Backend container" $false $_.Exception.Message
}

# 2. Backend health
try {
    $health = Invoke-RestMethod `
        -Uri "$ApiUrl/api/health" `
        -Method Get

    $healthOK = ($health.status -eq "ok")

    Add-Result "Backend health" $healthOK $health.status
}
catch {
    Add-Result "Backend health" $false $_.Exception.Message
}

# 3. Frontend reachability
try {
    $web = Invoke-WebRequest `
        -Uri $BaseUrl `
        -Method Get `
        -UseBasicParsing

    Add-Result "Frontend reachable" ($web.StatusCode -eq 200) "HTTP $($web.StatusCode)"
}
catch {
    Add-Result "Frontend reachable" $false $_.Exception.Message
}

# 4. Login both test accounts
Write-Host "`nEnter your two existing test accounts." -ForegroundColor Yellow
Write-Host "Passwords are requested locally and will not be displayed.`n"

$email1 = Read-Host "First test account email"
$password1 = Read-PasswordSecurely "First account password"

$email2 = Read-Host "Second test account email"
$password2 = Read-PasswordSecurely "Second account password"

$token1 = $null
$token2 = $null

try {
    $token1 = Get-Token $email1 $password1
    Add-Result "First account login" $true "JWT received"
}
catch {
    Add-Result "First account login" $false $_.Exception.Message
}

try {
    $token2 = Get-Token $email2 $password2
    Add-Result "Second account login" $true "JWT received"
}
catch {
    Add-Result "Second account login" $false $_.Exception.Message
}

$password1 = $null
$password2 = $null

# Continue only if both logins succeeded
if ($token1 -and $token2) {

    $temp = Join-Path $env:TEMP (
        "datadoctor-test-" + [guid]::NewGuid().ToString("N") + ".csv"
    )

    $csvBytes = [System.Text.Encoding]::UTF8.GetBytes(
        "name,age,city`nAsha,20,Delhi`nAsha,20,Delhi`nRiya,,Mumbai`n"
    )

    [System.IO.File]::WriteAllBytes($temp, $csvBytes)

    $datasetId = $null
    $exportIds = @()

    try {

        # 5. CSV upload and analysis
        Add-Type -AssemblyName System.Net.Http

        $client = New-Object System.Net.Http.HttpClient
        $multipart = New-Object System.Net.Http.MultipartFormDataContent

        $fileContent = New-Object System.Net.Http.ByteArrayContent -ArgumentList @(,$csvBytes)

        $fileContent.Headers.ContentType =
            [System.Net.Http.Headers.MediaTypeHeaderValue]::Parse("text/csv")

        $multipart.Add($fileContent, "file", "verification.csv")

        $client.DefaultRequestHeaders.Authorization =
            New-Object System.Net.Http.Headers.AuthenticationHeaderValue(
                "Bearer", $token1
            )

        $uploadResponse = $client.PostAsync(
            "$ApiUrl/api/datasets/analyze",
            $multipart
        ).GetAwaiter().GetResult()

        $uploadText = $uploadResponse.Content.ReadAsStringAsync().
            GetAwaiter().GetResult()

        if (-not $uploadResponse.IsSuccessStatusCode) {
            throw "Upload failed: $($uploadResponse.StatusCode) $uploadText"
        }

        $upload = $uploadText | ConvertFrom-Json
        $datasetId = $upload.datasetId

        if ($null -eq $datasetId) {
            throw "Upload response did not contain datasetId."
        }

        Add-Result "CSV upload and analysis" $true "Dataset ID $datasetId"

        $multipart.Dispose()
        $client.Dispose()

        # 6. Cleaning preview
        $options = @{
            remove_duplicates = $true
            missing_strategy = "none"
            preview_rows = 20
        }

        $preview = Invoke-Api `
            "POST" `
            "/api/datasets/$datasetId/preview" `
            $token1 `
            $options

        Add-Result "Cleaning preview" ($null -ne $preview) "Preview response received"

        # 7. CSV and XLSX export
        foreach ($format in @("csv", "xlsx")) {

            $request = @{
                format = $format
                options = $options
            } | ConvertTo-Json -Depth 10 -Compress

            $outputFile = Join-Path $env:TEMP (
                "datadoctor-export-" +
                [guid]::NewGuid().ToString("N") +
                ".$format"
            )

            try {
                Invoke-WebRequest `
                    -Uri "$ApiUrl/api/datasets/$datasetId/export" `
                    -Method Post `
                    -Headers @{ Authorization = "Bearer $token1" } `
                    -ContentType "application/json" `
                    -Body $request `
                    -OutFile $outputFile `
                    -UseBasicParsing

                $validFile = (
                    (Test-Path $outputFile) -and
                    ((Get-Item $outputFile).Length -gt 0)
                )

                $fileSize = if (Test-Path $outputFile) {
                    (Get-Item $outputFile).Length
                } else {
                    0
                }

                Add-Result "$format export" $validFile "File size $fileSize bytes"
            }
            catch {
                Add-Result "$format export" $false $_.Exception.Message
            }
            finally {
                if (Test-Path $outputFile) {
                    Remove-Item $outputFile -Force
                }
            }
        }

        # 8. Export history
        $history = Invoke-Api `
            "GET" `
            "/api/datasets/$datasetId/exports" `
            $token1

        $historyRecords = @($history)

        $csvRecord = @(
            $historyRecords |
            Where-Object { $_.format -ieq "csv" }
        )

        $xlsxRecord = @(
            $historyRecords |
            Where-Object { $_.format -ieq "xlsx" }
        )

        $historyOK = (
            $csvRecord.Count -ge 1 -and
            $xlsxRecord.Count -ge 1
        )

        Add-Result "CSV/XLSX export history" `
            $historyOK `
            "CSV=$($csvRecord.Count), XLSX=$($xlsxRecord.Count)"

        # 9. Download all export history records
        foreach ($record in $historyRecords) {

            $downloadPath = Join-Path $env:TEMP (
                "datadoctor-history-" +
                [guid]::NewGuid().ToString("N")
            )

            try {
                Invoke-WebRequest `
                    -Uri "$ApiUrl/api/exports/$($record.id)/download" `
                    -Headers @{ Authorization = "Bearer $token1" } `
                    -OutFile $downloadPath `
                    -UseBasicParsing

                $valid = (
                    (Test-Path $downloadPath) -and
                    ((Get-Item $downloadPath).Length -gt 0)
                )

                Add-Result `
                    "Download export $($record.id)" `
                    $valid `
                    "Downloaded file verified"

            }
            catch {
                Add-Result `
                    "Download export $($record.id)" `
                    $false `
                    $_.Exception.Message
            }
            finally {
                if (Test-Path $downloadPath) {
                    Remove-Item $downloadPath -Force
                }
            }

            $exportIds += $record.id
        }

        # 10. Cross-user dataset history access
        try {
            $null = Invoke-Api `
                "GET" `
                "/api/datasets/$datasetId/exports" `
                $token2

            Add-Result "Cross-user dataset protection" `
                $false `
                "Second account unexpectedly accessed history"
        }
        catch {
            $status = Get-HttpStatus $_

            $protected = ($status -eq 403 -or $status -eq 404)

            Add-Result "Cross-user dataset protection" `
                $protected `
                "HTTP $status"
        }

        # 11. Cross-user export download
        if ($exportIds.Count -gt 0) {

            try {
                $null = Invoke-WebRequest `
                    -Uri "$ApiUrl/api/exports/$($exportIds[0])/download" `
                    -Headers @{ Authorization = "Bearer $token2" } `
                    -UseBasicParsing

                Add-Result "Cross-user export protection" `
                    $false `
                    "Second account unexpectedly downloaded export"
            }
            catch {
                $status = Get-HttpStatus $_

                $protected = ($status -eq 403 -or $status -eq 404)

                Add-Result "Cross-user export protection" `
                    $protected `
                    "HTTP $status"
            }
        }

        # 12. Cross-user dataset listing
        try {
            $userBDatasets = @(
                Invoke-Api "GET" "/api/datasets" $token2
            )

            $visible = @(
                $userBDatasets |
                Where-Object {
                    "$($_.id)" -eq "$datasetId"
                }
            )

            $listProtected = ($visible.Count -eq 0)

            Add-Result "Cross-user dataset listing" `
                $listProtected `
                "User B cannot see User A dataset"
        }
        catch {
            Add-Result "Cross-user dataset listing" `
                $false `
                $_.Exception.Message
        }

    }
    catch {
        Add-Result "API workflow" $false $_.Exception.Message
    }
    finally {
        if (Test-Path $temp) {
            Remove-Item $temp -Force
        }

        if ($null -ne $client) {
            $client.Dispose()
        }
    }
}
else {
    Add-Result "API workflow" $false "Skipped because one or both logins failed"
}

# Final summary
Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "       VERIFICATION SUMMARY" -ForegroundColor Cyan
Write-Host "========================================`n" -ForegroundColor Cyan

$Results | Format-Table -AutoSize

$passed = @(
    $Results | Where-Object { $_.Result -eq "PASS" }
).Count

$failed = @(
    $Results | Where-Object { $_.Result -eq "FAIL" }
).Count

$total = $Results.Count

Write-Host "`nPASS: $passed" -ForegroundColor Green
Write-Host "FAIL: $failed" -ForegroundColor Red
Write-Host "TOTAL: $total" -ForegroundColor Cyan

if ($failed -eq 0) {
    Write-Host "`nALL EXECUTED CHECKS PASSED!" -ForegroundColor Green
}
else {
    Write-Host "`nSOME CHECKS NEED ATTENTION." -ForegroundColor Yellow
}
