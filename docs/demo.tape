Output assets/demo.gif
Set FontSize 13
Set Width 1280
Set Height 720
Set Padding 16
Set Theme { "background": "#1D1D1F", "foreground": "#F5F5F7", "cursor": "#8985FF" }

Type "cliffmap tasks list"
Enter
Sleep 2

Type "cliffmap report examples/deepseek-v4-flash_results.json --markdown cliff_report.md"
Enter
Sleep 5

Type "cat cliff_report.md | head -20"
Enter
Sleep 3
