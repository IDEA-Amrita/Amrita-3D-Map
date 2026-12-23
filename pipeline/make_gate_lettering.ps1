# Traces the lettering on the main entrance walls into pipeline/data/gate_lettering.json (Windows only).
# Blender's text objects cannot shape Tamil, so the outlines come from WPF, which can.
# Re-run only if the wording or font changes:  powershell -ExecutionPolicy Bypass -File pipeline\make_gate_lettering.ps1
Add-Type -AssemblyName PresentationCore, WindowsBase

$emSize = 100.0
$tolerance = 0.7
$inv = [System.Globalization.CultureInfo]::InvariantCulture

function Get-TextGeometry($text, $family) {
    $face = New-Object System.Windows.Media.Typeface(
        (New-Object System.Windows.Media.FontFamily($family)),
        [System.Windows.FontStyles]::Normal, [System.Windows.FontWeights]::Bold, [System.Windows.FontStretches]::Normal)
    $ft = New-Object System.Windows.Media.FormattedText(
        $text, $inv, [System.Windows.FlowDirection]::LeftToRight, $face, $emSize,
        [System.Windows.Media.Brushes]::Black, 1.0)
    $ft.BuildGeometry((New-Object System.Windows.Point(0, 0)))
}

# Returns the outline as a list of closed contours of [x, y] with y pointing up.
function Get-Contours($geometry, $dx) {
    $flat = $geometry.GetOutlinedPathGeometry($tolerance, [System.Windows.Media.ToleranceType]::Absolute)
    $flat = $flat.GetFlattenedPathGeometry($tolerance, [System.Windows.Media.ToleranceType]::Absolute)
    foreach ($figure in $flat.Figures) {
        $points = New-Object System.Collections.Generic.List[object]
        $points.Add($figure.StartPoint)
        foreach ($segment in $figure.Segments) {
            if ($segment -is [System.Windows.Media.PolyLineSegment]) { foreach ($p in $segment.Points) { $points.Add($p) } }
            else { $points.Add($segment.Point) }
        }
        $pairs = foreach ($p in $points) { '[{0},{1}]' -f ($p.X + $dx).ToString('0.##', $inv), (-$p.Y).ToString('0.##', $inv) }
        '[' + ($pairs -join ',') + ']'
    }
}

# Latin lines are set letter by letter so they can be spaced out like the raised letters on the wall.
function Get-SpacedLine($text, $family, $tracking) {
    $x = 0.0
    foreach ($ch in $text.ToCharArray()) {
        $s = [string]$ch
        if ($s -eq ' ') { $x += 0.45 * $emSize; continue }
        $geo = Get-TextGeometry $s $family
        $bounds = $geo.Bounds
        Get-Contours $geo ($x - $bounds.Left)
        $x += $bounds.Width + $tracking * $emSize
    }
}

function Text([int[]]$codes) { -join ($codes | ForEach-Object { [char]$_ }) }

$tamilName = Text 0x0B85,0x0BAE,0x0BBF,0x0BB0,0x0BCD,0x0BA4,0x0BBE
$tamilSub = (Text 0x0BB5,0x0BBF,0x0BB8,0x0BCD,0x0BB5) + ' ' + (Text 0x0BB5,0x0BBF,0x0BA4,0x0BCD,0x0BAF,0x0BBE,0x0BAA,0x0BC0,0x0B9F,0x0BAE,0x0BCD)

$lines = [ordered]@{
    en_name = @(Get-SpacedLine 'AMRITA' 'Times New Roman' 0.09)
    en_sub  = @(Get-SpacedLine 'VISHWA VIDYAPEETHAM' 'Times New Roman' 0.045)
    ta_name = @(Get-Contours (Get-TextGeometry $tamilName 'Nirmala UI') 0)
    ta_sub  = @(Get-Contours (Get-TextGeometry $tamilSub 'Nirmala UI') 0)
    sob_sub = @(Get-SpacedLine 'School of Business' 'Times New Roman' 0.035)
    sob_caps = @(Get-SpacedLine 'SCHOOL OF BUSINESS' 'Arial' 0.05)
    mt_name = @(Get-SpacedLine 'MYTHREYI BHAVANAM' 'Arial' 0.06)
    mt_sub  = @(Get-SpacedLine 'GIRLS UG HOSTEL' 'Arial' 0.07)
    speed30 = @(Get-SpacedLine '30' 'Arial' 0.06)
    ab2_name = @(Get-SpacedLine 'ACADEMIC BLOCK - II' 'Arial' 0.06)
    rain_title = @(Get-SpacedLine 'RAIN WATER HARVESTING' 'Arial' 0.05)
    rain_sub = @(Get-SpacedLine 'AMRITA QUENCH  TANK NO 2' 'Arial' 0.05)
    no_entry = @(Get-SpacedLine 'NO ENTRY' 'Arial' 0.06)
}

$body = foreach ($key in $lines.Keys) { '"' + $key + '":[' + ($lines[$key] -join ',') + ']' }
$path = Join-Path $PSScriptRoot 'data\gate_lettering.json'
[System.IO.File]::WriteAllText($path, '{' + ($body -join ',') + '}')
foreach ($key in $lines.Keys) {
    $n = ([regex]::Matches(($lines[$key] -join ''), '\[-?[0-9.]+,-?[0-9.]+\]')).Count
    Write-Output ('{0}: {1} contours, {2} points' -f $key, $lines[$key].Count, $n)
}
