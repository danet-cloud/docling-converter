on run
	set selectedFiles to choose file with prompt "Choose PDFs to convert to Markdown" of type {"com.adobe.pdf"} with multiple selections allowed
	open selectedFiles
end run

on open droppedItems
	set runnerPath to POSIX path of (path to resource "run-converter.sh")
	set termCmd to "/bin/bash " & quoted form of runnerPath
	repeat with anItem in droppedItems
		set termCmd to termCmd & " " & quoted form of (POSIX path of anItem)
	end repeat
	tell application "Terminal"
		do script termCmd
		activate
	end tell
end open
