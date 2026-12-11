"""Run the whole project from start to finish:  python run_all.py"""
import subprocess
import sys
from pathlib import Path

here = Path(__file__).parent
for script in ["generate_data.py", "step1_clean_and_load.py", "step2_run_sql.py",
               "step3_python_analysis.py", "step4_build_dashboard.py"]:
    print(f"\n========== {script} ==========")
    subprocess.run([sys.executable, script], cwd=here, check=True)
print("\nDone. Open outputs/sales_dashboard.html in your browser.")
