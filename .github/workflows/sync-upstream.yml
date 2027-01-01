name: Sync Fork with Upstream

on:
  schedule:
    # Tự chạy mỗi ngày lúc 00:00 UTC (7h sáng giờ Việt Nam)
    - cron: "0 0 * * *"
  workflow_dispatch: # Cho phép bấm chạy tay bất cứ lúc nào

permissions:
  contents: write

jobs:
  sync:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout main
        uses: actions/checkout@v4
        with:
          token: ${{ secrets.SYNC_PAT }}
          ref: main
          fetch-depth: 0

      - name: Sync from crafter-station/Muelle
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git remote add upstream https://github.com/crafter-station/Muelle.git
          git fetch upstream main
          git merge --no-ff --no-edit upstream/main
          git push origin main

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Auto-translate README.md to README.vi.md
        env:
          GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
          GEMINI_MODEL: gemini-2.5-flash
        run: python .github/scripts/translate_readme.py

      - name: Commit and push README.vi.md if changed
        run: |
          if git diff --quiet README.vi.md && [ -z "$(git status --porcelain README.vi.md)" ]; then
            echo "No changes to README.vi.md."
            exit 0
          fi
          git add README.vi.md
          git commit -m "docs: auto-translate README.vi.md from README.md"
          git push origin main
