property indexPath : "/Users/fangyuan/Documents/New project/outputs/模板标签化尝试/ppt-resource-pack/index.html"
property openerPath : "/Users/fangyuan/Desktop/PPT模板资源库.app/Contents/Resources/open_catalog_source.py"
property catalogPath : "/Users/fangyuan/Desktop/PPT模板资源库.app/Contents/Resources/catalog-open-map.json"
property sourceRoot : "/Users/fangyuan/Desktop/ppt/ppt"

on run
	do shell script "/usr/bin/open " & quoted form of indexPath
end run

on open location incomingURL
	try
		do shell script "/usr/bin/python3 " & quoted form of openerPath & " --catalog " & quoted form of catalogPath & " --root " & quoted form of sourceRoot & " " & quoted form of incomingURL
	on error errorMessage number errorNumber
		display dialog "无法打开源 PPT：" & return & errorMessage buttons {"好"} default button "好" with icon stop
	end try
end open location
