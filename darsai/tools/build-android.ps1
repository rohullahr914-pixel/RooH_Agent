param(
  [Parameter(Mandatory=$true)][string]$ApiUrl
)
$ErrorActionPreference = 'Stop'
if (!$ApiUrl.StartsWith('https://')) { throw 'HTTPS endpoint required' }
$projectPath = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\mobile'))
Push-Location $projectPath
try {
  if (!(Get-Command flutter -ErrorAction SilentlyContinue)) { throw 'Install Flutter and Android SDK first. See docs/DEPLOYMENT.md.' }
  if (!(Test-Path -LiteralPath 'android/key.properties')) { throw 'Configure your release signing key in android/key.properties first.' }
  python (Join-Path $PSScriptRoot 'public_manifest.py')
  if ($LASTEXITCODE -ne 0) { throw 'Public textbook metadata generation failed' }
  # Flutter supplies its official Gradle wrapper from a fresh generated project.
  if (!(Test-Path -LiteralPath 'android/gradlew.bat')) {
    $scaffoldPath = Join-Path ([IO.Path]::GetTempPath()) ('darsai-wrapper-' + [guid]::NewGuid())
    flutter create --platforms=android --org=com.radmanlabs --project-name=darsai $scaffoldPath
    if ($LASTEXITCODE -ne 0) { throw 'Flutter Android scaffolding failed' }
    Copy-Item -LiteralPath (Join-Path $scaffoldPath 'android/gradlew.bat') -Destination 'android/gradlew.bat'
    Copy-Item -LiteralPath (Join-Path $scaffoldPath 'android/gradlew') -Destination 'android/gradlew'
    Copy-Item -LiteralPath (Join-Path $scaffoldPath 'android/gradle/wrapper/gradle-wrapper.jar') -Destination 'android/gradle/wrapper/gradle-wrapper.jar'
  }
  flutter pub get
  if ($LASTEXITCODE -ne 0) { throw 'Dependency resolution failed' }
  flutter analyze
  if ($LASTEXITCODE -ne 0) { throw 'Static analysis failed' }
  flutter test
  if ($LASTEXITCODE -ne 0) { throw 'Flutter tests failed' }
  flutter build apk --release --split-per-abi "--dart-define=API_BASE_URL=$ApiUrl"
  if ($LASTEXITCODE -ne 0) { throw 'APK build failed' }
  Get-ChildItem -LiteralPath 'build/app/outputs/flutter-apk' -Filter '*release.apk' | Get-FileHash -Algorithm SHA256
} finally { Pop-Location }
