<#
.SYNOPSIS
Prints the rows of one of the app's data grids whose text matches a pattern.

.DESCRIPTION
WPF data grids only create the rows on screen, so UiDriver's `find` can't see the others. This walks every row
through UI Automation (the grid scrolls to each as it's created) and prints the cell texts of those matching a
regular expression, with the row number. It only reads; run it against the test copy (see README.md).

.EXAMPLE
tools\UiDriver\Find-GridText.ps1 -WindowTitle 'JVH Ark Ascended Server Manager' -GridId EngramsOverrideGrid -Pattern 'Saddle'
#>
param(
    # the start of the window's title
    [Parameter(Mandatory)] [string] $WindowTitle,
    # the grid's automation ID (its x:Name), e.g. EngramsOverrideGrid
    [Parameter(Mandatory)] [string] $GridId,
    # a regular expression matched against the row's cell texts, joined with " | "
    [Parameter(Mandatory)] [string] $Pattern
)

Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$A = [System.Windows.Automation.AutomationElement]
$scope = [System.Windows.Automation.TreeScope]

$window = $A::RootElement.FindAll($scope::Children, [System.Windows.Automation.Condition]::TrueCondition) |
    Where-Object { $_.Current.Name -like "$WindowTitle*" } | Select-Object -First 1
if (-not $window) { throw "No window titled '$WindowTitle'." }

$grid = $window.FindFirst($scope::Descendants, [System.Windows.Automation.PropertyCondition]::new($A::AutomationIdProperty, $GridId))
if (-not $grid) { throw "No grid '$GridId' in that window (is its section expanded?)." }

$container = $grid.GetCurrentPattern([System.Windows.Automation.ItemContainerPattern]::Pattern)
$textCondition = [System.Windows.Automation.PropertyCondition]::new($A::ControlTypeProperty, [System.Windows.Automation.ControlType]::Text)

$item = $null
$count = 0
$matched = 0
while ($true) {
    $item = $container.FindItemByProperty($item, $null, $null)
    if (-not $item) { break }
    $count++

    # create the row if it's off screen
    $virtual = $null
    if ($item.TryGetCurrentPattern([System.Windows.Automation.VirtualizedItemPattern]::Pattern, [ref] $virtual)) {
        try { $virtual.Realize() } catch { }
    }

    $line = ($item.FindAll($scope::Descendants, $textCondition) | ForEach-Object { $_.Current.Name } | Where-Object { $_ }) -join ' | '
    if ($line -match $Pattern) {
        $matched++
        "row ${count}: $line"
    }
}
"rows walked: $count, matched: $matched"
