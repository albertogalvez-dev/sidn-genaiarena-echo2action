# ============================================================================
# FeedBack2Action - Windows PowerShell equivalente a `make bq-schema && make bq-load`
# Crea dataset + aplica schema + carga 3 CSVs + INSERT en raw_feedback.
#
# Uso desde backend/:
#   .\bigquery\setup_bq.ps1
#
# Variables de entorno (opcionales):
#   PROJECT   (default: sidn-genaiarena-sandbox)
#   DATASET   (default: feedback2action_granada)
#   LOCATION  (default: EU)
# ============================================================================

param(
    [string]$Project  = $(if ($env:PROJECT)  { $env:PROJECT }  else { "sidn-genaiarena-sandbox" }),
    [string]$Dataset  = $(if ($env:DATASET)  { $env:DATASET }  else { "feedback2action_granada" }),
    [string]$Location = $(if ($env:LOCATION) { $env:LOCATION } else { "EU" })
)

$ErrorActionPreference = "Stop"
$here    = Split-Path -Parent $MyInvocation.MyCommand.Path
$dataDir = (Resolve-Path (Join-Path $here "..\data\raw")).Path

Write-Host ""
Write-Host "=== FeedBack2Action - BigQuery setup ===" -ForegroundColor Cyan
Write-Host "Project  : $Project"
Write-Host "Dataset  : $Dataset"
Write-Host "Location : $Location"
Write-Host "Data dir : $dataDir"
Write-Host ""

# ---------------------------------------------------------------------------
# Helper: pipe un string a bq query de forma fiable en Windows
# ---------------------------------------------------------------------------
function Invoke-BqQuery {
    param([string]$Sql)
    $tmp = [System.IO.Path]::GetTempFileName()
    try {
        [System.IO.File]::WriteAllText($tmp, $Sql, [System.Text.UTF8Encoding]::new($false))
        Get-Content -Raw $tmp | bq query --project_id=$Project --use_legacy_sql=false --location=$Location
        if ($LASTEXITCODE -ne 0) { throw "bq query fallo (exit=$LASTEXITCODE)" }
    } finally {
        Remove-Item $tmp -ErrorAction SilentlyContinue
    }
}

# ---------------------------------------------------------------------------
# Helper: quita TODOS los BOMs (uno o varios) del inicio del fichero
# ---------------------------------------------------------------------------
function Strip-BomCopy {
    param(
        [string]$InputPath,
        [string]$OutputPath
    )
    $bytes = [System.IO.File]::ReadAllBytes($InputPath)
    $start = 0
    while (($bytes.Length - $start) -ge 3 `
           -and $bytes[$start]   -eq 0xEF `
           -and $bytes[$start+1] -eq 0xBB `
           -and $bytes[$start+2] -eq 0xBF) {
        $start += 3
    }
    if ($start -gt 0) {
        $clean = New-Object byte[] ($bytes.Length - $start)
        [array]::Copy($bytes, $start, $clean, 0, $clean.Length)
        [System.IO.File]::WriteAllBytes($OutputPath, $clean)
    } else {
        Copy-Item $InputPath $OutputPath -Force
    }
}

# ---------------------------------------------------------------------------
# 1) Crear dataset si no existe
# ---------------------------------------------------------------------------
$datasetRef = "${Project}:${Dataset}"
Write-Host "[1/4] Comprobando dataset $datasetRef..."
bq --project_id=$Project --location=$Location show $datasetRef 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "     Creando dataset..."
    bq --location=$Location mk -d $datasetRef
    if ($LASTEXITCODE -ne 0) { throw "No se pudo crear el dataset $datasetRef" }
} else {
    Write-Host "     OK (ya existe)"
}

# ---------------------------------------------------------------------------
# 2) Aplicar schema DDL (reemplaza ${DATASET} por project.dataset)
# ---------------------------------------------------------------------------
Write-Host "[2/4] Aplicando schema.sql..."
$schemaPath = Join-Path $here "schema.sql"
$schemaSql  = Get-Content -Raw $schemaPath
$schemaSql  = $schemaSql.Replace('${DATASET}', "$Project.$Dataset")
Invoke-BqQuery -Sql $schemaSql
Write-Host "     OK"

# ---------------------------------------------------------------------------
# 3) Stage de los 3 CSVs (bq load)
# ---------------------------------------------------------------------------
Write-Host "[3/4] Cargando CSVs raw a staging..."

function Stage-Csv {
    param(
        [string]$CsvName,
        [string]$TableName,
        [switch]$QuotedNewlines
    )
    $path = Join-Path $dataDir $CsvName
    if (-not (Test-Path $path)) {
        Write-Host "     SKIP: $CsvName no existe"
        return
    }

    # Copiamos el CSV a un temp SIN BOMs (algunos CSVs llevan doble BOM que
    # rompe bq load --autodetect porque ve '\ufeff"tienda"' como primer header).
    $cleanPath = [System.IO.Path]::GetTempFileName() + ".csv"
    Strip-BomCopy -InputPath $path -OutputPath $cleanPath

    Write-Host "     -> $CsvName -> $TableName (BOM strip OK)"
    try {
        $bqArgs = @(
            "load",
            "--project_id=$Project",
            "--location=$Location",
            "--source_format=CSV",
            "--skip_leading_rows=1",
            "--autodetect",
            "--replace"
        )
        if ($QuotedNewlines) { $bqArgs += "--allow_quoted_newlines" }
        $bqArgs += "${Project}:${Dataset}.${TableName}"
        $bqArgs += $cleanPath
        & bq @bqArgs
        if ($LASTEXITCODE -ne 0) { throw "bq load fallo para $CsvName" }
    } finally {
        Remove-Item $cleanPath -ErrorAction SilentlyContinue
    }
}

Stage-Csv -CsvName "trustpilot_reviews.csv"    -TableName "stg_trustpilot"
Stage-Csv -CsvName "google_play_reviews.csv"   -TableName "stg_google_play"
Stage-Csv -CsvName "granada_store_reviews.csv" -TableName "stg_granada_reviews" -QuotedNewlines

# ---------------------------------------------------------------------------
# 4) INSERT en import_runs + raw_feedback
# ---------------------------------------------------------------------------
Write-Host "[4/4] Escribiendo import_runs + raw_feedback..."

# Here-string LITERAL (@'...'@) preserva backticks y $ sin interpolar.
# Usamos placeholders {PROJECT} y {DATASET} que sustituimos luego.
$insertTemplate = @'
-- Trustpilot run
INSERT INTO `{PROJECT}.{DATASET}.import_runs`
  (import_run_id, source, brand, status, started_at, finished_at,
   records_raw, records_normalized, error_message)
SELECT
  GENERATE_UUID(), 'trustpilot', NULL, 'ok',
  CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP(),
  COUNT(*), COUNT(*), NULL
FROM `{PROJECT}.{DATASET}.stg_trustpilot`
WHERE EXISTS (SELECT 1 FROM `{PROJECT}.{DATASET}.stg_trustpilot`);

INSERT INTO `{PROJECT}.{DATASET}.raw_feedback`
  (raw_id, import_run_id, source, brand, source_record_id,
   location_name, source_url, raw_payload_json, ingested_at)
SELECT
  GENERATE_UUID() AS raw_id,
  (SELECT import_run_id FROM `{PROJECT}.{DATASET}.import_runs`
   WHERE source='trustpilot' ORDER BY started_at DESC LIMIT 1) AS import_run_id,
  'trustpilot' AS source,
  CAST(brand AS STRING) AS brand,
  CAST(source_record_id AS STRING) AS source_record_id,
  NULL AS location_name,
  NULL AS source_url,
  PARSE_JSON(TO_JSON_STRING(t)) AS raw_payload_json,
  CURRENT_TIMESTAMP() AS ingested_at
FROM `{PROJECT}.{DATASET}.stg_trustpilot` t;

-- Google Play run
INSERT INTO `{PROJECT}.{DATASET}.import_runs`
  (import_run_id, source, brand, status, started_at, finished_at,
   records_raw, records_normalized, error_message)
SELECT
  GENERATE_UUID(), 'google_play', NULL, 'ok',
  CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP(),
  COUNT(*), COUNT(*), NULL
FROM `{PROJECT}.{DATASET}.stg_google_play`
WHERE EXISTS (SELECT 1 FROM `{PROJECT}.{DATASET}.stg_google_play`);

INSERT INTO `{PROJECT}.{DATASET}.raw_feedback`
  (raw_id, import_run_id, source, brand, source_record_id,
   location_name, source_url, raw_payload_json, ingested_at)
SELECT
  GENERATE_UUID() AS raw_id,
  (SELECT import_run_id FROM `{PROJECT}.{DATASET}.import_runs`
   WHERE source='google_play' ORDER BY started_at DESC LIMIT 1) AS import_run_id,
  'google_play' AS source,
  CAST(brand AS STRING) AS brand,
  CAST(source_record_id AS STRING) AS source_record_id,
  NULL AS location_name,
  NULL AS source_url,
  PARSE_JSON(TO_JSON_STRING(g)) AS raw_payload_json,
  CURRENT_TIMESTAMP() AS ingested_at
FROM `{PROJECT}.{DATASET}.stg_google_play` g;

-- Granada store reviews run
INSERT INTO `{PROJECT}.{DATASET}.import_runs`
  (import_run_id, source, brand, status, started_at, finished_at,
   records_raw, records_normalized, error_message)
SELECT
  GENERATE_UUID(), 'google_reviews', NULL, 'ok',
  CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP(),
  COUNT(*), COUNT(*), NULL
FROM `{PROJECT}.{DATASET}.stg_granada_reviews`
WHERE EXISTS (SELECT 1 FROM `{PROJECT}.{DATASET}.stg_granada_reviews`);

INSERT INTO `{PROJECT}.{DATASET}.raw_feedback`
  (raw_id, import_run_id, source, brand, source_record_id,
   location_name, source_url, raw_payload_json, ingested_at)
SELECT
  GENERATE_UUID() AS raw_id,
  (SELECT import_run_id FROM `{PROJECT}.{DATASET}.import_runs`
   WHERE source='google_reviews' ORDER BY started_at DESC LIMIT 1) AS import_run_id,
  'google_reviews' AS source,
  CASE
    WHEN LOWER(tienda) LIKE '%jazztel%'   THEN 'Jazztel'
    WHEN LOWER(tienda) LIKE '%yoigo%'     THEN 'Yoigo'
    WHEN LOWER(tienda) LIKE '%masmovil%'  THEN 'MasMovil'
    WHEN LOWER(tienda) LIKE '%másmóvil%'  THEN 'MasMovil'
    WHEN LOWER(tienda) LIKE '%orange%'    THEN 'Orange'
    ELSE 'Neksus'
  END AS brand,
  NULL AS source_record_id,
  tienda AS location_name,
  NULL AS source_url,
  PARSE_JSON(TO_JSON_STRING(r)) AS raw_payload_json,
  CURRENT_TIMESTAMP() AS ingested_at
FROM `{PROJECT}.{DATASET}.stg_granada_reviews` r;
'@

$insertSql = $insertTemplate.Replace('{PROJECT}', $Project).Replace('{DATASET}', $Dataset)
Invoke-BqQuery -Sql $insertSql

Write-Host ""
Write-Host "=== DONE ===" -ForegroundColor Green
Write-Host "Comprobación rápida:"
Write-Host ""
Write-Host "  bq query --project_id=$Project --use_legacy_sql=false --location=$Location ``"
Write-Host "    `"SELECT source, COUNT(*) AS n FROM ``$Project.$Dataset.raw_feedback`` GROUP BY 1 ORDER BY 1`""
Write-Host ""
