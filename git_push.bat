@echo off
cd /d e:\pygame
git status -sb
echo ---
git add README.md
git status -sb
echo ---
git commit -m "Update README with comprehensive project documentation"
echo ---
git push origin main
echo Done!
pause
