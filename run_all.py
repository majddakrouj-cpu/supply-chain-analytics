"""Rebuild everything from scratch: raw data -> ETL -> SQL results -> insights."""
import subprocess, sys
for step in ["etl/generate_data.py", "etl/etl_pipeline.py", "analysis/run_sql.py", "analysis/insights.py"]:
    print(f"\n=== {step} ===")
    subprocess.run([sys.executable, step], check=True)
