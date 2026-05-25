Add-Type -AssemblyName System.Drawing

$sizes = @(192, 512)

foreach ($sz in $sizes) {
    $bmp = New-Object System.Drawing.Bitmap($sz, $sz)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.Clear([System.Drawing.Color]::FromArgb(255, 15, 15, 15))

    $cx = [int]($sz / 2)
    $cy = [int]($sz / 2)

    # Outer ring
    $rR = [int]($sz * 0.35)
    $pw = [Math]::Max(3, [int]($sz * 0.05))
    $pen = New-Object System.Drawing.Pen([System.Drawing.Color]::White, $pw)
    $pen.StartCap = [System.Drawing.Drawing2D.LineCap]::Round
    $pen.EndCap   = [System.Drawing.Drawing2D.LineCap]::Round
    $g.DrawEllipse($pen, ($cx - $rR), ($cy - $rR), ($rR * 2), ($rR * 2))
    $pen.Dispose()

    # Inner ring
    $iR = [int]($sz * 0.2)
    $ipw = [Math]::Max(2, [int]($sz * 0.025))
    $penI = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(120, 255, 255, 255), $ipw)
    $g.DrawEllipse($penI, ($cx - $iR), ($cy - $iR), ($iR * 2), ($iR * 2))
    $penI.Dispose()

    # Center dot
    $dR = [int]($sz * 0.09)
    $brush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::White)
    $g.FillEllipse($brush, ($cx - $dR), ($cy - $dR), ($dR * 2), ($dR * 2))
    $brush.Dispose()

    $g.Dispose()

    $outPath = "c:\Users\anubh\Focus-Lens\icon-$sz.png"
    $bmp.Save($outPath, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
    Write-Host "Created: $outPath"
}

Write-Host "Done! Both icons created."
