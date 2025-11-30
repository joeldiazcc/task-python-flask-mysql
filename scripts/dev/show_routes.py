from app import app
print('=== Rutas registradas ===')
for r in sorted(app.url_map.iter_rules(), key=lambda x: x.rule):
    methods = ','.join(sorted(m for m in r.methods if m not in {'HEAD','OPTIONS'}))
    print(f"{r.rule:30s} -> {r.endpoint} [{methods}]")
