# PowerShell 7 (Roslyn), runtime .NET 8, Python 3 e Newtonsoft.Json. Nessuna API live.
param([string]$Root=(Join-Path $PSScriptRoot "../.."))
$Cs=$PSScriptRoot
$Out=Join-Path ([IO.Path]::GetTempPath()) ("bim-sonnet-"+[Guid]::NewGuid().ToString("N"))
$ErrorActionPreference="Stop"
$Root=(Resolve-Path $Root).Path
$Cs=(Resolve-Path $Cs).Path
$Out=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Out)
$rt=Get-ChildItem "$env:ProgramFiles\dotnet\shared\Microsoft.NETCore.App" -Directory |Where-Object Name -Like "8.*"|Sort-Object {[version]$_.Name} -Descending|Select-Object -First 1
if(-not $rt){throw "Manca runtime .NET 8"}
$null=[Reflection.Assembly]::LoadFrom("$PSHOME/Microsoft.CodeAnalysis.dll")
$null=[Reflection.Assembly]::LoadFrom("$PSHOME/Microsoft.CodeAnalysis.CSharp.dll")
$json="$env:ProgramFiles\Autodesk\Revit 2025\NewtonSoft.Json.dll"
if(-not(Test-Path $json)){$json="$PSHOME/Newtonsoft.Json.dll"}
$refs=[Collections.Generic.List[Microsoft.CodeAnalysis.MetadataReference]]::new()
foreach($dll in (Get-ChildItem $rt.FullName -Filter "*.dll")){
 if($dll.Name -like '*.Native.dll' -or $dll.Name -notmatch '^(Microsoft\.CSharp|System\.|netstandard|mscorlib)'){continue}
 try{$refs.Add([Microsoft.CodeAnalysis.MetadataReference]::CreateFromFile($dll.FullName))}catch{if($_.Exception.InnerException -isnot [BadImageFormatException]){throw}}
}
$refs.Add([Microsoft.CodeAnalysis.MetadataReference]::CreateFromFile($json))
[void][IO.Directory]::CreateDirectory([IO.Path]::GetFullPath($Out))
Copy-Item -LiteralPath $json -Destination "$Out/Newtonsoft.Json.dll" -Force
py -3 -B "$Cs/gen_rows.py" "$Root" "$Out/rows.json"
if($LASTEXITCODE){throw "Distinta fallita"}
$failures=0
foreach($id in "Lotto","Det"){
 $d=if($id -eq "Lotto"){"Lotto"}else{"Dettaglio"}
 $scriptDir="$Root/skills/revit-modeling/scripts"
 $files=@("$Cs/Stubs.cs","$Cs/Harness$id.cs","$scriptDir/$d.cs")
 $trees=[Collections.Generic.List[Microsoft.CodeAnalysis.SyntaxTree]]::new()
 foreach($f in $files){
   $source=[IO.File]::ReadAllText([IO.Path]::GetFullPath($f))
   if($f -eq "$scriptDir/$d.cs" -and (Test-Path "$scriptDir/Vincolo.cs")){$source+=[Environment]::NewLine+[IO.File]::ReadAllText([IO.Path]::GetFullPath("$scriptDir/Vincolo.cs"))}
   $trees.Add([Microsoft.CodeAnalysis.CSharp.CSharpSyntaxTree]::ParseText($source,$null,$f))
 }
 $options=[Microsoft.CodeAnalysis.CSharp.CSharpCompilationOptions]::new([Microsoft.CodeAnalysis.OutputKind]::ConsoleApplication)
 $compiler=[Microsoft.CodeAnalysis.CSharp.CSharpCompilation]::Create($d,$trees,$refs,$options)
 $stream=[IO.File]::Create([IO.Path]::GetFullPath("$Out/$d.dll"))
 try{$result=$compiler.Emit($stream)}finally{$stream.Dispose()}
 if(-not $result.Success){$result.Diagnostics|Where-Object Severity -EQ Error |ForEach-Object {$_.ToString()};throw $d}
 Set-Content "$Out/$d.runtimeconfig.json" '{"runtimeOptions":{"tfm":"net8.0","framework":{"name":"Microsoft.NETCore.App","version":"8.0.0"}}}' -Encoding utf8
 Push-Location $Out
 try{dotnet "$d.dll"; if($LASTEXITCODE){$failures++}}finally{Pop-Location}
}
if($failures){throw "$failures harness con esito negativo in $Out"}
Write-Output "Compilazione temporanea in $Out"
