<#
.SYNOPSIS
  Vortex Setup for Windows - full-screen glass setup manager with an
  always-visible light/dark switch.
#>
param([switch]$Welcome)

Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase

$Home_   = Join-Path $env:ProgramData 'VortexOS'
$Here    = Split-Path -Parent $MyInvocation.MyCommand.Path
$Apply   = if (Test-Path "$Here\Apply-VortexTheme.ps1") { "$Here\Apply-VortexTheme.ps1" } else { "$Home_\Apply-VortexTheme.ps1" }
$Walls   = if (Test-Path "$Here\Wallpapers") { "$Here\Wallpapers" } else { "$Home_\Wallpapers" }
$CfgFile = Join-Path $env:APPDATA 'VortexOS\settings.json'

$cfg = @{ mode = 'Dark'; accent = '#8B5CF6' }
if (Test-Path $CfgFile) {
    try { (Get-Content $CfgFile -Raw | ConvertFrom-Json).psobject.Properties | ForEach-Object { $cfg[$_.Name] = $_.Value } } catch { }
}
function Save-Cfg { New-Item -ItemType Directory -Force (Split-Path $CfgFile) | Out-Null; $cfg | ConvertTo-Json | Set-Content $CfgFile }

[xml]$xaml = @'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"
        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        Title="Vortex Setup" WindowStyle="None" WindowState="Maximized" ResizeMode="NoResize"
        Background="Black" FontFamily="Segoe UI Variable Display, Segoe UI" FontSize="14">
  <Window.Resources>
    <SolidColorBrush x:Key="Text"   Color="#F3EEFF"/>
    <SolidColorBrush x:Key="Muted"  Color="#B3A9CC"/>
    <SolidColorBrush x:Key="Tint"   Color="#8C0A0812"/>
    <SolidColorBrush x:Key="Glass"  Color="#330C0914"/>
    <SolidColorBrush x:Key="Field"  Color="#1AFFFFFF"/>
    <SolidColorBrush x:Key="Accent" Color="#8B5CF6"/>
    <LinearGradientBrush x:Key="Rim" StartPoint="0,0" EndPoint="1,1">
      <GradientStop Color="#99FFFFFF" Offset="0"/>
      <GradientStop Color="#14FFFFFF" Offset="0.4"/>
      <GradientStop Color="#0AFFFFFF" Offset="0.7"/>
      <GradientStop Color="#55FFFFFF" Offset="1"/>
    </LinearGradientBrush>
    <LinearGradientBrush x:Key="Sheen" StartPoint="0,0" EndPoint="0,1">
      <GradientStop Color="#26FFFFFF" Offset="0"/>
      <GradientStop Color="#00FFFFFF" Offset="0.35"/>
    </LinearGradientBrush>
    <Style TargetType="TextBlock"><Setter Property="Foreground" Value="{DynamicResource Text}"/></Style>
    <Style x:Key="Card" TargetType="Border">
      <Setter Property="CornerRadius" Value="20"/>
      <Setter Property="BorderThickness" Value="1.4"/>
      <Setter Property="BorderBrush" Value="{DynamicResource Rim}"/>
      <Setter Property="Background" Value="{DynamicResource Glass}"/>
      <Setter Property="Padding" Value="22,18"/>
      <Setter Property="Margin" Value="0,0,0,16"/>
    </Style>
    <Style TargetType="Button">
      <Setter Property="Foreground" Value="{DynamicResource Text}"/>
      <Setter Property="Background" Value="{DynamicResource Field}"/>
      <Setter Property="Padding" Value="16,8"/>
      <Setter Property="Margin" Value="0,0,8,0"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="Button">
            <Border x:Name="b" CornerRadius="12" Background="{TemplateBinding Background}"
                    BorderBrush="{DynamicResource Rim}" BorderThickness="1" Padding="{TemplateBinding Padding}">
              <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True"><Setter TargetName="b" Property="BorderBrush" Value="{DynamicResource Accent}"/></Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
    <Style x:Key="Primary" TargetType="Button" BasedOn="{StaticResource {x:Type Button}}">
      <Setter Property="Background" Value="{DynamicResource Accent}"/>
      <Setter Property="Foreground" Value="White"/>
      <Setter Property="FontWeight" Value="SemiBold"/>
    </Style>
    <Style x:Key="Nav" TargetType="RadioButton">
      <Setter Property="Foreground" Value="{DynamicResource Text}"/>
      <Setter Property="Margin" Value="0,2"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="RadioButton">
            <Border x:Name="b" CornerRadius="12" Padding="14,10" Background="Transparent">
              <ContentPresenter/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsChecked" Value="True">
                <Setter TargetName="b" Property="Background" Value="{DynamicResource Accent}"/>
                <Setter Property="Foreground" Value="White"/>
              </Trigger>
              <Trigger Property="IsMouseOver" Value="True"><Setter TargetName="b" Property="BorderBrush" Value="{DynamicResource Rim}"/></Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
    <Style x:Key="Seg" TargetType="RadioButton">
      <Setter Property="Foreground" Value="{DynamicResource Text}"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="RadioButton">
            <Border x:Name="b" CornerRadius="14" Padding="18,7" Background="Transparent"><ContentPresenter/></Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsChecked" Value="True">
                <Setter TargetName="b" Property="Background" Value="{DynamicResource Accent}"/>
                <Setter Property="Foreground" Value="White"/>
              </Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
  </Window.Resources>

  <Grid>
    <Image x:Name="Wall" Stretch="UniformToFill"/>
    <Rectangle Fill="{DynamicResource Tint}" Opacity="0.25"/>

    <Grid Margin="28">
      <Grid.ColumnDefinitions><ColumnDefinition Width="270"/><ColumnDefinition Width="22"/><ColumnDefinition/></Grid.ColumnDefinitions>

      <!-- sidebar -->
      <Border Style="{StaticResource Card}" Margin="0" CornerRadius="28" Padding="16,22">
        <Grid>
          <Border CornerRadius="28" Background="{DynamicResource Sheen}" Margin="-16,-22" IsHitTestVisible="False"/>
          <DockPanel>
            <StackPanel DockPanel.Dock="Top" Orientation="Horizontal" Margin="4,0,0,18">
              <Image x:Name="Logo" Width="38" Height="38" Margin="0,0,10,0"/>
              <TextBlock Text="Vortex Setup" FontSize="20" FontWeight="Bold" VerticalAlignment="Center"/>
            </StackPanel>
            <TextBlock DockPanel.Dock="Bottom" Text="VortexOS for Windows" Foreground="{DynamicResource Muted}" Margin="4,0"/>
            <StackPanel x:Name="Nav">
              <RadioButton Style="{StaticResource Nav}" Tag="welcome"  Content="Welcome" IsChecked="True"/>
              <RadioButton Style="{StaticResource Nav}" Tag="look"     Content="Look &amp; colours"/>
              <RadioButton Style="{StaticResource Nav}" Tag="glass"    Content="Liquid Glass dock"/>
              <RadioButton Style="{StaticResource Nav}" Tag="linux"    Content="Linux apps"/>
              <RadioButton Style="{StaticResource Nav}" Tag="android"  Content="Android apps"/>
              <RadioButton Style="{StaticResource Nav}" Tag="office"   Content="Office &amp; apps"/>
            </StackPanel>
          </DockPanel>
        </Grid>
      </Border>

      <Grid Grid.Column="2">
        <Grid.RowDefinitions><RowDefinition Height="68"/><RowDefinition Height="18"/><RowDefinition/></Grid.RowDefinitions>
        <!-- header with the always-visible light/dark switch -->
        <Border Style="{StaticResource Card}" Margin="0" CornerRadius="24" Padding="22,0,14,0">
          <DockPanel VerticalAlignment="Center">
            <Button x:Name="Close" DockPanel.Dock="Right" Content="✕" Width="38" Height="38" Padding="0" Margin="10,0,0,0" ToolTip="Close (Esc)"/>
            <Border DockPanel.Dock="Right" CornerRadius="18" Background="{DynamicResource Field}" BorderBrush="{DynamicResource Rim}" BorderThickness="1" Padding="4">
              <StackPanel Orientation="Horizontal">
                <RadioButton x:Name="LightBtn" Style="{StaticResource Seg}" Content="☀  Light" GroupName="mode"/>
                <RadioButton x:Name="DarkBtn"  Style="{StaticResource Seg}" Content="☾  Dark"  GroupName="mode"/>
              </StackPanel>
            </Border>
            <TextBlock x:Name="PageTitle" Text="Welcome" FontSize="20" FontWeight="SemiBold" VerticalAlignment="Center"/>
          </DockPanel>
        </Border>

        <ScrollViewer Grid.Row="2" VerticalScrollBarVisibility="Auto">
          <Grid x:Name="Pages">

            <StackPanel Tag="welcome">
              <Border Style="{StaticResource Card}"><StackPanel>
                <TextBlock Text="Welcome to VortexOS for Windows" FontSize="30" FontWeight="Bold"/>
                <TextBlock TextWrapping="Wrap" Foreground="{DynamicResource Muted}" Margin="0,6,0,0"
                  Text="Your Windows, in black + purple or white + purple liquid glass. Flip light and dark with the switch at the top right at any time."/>
              </StackPanel></Border>
              <UniformGrid Columns="2">
                <Border Style="{StaticResource Card}" Margin="0,0,8,16"><StackPanel>
                  <TextBlock Text="Turn on the Liquid Glass dock" FontSize="17" FontWeight="SemiBold"/>
                  <TextBlock TextWrapping="Wrap" Foreground="{DynamicResource Muted}" Margin="0,4,0,14" Text="Makes the taskbar a floating, refracting glass dock with magnifying icons."/>
                  <Button Style="{StaticResource Primary}" Tag="goto:glass" Content="Set up" HorizontalAlignment="Left"/>
                </StackPanel></Border>
                <Border Style="{StaticResource Card}" Margin="8,0,0,16"><StackPanel>
                  <TextBlock Text="Linux &amp; Android apps" FontSize="17" FontWeight="SemiBold"/>
                  <TextBlock TextWrapping="Wrap" Foreground="{DynamicResource Muted}" Margin="0,4,0,14" Text="Run Linux apps with WSL, and Android games and apps side by side."/>
                  <Button Tag="goto:linux" Content="Add support" HorizontalAlignment="Left"/>
                </StackPanel></Border>
                <Border Style="{StaticResource Card}" Margin="0,0,8,16"><StackPanel>
                  <TextBlock Text="Look &amp; colours" FontSize="17" FontWeight="SemiBold"/>
                  <TextBlock TextWrapping="Wrap" Foreground="{DynamicResource Muted}" Margin="0,4,0,14" Text="Accent colour, wallpaper and glass title bars."/>
                  <Button Tag="goto:look" Content="Customize" HorizontalAlignment="Left"/>
                </StackPanel></Border>
                <Border Style="{StaticResource Card}" Margin="8,0,0,16"><StackPanel>
                  <TextBlock Text="Office &amp; apps" FontSize="17" FontWeight="SemiBold"/>
                  <TextBlock TextWrapping="Wrap" Foreground="{DynamicResource Muted}" Margin="0,4,0,14" Text="Install Microsoft Office and popular apps in one go."/>
                  <Button Tag="goto:office" Content="Choose" HorizontalAlignment="Left"/>
                </StackPanel></Border>
              </UniformGrid>
            </StackPanel>

            <StackPanel Tag="look" Visibility="Collapsed">
              <Border Style="{StaticResource Card}"><StackPanel>
                <TextBlock Text="Accent colour" FontSize="17" FontWeight="SemiBold" Margin="0,0,0,12"/>
                <WrapPanel x:Name="Swatches"/>
              </StackPanel></Border>
              <Border Style="{StaticResource Card}"><StackPanel>
                <TextBlock Text="Wallpaper" FontSize="17" FontWeight="SemiBold"/>
                <TextBlock TextWrapping="Wrap" Foreground="{DynamicResource Muted}" Margin="0,4,0,14" Text="The purple swirl: dark version in dark mode, light version in light mode. Switching mode changes it automatically."/>
                <Button Tag="act:wallpaper" Content="Use the Vortex wallpaper again" HorizontalAlignment="Left"/>
              </StackPanel></Border>
              <Border Style="{StaticResource Card}"><StackPanel>
                <TextBlock Text="Glass title bars &amp; windows" FontSize="17" FontWeight="SemiBold"/>
                <TextBlock TextWrapping="Wrap" Foreground="{DynamicResource Muted}" Margin="0,4,0,14" Text="Mica For Everyone puts Windows' acrylic glass behind the title bars of older apps too."/>
                <Button Tag="winget:MicaForEveryone.MicaForEveryone" Content="Install Mica For Everyone" HorizontalAlignment="Left"/>
              </StackPanel></Border>
            </StackPanel>

            <StackPanel Tag="glass" Visibility="Collapsed">
              <Border Style="{StaticResource Card}"><StackPanel>
                <TextBlock Text="Liquid Glass dock" FontSize="17" FontWeight="SemiBold"/>
                <TextBlock TextWrapping="Wrap" Foreground="{DynamicResource Muted}" Margin="0,4,0,14"
                  Text="Uses the free Windhawk mod 'MacOS Style Dock': a floating dock with real Liquid Glass refraction, magnifying icons and running dots. Two steps:"/>
                <TextBlock Text="1.  Install Windhawk" FontWeight="SemiBold" Margin="0,4"/>
                <Button Style="{StaticResource Primary}" Tag="winget:RamenSoftware.Windhawk" Content="Install Windhawk" HorizontalAlignment="Left" Margin="0,4,0,14"/>
                <TextBlock Text="2.  Add the dock mod: on the page that opens, click Install, then set Glass style to Liquid Glass" TextWrapping="Wrap" FontWeight="SemiBold" Margin="0,4"/>
                <Button Tag="url:https://windhawk.net/mods/macos-style-dock" Content="Open the dock mod" HorizontalAlignment="Left" Margin="0,4,0,14"/>
                <TextBlock TextWrapping="Wrap" Foreground="{DynamicResource Muted}" Text="Optional: the 'Windows 11 Taskbar Styler' mod has more Liquid Glass themes, and 'Translucent Windows' adds glass to the Start menu and Explorer."/>
                <Button Tag="url:https://windhawk.net/mods/windows-11-taskbar-styler" Content="Taskbar Styler themes" HorizontalAlignment="Left" Margin="0,10,0,0"/>
              </StackPanel></Border>
            </StackPanel>

            <StackPanel Tag="linux" Visibility="Collapsed">
              <Border Style="{StaticResource Card}"><StackPanel>
                <TextBlock Text="Linux apps (WSL)" FontSize="17" FontWeight="SemiBold"/>
                <TextBlock TextWrapping="Wrap" Foreground="{DynamicResource Muted}" Margin="0,4,0,14"
                  Text="Windows Subsystem for Linux runs a real Linux (Ubuntu by default). Linux apps open in their own windows next to Windows apps. Needs a restart after installing."/>
                <Button Style="{StaticResource Primary}" Tag="act:wsl" Content="Install WSL + Ubuntu" HorizontalAlignment="Left"/>
              </StackPanel></Border>
            </StackPanel>

            <StackPanel Tag="android" Visibility="Collapsed">
              <Border Style="{StaticResource Card}"><StackPanel>
                <TextBlock Text="Android apps" FontSize="17" FontWeight="SemiBold"/>
                <TextBlock TextWrapping="Wrap" Foreground="{DynamicResource Muted}" Margin="0,4,0,14"
                  Text="Microsoft retired its own Android app support in 2025, so these come from Google and BlueStacks instead."/>
                <StackPanel Orientation="Horizontal">
                  <Button Tag="url:https://play.google.com/googleplaygames" Content="Google Play Games for PC"/>
                  <Button Tag="url:https://www.bluestacks.com" Content="BlueStacks (any Android app)"/>
                </StackPanel>
              </StackPanel></Border>
            </StackPanel>

            <StackPanel Tag="office" Visibility="Collapsed">
              <Border Style="{StaticResource Card}"><StackPanel>
                <TextBlock Text="Microsoft Office" FontSize="17" FontWeight="SemiBold"/>
                <TextBlock TextWrapping="Wrap" Foreground="{DynamicResource Muted}" Margin="0,4,0,14"
                  Text="The real desktop Word, Excel, PowerPoint and Outlook, installed straight from Microsoft. Sign in with an account that has Microsoft 365 or an Office licence."/>
                <StackPanel Orientation="Horizontal">
                  <Button Style="{StaticResource Primary}" Tag="winget:Microsoft.Office" Content="Install Microsoft 365 apps"/>
                  <Button Tag="winget:ONLYOFFICE.DesktopEditors" Content="ONLYOFFICE (free)"/>
                  <Button Tag="winget:TheDocumentFoundation.LibreOffice" Content="LibreOffice (free)"/>
                </StackPanel>
              </StackPanel></Border>
              <Border Style="{StaticResource Card}"><StackPanel>
                <TextBlock Text="Popular apps" FontSize="17" FontWeight="SemiBold" Margin="0,0,0,10"/>
                <WrapPanel x:Name="AppList"/>
                <Button Style="{StaticResource Primary}" Tag="act:apps" Content="Install selected" HorizontalAlignment="Left" Margin="0,12,0,0"/>
              </StackPanel></Border>
            </StackPanel>

          </Grid>
        </ScrollViewer>
      </Grid>
    </Grid>
  </Grid>
</Window>
'@

$win = [Windows.Markup.XamlReader]::Load((New-Object System.Xml.XmlNodeReader $xaml))
$find = { param($n) $win.FindName($n) }

function New-Brush([string]$c) { New-Object Windows.Media.SolidColorBrush ([Windows.Media.ColorConverter]::ConvertFromString($c)) }

function Set-AppTheme {
    $dark = $cfg.mode -eq 'Dark'
    $win.Resources['Text']   = New-Brush $(if ($dark) { '#F3EEFF' } else { '#1E1530' })
    $win.Resources['Muted']  = New-Brush $(if ($dark) { '#B3A9CC' } else { '#5F5675' })
    $win.Resources['Tint']   = New-Brush $(if ($dark) { '#FF0A0812' } else { '#FFFFFFFF' })
    $win.Resources['Glass']  = New-Brush $(if ($dark) { '#8C0C0914' } else { '#8CFFFFFF' })
    $win.Resources['Field']  = New-Brush $(if ($dark) { '#1AFFFFFF' } else { '#8CFFFFFF' })
    $win.Resources['Accent'] = New-Brush $cfg.accent
    $file = Join-Path $Walls $(if ($dark) { 'VortexDark.jpg' } else { 'VortexLight.jpg' })
    if (Test-Path $file) {
        $img = New-Object Windows.Media.Imaging.BitmapImage
        $img.BeginInit(); $img.UriSource = [Uri]$file; $img.DecodePixelWidth = 1920; $img.EndInit()
        (& $find 'Wall').Source = $img
    }
    $script:glassBmp = $null
    if ($win.IsLoaded) { $win.Dispatcher.InvokeAsync({ Update-Glass }, 'Loaded') | Out-Null }
}

# Glass: render the wallpaper blurred + tinted once, then give every glass
# card the exact slice of it that sits behind the card.
$script:glassBmp = $null
function Build-GlassBitmap {
    $w = [int]$win.ActualWidth; $h = [int]$win.ActualHeight
    if ($w -lt 10 -or $h -lt 10 -or -not (& $find 'Wall').Source) { return }
    $g = New-Object Windows.Controls.Grid
    $img = New-Object Windows.Controls.Image
    $img.Source = (& $find 'Wall').Source; $img.Stretch = 'UniformToFill'
    $img.Effect = New-Object Windows.Media.Effects.BlurEffect -Property @{ Radius = 60; KernelType = 'Gaussian' }
    $img.Margin = '-80'                                   # hide blurred edges
    $tint = New-Object Windows.Shapes.Rectangle
    $tint.Fill = $win.Resources['Glass']
    [void]$g.Children.Add($img); [void]$g.Children.Add($tint)
    $g.Measure([Windows.Size]::new($w, $h)); $g.Arrange([Windows.Rect]::new(0, 0, $w, $h)); $g.UpdateLayout()
    $rtb = New-Object Windows.Media.Imaging.RenderTargetBitmap ($w, $h, 96, 96, [Windows.Media.PixelFormats]::Pbgra32)
    $rtb.Render($g); $rtb.Freeze()
    $script:glassBmp = $rtb
}

function Update-Glass {
    if (-not $script:glassBmp) { Build-GlassBitmap }
    if (-not $script:glassBmp) { return }
    $stack = New-Object System.Collections.Stack
    $stack.Push($win)
    while ($stack.Count) {
        $v = $stack.Pop()
        if ($v -is [Windows.Controls.Border] -and $v.Style -eq $win.Resources['Card'] -and $v.IsVisible -and $v.ActualWidth -gt 0) {
            try {
                $p = $v.TransformToAncestor($win).Transform([Windows.Point]::new(0, 0))
                $b = New-Object Windows.Media.ImageBrush $script:glassBmp
                $b.ViewboxUnits = 'Absolute'
                $b.Viewbox = [Windows.Rect]::new($p.X, $p.Y, $v.ActualWidth, $v.ActualHeight)
                $b.Stretch = 'Fill'
                $v.Background = $b
            } catch { }
        }
        for ($i = 0; $i -lt [Windows.Media.VisualTreeHelper]::GetChildrenCount($v); $i++) {
            $stack.Push([Windows.Media.VisualTreeHelper]::GetChild($v, $i))
        }
    }
}

function Show-Page([string]$tag) {
    foreach ($p in (& $find 'Pages').Children) { $p.Visibility = $(if ($p.Tag -eq $tag) { 'Visible' } else { 'Collapsed' }) }
    foreach ($n in (& $find 'Nav').Children) {
        if ($n.Tag -eq $tag) { $n.IsChecked = $true; (& $find 'PageTitle').Text = $n.Content }
    }
    $win.Dispatcher.InvokeAsync({ Update-Glass }, 'Loaded') | Out-Null
}

function Invoke-Apply([string[]]$extra) {
    Start-Process powershell.exe -WindowStyle Hidden -ArgumentList (@('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$Apply`"",
        '-Mode', $cfg.mode, '-Accent', $cfg.accent) + $extra)
}

function Install-Winget([string]$id) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        [Windows.MessageBox]::Show('winget (App Installer) is not ready yet. Update "App Installer" from the Microsoft Store, then try again.', 'Vortex Setup') | Out-Null
        return
    }
    Start-Process winget -ArgumentList "install --id $id -e --accept-package-agreements --accept-source-agreements"
}

# ---- wire up ----------------------------------------------------------------
$logo = Join-Path (Split-Path $Walls) 'vortexos.png'
if (Test-Path $logo) { (& $find 'Logo').Source = [Windows.Media.Imaging.BitmapImage]::new([Uri]$logo) }
if (Test-Path ($logo -replace 'png$', 'ico')) { $win.Icon = [Windows.Media.Imaging.BitmapImage]::new([Uri]($logo -replace 'png$', 'ico')) }

$accents = [ordered]@{ Purple = '#8B5CF6'; Violet = '#7C3AED'; Lavender = '#A78BFA'; Magenta = '#D946EF'; Pink = '#EC4899'; Blue = '#3B82F6'; Teal = '#14B8A6'; Graphite = '#6B7280' }
foreach ($k in $accents.Keys) {
    $b = New-Object Windows.Controls.Button
    $b.Width = 40; $b.Height = 40; $b.Margin = '0,0,10,0'; $b.ToolTip = $k
    $b.Background = New-Brush $accents[$k]; $b.Tag = "accent:$($accents[$k])"; $b.Content = ''
    (& $find 'Swatches').Children.Add($b) | Out-Null
}
$apps = [ordered]@{ 'Firefox' = 'Mozilla.Firefox'; 'Google Chrome' = 'Google.Chrome'; 'VLC' = 'VideoLAN.VLC'; 'Spotify' = 'Spotify.Spotify';
                    'Discord' = 'Discord.Discord'; 'Steam' = 'Valve.Steam'; '7-Zip' = '7zip.7zip'; 'VS Code' = 'Microsoft.VisualStudioCode' }
foreach ($k in $apps.Keys) {
    $c = New-Object Windows.Controls.CheckBox
    $c.Content = $k; $c.Tag = $apps[$k]; $c.Margin = '0,0,22,8'; $c.Foreground = $win.Resources['Text']
    $c.SetResourceReference([Windows.Controls.Control]::ForegroundProperty, 'Text')
    (& $find 'AppList').Children.Add($c) | Out-Null
}

$win.AddHandler([Windows.Controls.Primitives.ButtonBase]::ClickEvent, [Windows.RoutedEventHandler]{
    param($s, $e)
    $src = $e.OriginalSource
    if ($src -is [Windows.Controls.RadioButton] -and $src.Tag -and $src.Parent.Name -eq 'Nav') { Show-Page $src.Tag; return }
    if ($src -isnot [Windows.Controls.Button] -or -not $src.Tag) { return }
    $tag = [string]$src.Tag
    switch -Regex ($tag) {
        '^goto:(.+)'   { Show-Page $Matches[1] }
        '^winget:(.+)' { Install-Winget $Matches[1] }
        '^url:(.+)'    { Start-Process $Matches[1] }
        '^accent:(.+)' { $cfg.accent = $Matches[1]; Save-Cfg; Set-AppTheme; Invoke-Apply @('-ThemeOnly') }
        '^act:wallpaper' { Invoke-Apply @('-ThemeOnly') }
        '^act:wsl'     { Start-Process wsl.exe -ArgumentList '--install' -Verb RunAs }
        '^act:apps'    {
            $ids = (& $find 'AppList').Children | Where-Object IsChecked | ForEach-Object Tag
            foreach ($id in $ids) { Install-Winget $id }
        }
    }
})

$lightBtn = & $find 'LightBtn'; $darkBtn = & $find 'DarkBtn'
if ($cfg.mode -eq 'Light') { $lightBtn.IsChecked = $true } else { $darkBtn.IsChecked = $true }
$lightBtn.Add_Checked({ $cfg.mode = 'Light'; Save-Cfg; Set-AppTheme; Invoke-Apply @('-ThemeOnly') })
$darkBtn.Add_Checked({ $cfg.mode = 'Dark'; Save-Cfg; Set-AppTheme; Invoke-Apply @('-ThemeOnly') })
(& $find 'Close').Add_Click({ $win.Close() })
$win.Add_KeyDown({ param($s, $e) if ($e.Key -eq 'Escape') { $win.Close() } })
$win.Add_ContentRendered({ Update-Glass })
$win.Add_SizeChanged({ $script:glassBmp = $null; Update-Glass })
$win.AddHandler([Windows.Controls.ScrollViewer]::ScrollChangedEvent, [Windows.Controls.ScrollChangedEventHandler]{ Update-Glass })

Set-AppTheme
Show-Page 'welcome'
[void]$win.ShowDialog()
