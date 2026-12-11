from pathlib import Path
p=Path('.github/workflows/update.yml'); s=p.read_text(); marker='      - uses: actions/upload-pages-artifact@v3'; anchor='      - run: |\n          git config user.name'
assert s.count(anchor)==1 and marker in s, 'Workflow changed; inspect before installing'
if 'python special_events.py' not in s:
    s=s.replace(anchor,'      - name: Refresh special events\n        run: python special_events.py\n        continue-on-error: true\n'+anchor)
    p.write_text(s)
print('Workflow configured')
