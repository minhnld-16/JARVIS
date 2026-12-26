@echo off
"%~dp0..\cache\coding-tools\node_modules\@anthropic-ai\claude-code\bin\claude.exe" auth login
if errorlevel 1 pause
